import logging
import math
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QPointF
from PySide6.QtGui import QBrush, QPen, QFont, QPolygonF, QColor, QPainterPath, QPainterPathStroker, QPainter
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QTableWidget, QTableWidgetItem, QTextEdit,
    QGraphicsView, QGraphicsScene, QGraphicsPathItem, QHeaderView, QMessageBox,
    QFormLayout, QSpinBox, QAbstractSpinBox, QFileDialog, QSplitter, QInputDialog
)

from coursework.core.models import FlowNetwork
from coursework.core.algorithms import ford_fulkerson
from coursework.core import library
from coursework.core.exceptions import CourseworkError
from coursework.core.network_io import DEMO_EDGES, DEMO_VERTICES, read_network, write_network

STYLE = """
QMainWindow,QWidget { background:#F7F8FC; color:#303348; font-family:'Segoe UI'; font-size:10pt; }
QLabel#hint { color:#77778D; }
QPushButton { background:#BFEBDD; color:#284D48; border:0; border-radius:10px; padding:9px 13px; font-weight:600; }
QPushButton:hover { background:#A8E0D0; }
QPushButton:disabled { background:#E9E8EF; color:#9291A0; }
QPushButton#primary { background:#BDB0E8; color:#342B55; }
QPushButton#danger { background:#F4D6E6; color:#75445E; }
QLineEdit,QComboBox,QSpinBox,QTextEdit { background:white; border:1px solid #E5E3EF; border-radius:8px; padding:7px; }
QSpinBox QLineEdit { padding:0; border:0; color:#303348; background:white; }
QLineEdit:disabled,QComboBox:disabled,QSpinBox:disabled { background:#F0EFF4; color:#77778D; }
QTableWidget { background:white; border:1px solid #E7E5EF; border-radius:10px; gridline-color:#EFEDF4; }
QHeaderView::section { background:#EDE9F8; color:#51466F; padding:8px; border:0; font-weight:600; }
QGraphicsView { background:white; border:1px solid #E8E6F0; border-radius:12px; }
"""

HELP_TEXT = """Добавьте рёбра, указав вершины и пропускную способность. Имена новых вершин — заглавные латинские буквы (до 12 символов).

Выберите ребро на графе или в таблице и нажмите «Удалить выбранное ребро». Вершины можно перетаскивать мышью. Кнопки −, + и «Вернуть исходный масштаб» меняют масштаб. Последняя кнопка показывает весь граф.

Учебный пример: исток A, сток E, максимальный поток 80. Пример можно редактировать.

Выберите исток и сток. «Рассчитать максимальный поток» показывает итог. «Пошаговая демонстрация» показывает первый увеличивающий путь, «Следующий шаг» и «Шаг назад» меняют шаг, «Пуск» запускает автоматический показ.

Через меню «Файл» можно импортировать и экспортировать сеть в TXT (начало, конец и ёмкость на каждой строке). Имена вершин должны состоять только из заглавных латинских букв A–Z.

В меню «Файл» можно сохранить сеть в PostgreSQL, открыть её или удалить из общей библиотеки."""


class EdgeItem(QGraphicsPathItem):
    """Графический элемент ориентированного ребра"""
    def boundingRect(self):
        """Возвращает границы ребра"""
        return self.shape().boundingRect()

    def shape(self):
        """Задаёт область выбора ребра"""
        # Расширяем область попадания мыши, чтобы тонкое ребро было проще выбрать
        stroker = QPainterPathStroker()
        stroker.setWidth(14)
        return stroker.createStroke(self.path())


