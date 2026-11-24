# Специализированные исключения для ошибок входных данных и вычислений
class CourseworkError(Exception):
    """Базовая ошибка приложения"""
    def __repr__(self):
        """Возвращает описание исключения для отладки"""
        return f"{type(self).__name__}({str(self)!r})"

class GraphValidationError(CourseworkError):
    """Ошибка проверки графа"""
    pass
