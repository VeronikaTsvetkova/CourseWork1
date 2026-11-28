from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QFormLayout, QLineEdit,
    QSpinBox, QPushButton, QTableWidget, QTableWidgetItem, QLabel, QMessageBox
)
from coursework.core.models import FlowNetwork
from coursework.core.algorithms import ford_fulkerson
from coursework.core.network_io import DEMO_EDGES
from coursework.core.exceptions import CourseworkError


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Курсовая работа')
        self.resize(680, 520)
        self.network = FlowNetwork()
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        form = QFormLayout()
        self.start = QLineEdit()
        self.end = QLineEdit()
        self.capacity = QSpinBox()
        self.capacity.setRange(1, 1_000_000_000)
        self.capacity.setValue(10)
        self.source = QLineEdit('A')
        self.sink = QLineEdit('E')
        for title, field in [('Начальная вершина', self.start), ('Конечная вершина', self.end),
                             ('Пропускная способность', self.capacity), ('Исток', self.source),
                             ('Сток', self.sink)]:
            form.addRow(title, field)
        layout.addLayout(form)
        for title, action in [('Добавить ребро', self.add_edge), ('Загрузить пример', self.load_demo),
                              ('Очистить граф', self.clear), ('Рассчитать максимальный поток', self.calculate)]:
            button = QPushButton(title)
            button.clicked.connect(action)
            layout.addWidget(button)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['Откуда', 'Куда', 'Ёмкость'])
        layout.addWidget(self.table)
        self.result = QLabel('Максимальный поток: —')
        layout.addWidget(self.result)

    def refresh(self):
        self.table.setRowCount(len(self.network))
        for row, edge in enumerate(self.network):
            for col, value in enumerate((edge.source, edge.target, edge.capacity)):
                self.table.setItem(row, col, QTableWidgetItem(str(value)))
        self.result.setText('Максимальный поток: —')

    def add_edge(self):
        try:
            self.network.add_edge(self.start.text().strip(), self.end.text().strip(), self.capacity.value())
            self.refresh()
        except (ValueError, CourseworkError) as exc:
            QMessageBox.warning(self, 'Ошибка', str(exc))

    def load_demo(self):
        self.network = FlowNetwork()
        for edge in DEMO_EDGES:
            self.network.add_edge(*edge)
        self.source.setText('A')
        self.sink.setText('E')
        self.refresh()

    def clear(self):
        self.network = FlowNetwork()
        self.refresh()

    def calculate(self):
        try:
            result = ford_fulkerson(self.network, self.source.text().strip(), self.sink.text().strip())
            self.result.setText(f'Максимальный поток: {result.value}')
        except (ValueError, CourseworkError) as exc:
            QMessageBox.warning(self, 'Ошибка расчёта', str(exc))