class GraphView(QGraphicsView):
    """Представление графа с обработкой мыши"""
    def __init__(self, window):
        """Связывает представление с окном"""
        super().__init__(window.scene)
        self.window = window
        self.drag_vertex = None
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)

    def mousePressEvent(self, event):
        """Начинает обработку нажатия мыши"""
        if event.button() == Qt.MouseButton.LeftButton:
            item = self.itemAt(event.position().toPoint())
            if item is not None:
                vertex, edge = item.data(0), item.data(1)
                if vertex is not None:
                    self.drag_vertex = vertex
                    # Вершина не должна прыгать центром под курсор
                    self.offset = self.window.positions[vertex] - self.mapToScene(event.position().toPoint())
                    event.accept()
                    return
                if edge is not None:
                    self.window.edge_table.selectRow(int(edge))
                    event.accept()
                    return
            self.window.edge_table.clearSelection()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        """Обрабатывает перемещение мыши"""
        if self.drag_vertex is not None:
            point = self.mapToScene(event.position().toPoint()) + self.offset
            self.window.positions[self.drag_vertex] = point
            self.window.draw_graph(fit=False)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        """Завершает обработку перетаскивания"""
        if self.drag_vertex is not None:
            self.drag_vertex = None
            self.window.update_scene_rect()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class MainWindow(QMainWindow):
    """Главное окно визуализатора потоковой сети"""
    def __init__(self):
        """Создаёт окно и начальное состояние сети"""
        super().__init__()
        self.setWindowTitle('Курсовая работа')
        self.resize(1380, 900)
        self.setMinimumSize(1100, 720)
        self.setStyleSheet(STYLE)
        self.network = FlowNetwork()
        self.positions = {}
        self.result = None
        self.step_index = None
        self.flows = {}
        self.highlighted = {}
        self.flow_markers = []
        self.timer = QTimer(self)
        self.timer.setInterval(1100)
        self.timer.timeout.connect(self.animate_step)
        self.flow_pulse_timer = QTimer(self)
        self.flow_pulse_timer.setInterval(60)
        self.flow_pulse_timer.timeout.connect(self.pulse_flow_markers)
        self.build_menu()
        self.build_ui()
        self.refresh_network()
        self.reset_result()
        self.append_log('Приложение запущено')

    def append_log(self, message):
        """Добавляет сообщение в журнал"""
        self.log_output.append(f'{datetime.now():%H:%M:%S} | {message}')
        logging.info('%s', message)

    def build_menu(self):
        """Создаёт меню приложения"""
        menu = self.menuBar().addMenu('Файл')
        for title, action in [('Импорт сети…', self.import_edges), ('Экспорт сети…', self.export_edges),
                              ('Сохранить сеть в БД…', self.save_to_library),
                              ('Открыть сеть из БД…', self.open_from_library),
                              ('Удалить сеть из БД…', self.delete_from_library), ('Выход', self.close)]:
            menu.addAction(title, action)
        menu = self.menuBar().addMenu('Справка')
        menu.addAction('Руководство пользователя', self.show_help)
        menu.addAction('О программе', self.show_about)

    def button(self, text, slot, style=None):
        """Создаёт кнопку и подключает обработчик"""
        button = QPushButton(text)
        if style:
            button.setObjectName(style)
        button.clicked.connect(slot)
        return button

    def build_ui(self):
        """Размещает элементы управления и граф"""
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 16, 20, 18)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        root.addWidget(self.splitter)

        self.left_panel = QWidget()
        left = QVBoxLayout(self.left_panel)
        left.setContentsMargins(4, 4, 8, 4)
        left.setSpacing(6)
        form = QFormLayout()
        form.setVerticalSpacing(4)
        form.setHorizontalSpacing(6)
        self.from_input, self.to_input = QLineEdit(), QLineEdit()
        for field, placeholder in [(self.from_input, 'Например, A'), (self.to_input, 'Например, B')]:
            field.setPlaceholderText(placeholder)
            field.setFixedWidth(105)
            field.returnPressed.connect(self.add_edge)
        form.addRow('Начальная вершина', self.from_input)
        form.addRow('Конечная вершина', self.to_input)
        self.capacity_input = QSpinBox()
        self.capacity_input.setRange(1, 1_000_000_000)
        self.capacity_input.setValue(10)
        self.capacity_input.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.capacity_input.setFixedSize(125, 36)
        self.capacity_input.lineEdit().setFixedWidth(115)
        self.capacity_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        capacity = QHBoxLayout()
        capacity.setSpacing(4)
        minus = self.button('−', self.capacity_input.stepDown)
        plus = self.button('+', self.capacity_input.stepUp)
        for button in (minus, plus):
            button.setFixedWidth(30)
            button.setStyleSheet('padding: 2px')
        capacity.addWidget(minus)
        capacity.addWidget(self.capacity_input)
        capacity.addWidget(plus)
        form.addRow('Пропускная способность', capacity)
        left.addLayout(form)

        for title, slot, style in [('Добавить ребро', self.add_edge, None),
                                   ('Удалить выбранное ребро', self.delete_edge, 'danger'),
                                   ('Загрузить пример', self.load_demo, None),
                                   ('Очистить граф', self.clear_network, 'danger')]:
            button = self.button(title, slot, style)
            button.setFixedWidth(235)
            left.addWidget(button)

        left.addWidget(QLabel('Рёбра сети'))
        self.edge_table = QTableWidget(0, 3)
        self.edge_table.setHorizontalHeaderLabels(['Откуда', 'Куда', 'Ёмкость'])
        self.edge_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.edge_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.edge_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.edge_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.edge_table.itemSelectionChanged.connect(self.selection_changed)
        left.addWidget(self.edge_table, 1)

        terminals = QHBoxLayout()
        self.source_box, self.sink_box = QComboBox(), QComboBox()
        terminals.addWidget(QLabel('Исток'))
        terminals.addWidget(self.source_box, 1)
        terminals.addWidget(QLabel('Сток'))
        terminals.addWidget(self.sink_box, 1)
        left.addLayout(terminals)
        self.source_box.currentTextChanged.connect(self.terminals_changed)
        self.sink_box.currentTextChanged.connect(self.terminals_changed)
        self.calculate_button = self.button('Рассчитать максимальный поток', self.run_algorithm, 'primary')
        self.animate_button = self.button('Пошаговая демонстрация', self.start_animation)
        left.addWidget(self.calculate_button)
        left.addWidget(self.animate_button)
        steps = QHBoxLayout()
        self.play_button = self.button('Пуск', self.toggle_animation)
        self.back_button = self.button('Шаг назад', self.previous_step)
        self.next_button = self.button('Следующий шаг', self.animate_step)
        for button in (self.play_button, self.back_button, self.next_button):
            steps.addWidget(button)
        left.addLayout(steps)
        left.addWidget(self.button('Сброс расчёта', self.clear_calculation))
        self.splitter.addWidget(self.left_panel)

        self.right_panel = QWidget()
        right = QVBoxLayout(self.right_panel)
        right.setContentsMargins(4, 4, 4, 4)
        right.setSpacing(5)
        header = QHBoxLayout()
        header.addWidget(QLabel('Граф сети'))
        header.addStretch()
        self.flow_label = QLabel('Максимальный поток: —')
        self.flow_label.setStyleSheet('background:#E4F6EF;color:#38695D;padding:10px;border-radius:12px;font-weight:700')
        header.addWidget(self.flow_label)
        right.addLayout(header)
        self.scene = QGraphicsScene(self)
        self.view = GraphView(self)
        self.view.setMinimumHeight(300)
        right.addWidget(self.view, 1)
        bottom = QHBoxLayout()
        self.count_label = QLabel()
        bottom.addWidget(self.count_label)
        bottom.addStretch()
        self.zoom_out_button = self.button('−', lambda: self.view.scale(0.8, 0.8))
        self.zoom_out_button.setToolTip('Отдалить граф')
        self.zoom_in_button = self.button('+', lambda: self.view.scale(1.25, 1.25))
        self.zoom_in_button.setToolTip('Приблизить граф')
        self.fit_button = self.button('Вернуть исходный масштаб', self.fit_graph)
        self.fit_button.setToolTip('Показать весь граф в рабочей области')
        for button in (self.zoom_out_button, self.zoom_in_button, self.fit_button):
            bottom.addWidget(button)
        right.addLayout(bottom)

        details = QHBoxLayout()
        self.output = QTextEdit()
        self.log_output = QTextEdit()
        for title, field, stretch in [('Результат расчёта', self.output, 3), ('Журнал логирования', self.log_output, 2)]:
            panel = QVBoxLayout()
            panel.addWidget(QLabel(title))
            field.setReadOnly(True)
            field.setMaximumHeight(125)
            panel.addWidget(field)
            details.addLayout(panel, stretch)
        right.addLayout(details)
        self.splitter.addWidget(self.right_panel)
        self.splitter.setSizes([390, 950])
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.setCentralWidget(central)

    def selection_changed(self):
        """Обновляет состояние при выборе ребра"""
        self.draw_graph(fit=False)

    def error(self, title, exc):
        """Показывает сообщение об ошибке"""
        self.append_log(f'{title}: {exc}')
        QMessageBox.warning(self, title, str(exc))

    def stop_animation(self):
        """Останавливает таймер анимации"""
        self.timer.stop()
        self.play_button.setText('Пуск')

    def reset_result(self):
        """Сбрасывает результат расчёта"""
        # При изменении сети старый результат больше не актуален
        self.stop_animation()
        self.result = None
        self.step_index = None
        self.flows.clear()
        self.highlighted.clear()
        self.flow_pulse_timer.stop()
        self.flow_markers = []
        self.output.clear()
        self.flow_label.setText('Максимальный поток: —')
        self.update_step_buttons()

    def clear_calculation(self):
        """Очищает показанные шаги расчёта"""
        self.reset_result()
        self.draw_graph(fit=False)

    def terminals_changed(self):
        """Сбрасывает расчёт при смене истока или стока"""
        if self.result is not None:
            self.clear_calculation()

    def add_edge(self):
        """Проверяет поля и добавляет ребро в сеть"""
        try:
            source, target = self.from_input.text(), self.to_input.text()
            # Модель проверяет названия даже при программном заполнении полей
            self.network.add_edge(source, target, self.capacity_input.value())
        except ValueError as exc:
            self.error('Ошибка добавления', exc)
            return
        self.from_input.clear()
        self.to_input.clear()
        self.reset_result()
        self.refresh_network()
        self.append_log(f'Добавлено ребро {source} → {target}')

    def delete_edge(self):
        """Удаляет выбранное ребро"""
        rows = self.edge_table.selectionModel().selectedRows()
        if not rows:
            self.statusBar().showMessage('Сначала выберите ребро на графе или в таблице', 4000)
            return
        edge = self.network.edges.pop(rows[0].row())
        self.reset_result()
        self.refresh_network()
        self.append_log(f'Удалено ребро {edge.source} → {edge.target}')

    def load_demo(self):
        """Загружает демонстрационную сеть"""
        network = FlowNetwork()
        for edge in DEMO_EDGES:
            network.add_edge(*edge)
        self.replace_network(network, 'A', 'E')
        self.append_log('Загружен учебный пример')

    def replace_network(self, network, source='', sink=''):
        """Заменяет текущую сеть и её терминальные вершины"""
        self.network = network
        self.positions.clear()
        self.reset_result()
        self.refresh_network(source, sink)

    def clear_network(self):
        """Очищает граф"""
        self.replace_network(FlowNetwork())
        self.append_log('Граф очищен')

    def refresh_network(self, source=None, sink=None):
        """Обновляет таблицу и представление сети"""
        vertices = self.network.vertices
        # Не перерисовываем граф на каждое изменение строки таблицы
        self.edge_table.blockSignals(True)
        self.edge_table.clearSelection()
        self.edge_table.setRowCount(len(self.network))
        for row, edge in enumerate(self.network):
            for col, value in enumerate((edge.source, edge.target, edge.capacity)):
                self.edge_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.edge_table.blockSignals(False)
        # Сохраняем выбранные терминалы, если они остались в сети
        for box, requested, default in [(self.source_box, source, 0), (self.sink_box, sink, len(vertices)-1)]:
            previous = box.currentText() if requested is None else requested
            box.blockSignals(True)
            box.clear()
            box.addItems(vertices)
            box.setCurrentIndex(vertices.index(previous) if previous in vertices else default)
            box.blockSignals(False)
        if len(vertices) > 1 and self.source_box.currentText() == self.sink_box.currentText():
            self.sink_box.setCurrentIndex(len(vertices)-1 if self.source_box.currentIndex() == 0 else 0)
        self.count_label.setText(f'Вершин: {len(vertices)}   Рёбер: {len(self.network)}')
        self.layout_vertices(vertices)
        self.draw_graph(fit=True)

    def layout_vertices(self, vertices):
        """Вычисляет координаты вершин"""
        # Для учебного примера сохраняем привычное расположение вершин
        if not self.positions and set(vertices) == DEMO_VERTICES:
            self.positions = {v: QPointF(x, y) for v, x, y in [('A', 360, 75), ('B', 155, 225), ('C', 265, 440), ('D', 575, 225), ('E', 555, 440)]}
            return
        self.positions = {v: p for v, p in self.positions.items() if v in vertices}
        missing = [v for v in vertices if v not in self.positions]
        if not missing:
            return
        # Заполняем свободные места от центра наружу
        size = max(3, math.ceil(math.sqrt(len(vertices))) + 2)
        while missing:
            candidates = sorted(((x, y) for x in range(-size, size+1) for y in range(-size, size+1)), key=lambda p: (p[0]**2+p[1]**2, p))
            for x, y in candidates:
                point = QPointF(360+x*100, 270+y*100)
                if all(math.hypot(point.x()-p.x(), point.y()-p.y()) >= 90 for p in self.positions.values()):
                    self.positions[missing.pop(0)] = point
                    if not missing:
                        break
            size *= 2

    def update_scene_rect(self):
        """Обновляет границы сцены"""
        rect = self.scene.itemsBoundingRect().adjusted(-35, -35, 35, 35)
        self.scene.setSceneRect(rect)

    def fit_graph(self):
        """Подбирает масштаб для всей сети"""
        if self.positions:
            self.update_scene_rect()
            self.view.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def draw_graph(self, fit=False):
        """Рисует вершины и рёбра"""
        self.flow_pulse_timer.stop()
        self.flow_markers = []
        self.scene.clear()
        if not self.positions:
            self.scene.setSceneRect(0, 0, 720, 500)
            self.view.resetTransform()
            return
        radius = 24 if len(self.positions) <= 25 else 20
        selected = {i.row() for i in self.edge_table.selectionModel().selectedRows()}
        pairs = {(e.source, e.target) for e in self.network}
        for row, edge in enumerate(self.network):
            key = edge.source, edge.target
            p, q = (self.positions[v] for v in key)
            dx, dy = q.x()-p.x(), q.y()-p.y()
            length = max(math.hypot(dx, dy), 1)
            direction = QPointF(dx/length, dy/length)
            normal = QPointF(-direction.y(), direction.x())
            start, end = p + direction*radius, q - direction*(radius+3)
            path = QPainterPath(start)
            # Разводим встречные рёбра по разным дугам
            if key[::-1] in pairs:
                path.quadTo((start+end)/2 + normal*42, end)
            else:
                path.lineTo(end)
            change = self.highlighted.get(key, 0)
            if change < 0:
                color = '#D79554'
            elif change > 0:
                color = '#168D68'
            else:
                color = '#51466F' if row in selected else '#9B91B7'
            item = EdgeItem(path)
            item.setPen(QPen(QColor(color), 3.5 if change or row in selected else 2))
            item.setData(1, row)
            self.scene.addItem(item)
            # Направление стрелки берём по касательной к концу дуги
            tangent = end-path.pointAtPercent(0.95)
            norm = max(math.hypot(tangent.x(), tangent.y()), 1)
            unit = tangent/norm
            base = end-unit*11
            wing = QPointF(-unit.y(), unit.x())*5
            arrow = self.scene.addPolygon(QPolygonF([end, base+wing, base-wing]), QPen(QColor(color)), QBrush(QColor(color)))
            arrow.setData(1, row)
            flow = self.flows.get(key, 0)
            label = str(edge.capacity) if self.result is None else f'{flow}/{edge.capacity}'
            text = self.scene.addText(label, QFont('Segoe UI', 9, QFont.Weight.Bold))
            text.setDefaultTextColor(QColor(color))
            text.setPos(path.pointAtPercent(0.5) + normal*8 - QPointF(text.boundingRect().width()/2, text.boundingRect().height()/2))
            text.setZValue(1)
            text.setData(1, row)
            if change or (self.step_index is None and flow > 0):
                dot = self.scene.addEllipse(-4, -4, 8, 8, QPen(QColor(color)), QBrush(QColor('#55D9A7' if change >= 0 else '#D79554')))
                dot.setZValue(2)
                dot.setData(1, row)
                dot.setPos(end if change < 0 else start)
                self.flow_markers.append((dot, path, change < 0, 0.0))
        for vertex, point in self.positions.items():
            node = self.scene.addEllipse(point.x()-radius, point.y()-radius, radius*2, radius*2, QPen(QColor('#887BB4'), 2), QBrush(QColor('#C8F0E3')))
            node.setData(0, vertex)
            node.setZValue(3)
            font = QFont('Segoe UI', 10, QFont.Weight.Bold)
            text = self.scene.addText(vertex, font)
            text.setDefaultTextColor(QColor('#354F4A'))
            bounds = text.boundingRect()
            # Длинное имя должно помещаться внутри вершины
            scale = min(1.0, (radius*2-5)/bounds.width())
            text.setScale(scale)
            text.setPos(point-QPointF(bounds.width()*scale/2, bounds.height()*scale/2))
            text.setToolTip(vertex)
            text.setData(0, vertex)
            text.setZValue(4)
        if self.flow_markers:
            self.flow_pulse_timer.start()
        if fit:
            self.fit_graph()

    def pulse_flow_markers(self):
        """Обновляет маркеры потока"""
        # При обратном проходе точка движется в другую сторону
        updated = []
        for dot, path, reverse, progress in self.flow_markers:
            progress = (progress+0.045) % 1
            dot.setPos(path.pointAtPercent(1-progress if reverse else progress))
            updated.append((dot, path, reverse, progress))
        self.flow_markers = updated

    def calculate(self):
        """Запускает расчёт максимального потока"""
        try:
            if not len(self.network):
                raise ValueError('Сеть пуста, добавьте рёбра или загрузите пример')
            result = ford_fulkerson(self.network, self.source_box.currentText(), self.sink_box.currentText())
            return result
        except (ValueError, CourseworkError) as exc:
            self.error('Ошибка расчёта', exc)
            return None

    def run_algorithm(self):
        """Выполняет алгоритм для выбранных вершин"""
        self.reset_result()
        self.result = self.calculate()
        if self.result is None:
            self.draw_graph(fit=False)
            return
        self.flows = {(u, v): flow for u, v, flow, _ in self.result.edge_flows}
        self.show_final_result()
        self.draw_graph(fit=False)
        self.update_step_buttons()
        self.append_log(f'Максимальный поток: {self.result.value}')

    def show_final_result(self):
        """Показывает итоговый поток"""
        result = self.result
        self.flow_label.setText(f'Максимальный поток: {result.value}')
        lines = [f'{result.source} → {result.sink}: {result.value}', '', 'Увеличивающие пути:']
        lines.extend(f'{i}. {" → ".join(s["path"])}; +{s["bottleneck"]}; всего {s["total"]}' for i, s in enumerate(result.augmentations, 1))
        lines.extend(['', 'Минимальный разрез: ' + ', '.join(result.min_cut), '', 'Потоки по рёбрам:'])
        lines.extend(f'{u} → {v}: {f}/{c}' for u, v, f, c in result.edge_flows)
        self.output.setPlainText('\n'.join(lines))

    def start_animation(self):
        """Начинает пошаговую демонстрацию"""
        self.reset_result()
        self.result = self.calculate()
        if self.result is None:
            self.draw_graph(fit=False)
            return
        # При отсутствии увеличивающих путей показываем нулевой шаг
        self.show_step(min(1, len(self.result.augmentations)))

    def show_step(self, index):
        """Показывает выбранный шаг расчёта"""
        self.step_index = index
        steps = self.result.augmentations
        self.flows = {}
        # Восстанавливаем поток с начала, чтобы шаг назад работал и для обратных дуг
        for step in steps[:index]:
            for u, v, delta in step['changes']:
                self.flows[u, v] = self.flows.get((u, v), 0)+delta
        self.highlighted = {(u, v): delta for u, v, delta in steps[index-1]['changes']} if index else {}
        total = steps[index-1]['total'] if index else 0
        self.flow_label.setText(f'Текущий поток: {total}')
        lines = [f'Шаг {index} из {len(steps)}']
        if index:
            step = steps[index-1]
            lines += [' → '.join(step['path']), f'Приращение: +{step["bottleneck"]}', f'Общий поток: {total}', 'Зелёный — увеличение, оранжевый — возврат']
        if index == len(steps):
            self.stop_animation()
            self.flow_label.setText(f'Максимальный поток: {total}')
            lines += ['Демонстрация завершена', 'Минимальный разрез: ' + ', '.join(self.result.min_cut)]
        self.output.setPlainText('\n'.join(lines))
        self.draw_graph(fit=False)
        self.update_step_buttons()

    def animate_step(self):
        """Переходит к следующему шагу анимации"""
        if self.step_index is None:
            self.start_animation()
        elif self.step_index < len(self.result.augmentations):
            self.show_step(self.step_index+1)

    def previous_step(self):
        """Возвращается к предыдущему шагу"""
        self.stop_animation()
        if self.step_index is not None and self.step_index > 0:
            self.show_step(self.step_index-1)

    def toggle_animation(self):
        """Переключает воспроизведение анимации"""
        if self.timer.isActive():
            self.stop_animation()
            return
        if self.step_index is None or self.step_index == len(self.result.augmentations):
            self.start_animation()
        if self.result and self.step_index < len(self.result.augmentations):
            self.timer.start()
            self.play_button.setText('Пауза')

    def update_step_buttons(self):
        """Обновляет доступность кнопок навигации"""
        self.back_button.setEnabled(self.step_index is not None and self.step_index > 0)
        self.next_button.setEnabled(self.step_index is None or self.step_index < len(self.result.augmentations))

    def import_edges(self):
        """Загружает рёбра из файла"""
        path, _ = QFileDialog.getOpenFileName(self, 'Импорт сети', '', 'Текстовые файлы (*.txt);;Все файлы (*)')
        if not path:
            return
        try:
            network = read_network(path)
        except (OSError, ValueError) as exc:
            self.error('Ошибка импорта', exc)
            return
        self.replace_network(network)
        self.append_log(f'Сеть загружена: {path}')

    def export_edges(self):
        """Сохраняет рёбра в файл"""
        if not len(self.network):
            self.statusBar().showMessage('Нет рёбер для экспорта', 4000)
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Экспорт сети', 'network.txt', 'Текстовые файлы (*.txt)')
        if not path:
            return
        try:
            write_network(path, self.network)
        except OSError as exc:
            self.error('Ошибка экспорта', exc)
            return
        self.append_log(f'Сеть экспортирована: {path}')
        self.statusBar().showMessage('Сеть экспортирована', 4000)

    def save_to_library(self):
        """Сохраняет текущую сеть под выбранным названием"""
        name, accepted = QInputDialog.getText(self, 'Сохранить сеть в БД', 'Название сети:')
        if not accepted:
            return
        try:
            library.save_network(name, self.network, self.source_box.currentText(), self.sink_box.currentText())
        except (ValueError, library.LibraryError) as exc:
            self.error('Ошибка сохранения', exc)
            return
        self.append_log(f'Сеть сохранена в БД: {name}')
        QMessageBox.information(self, 'Библиотека сетей', 'Сеть сохранена')

    def choose_saved_network(self):
        try:
            rows = library.list_networks()
        except library.LibraryError as exc:
            self.error('Библиотека сетей', exc)
            return None
        if not rows:
            QMessageBox.information(self, 'Библиотека сетей', 'Сохранённых сетей пока нет')
            return None
        # ID не зависит от названия и используется при загрузке и удалении
        choices = {f"{r['id']} | {r['name']} ({r['source']} → {r['sink']}, рёбер: {r['edge_count']})": r for r in rows}
        choice, accepted = QInputDialog.getItem(self, 'Библиотека сетей', 'Выберите сеть:', list(choices), 0, False)
        return choices.get(choice) if accepted else None

    def open_from_library(self):
        row = self.choose_saved_network()
        if row is None:
            return
        if len(self.network) and QMessageBox.question(self, 'Открыть сеть', 'Заменить текущую сеть?') != QMessageBox.StandardButton.Yes:
            return
        try:
            name, network, source, sink = library.load_network(row['id'])
        except (ValueError, library.LibraryError) as exc:
            self.error('Ошибка загрузки', exc)
            return
        self.replace_network(network, source, sink)
        self.append_log(f'Сеть открыта из БД: {name}')

    def delete_from_library(self):
        row = self.choose_saved_network()
        if row is None:
            return
        if QMessageBox.question(self, 'Удалить сеть', f"Удалить сохранённую сеть «{row['name']}»?") != QMessageBox.StandardButton.Yes:
            return
        try:
            library.delete_network(row['id'])
        except library.LibraryError as exc:
            self.error('Ошибка удаления', exc)
            return
        self.append_log(f"Сеть удалена из БД: {row['name']}")

    def show_help(self):
        """Открывает краткую справку"""
        QMessageBox.information(self, 'Краткая справка', HELP_TEXT)

    def show_about(self):
        """Показывает сведения о программе"""
        QMessageBox.information(self, 'О программе', 'Визуализатор максимального потока\nАлгоритм Форда — Фалкерсона с поиском пути в ширину')
