import logging
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox
from coursework.ui import MainWindow


def handle_exception(exc_type, exc_value, traceback):
    """Записывает исключение в журнал и показывает сообщение"""
    logging.critical('Неперехваченная ошибка приложения', exc_info=(exc_type, exc_value, traceback))
    QMessageBox.critical(None, 'Непредвиденная ошибка', f'{exc_value}\nПодробности в журнале logs/coursework.log')


def main():
    """Запускает настольное приложение"""
    project_dir = Path(__file__).resolve().parent.parent
    log_dir = project_dir / 'logs'
    log_dir.mkdir(exist_ok=True)
    logging.basicConfig(filename=log_dir / 'coursework.log', level=logging.INFO,
                        format='%(asctime)s | %(levelname)s | %(message)s')
    app = QApplication(sys.argv)
    app.setApplicationName('Визуализатор потоковых сетей')
    sys.excepthook = handle_exception
    # Docker запускается отдельно, открытие окна не зависит от доступности БД
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
