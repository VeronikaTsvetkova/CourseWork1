# Модели предметной области: вершины, рёбра, сеть и результат вычисления
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

# Общая проверка для ручного ввода, импорта и расчёта через API
LABEL_PATTERN = r'[A-Z]{1,12}'
LABEL_ERROR = 'Обозначения вершин должны содержать только заглавные английские буквы'


def valid_label(label):
    """Проверяет допустимость имени вершины"""
    return isinstance(label, str) and re.fullmatch(LABEL_PATTERN, label) is not None


class GraphEntity(ABC):
    """Базовый класс объектов потоковой сети"""
    def __str__(self):
        """Возвращает описание объекта"""
        return self.describe()

    def __repr__(self):
        """Возвращает представление для отладки"""
        return f"{type(self).__name__}({self.describe()!r})"

    @abstractmethod
    def describe(self) -> str:
        """Формирует текстовое описание объекта"""
        raise NotImplementedError

@dataclass
class Edge(GraphEntity):
    """Ориентированное ребро с ёмкостью и потоком"""
    source: str
    target: str
    capacity: int
    flow: int = 0

    def __post_init__(self):
        """Проверяет вершины и пропускную способность"""
        if not all(valid_label(v) for v in (self.source, self.target)):
            raise ValueError(LABEL_ERROR)
        # Петли не участвуют в поиске пути от истока к стоку
        if self.source == self.target:
            raise ValueError('Ребро должно соединять разные вершины')
        # В Python bool считается разновидностью int, поэтому исключаем его отдельно
        if isinstance(self.capacity, bool) or not isinstance(self.capacity, int) or self.capacity <= 0:
            raise ValueError('Пропускная способность должна быть положительным целым числом')
        if self.capacity > 1_000_000_000:
            raise ValueError('Пропускная способность не должна превышать 1 000 000 000')

    @property
    def residual_capacity(self):
        """Возвращает свободную ёмкость ребра"""
        return self.capacity - self.flow

    def describe(self):
        """Описывает направление и заполнение ребра"""
        return f'{self.source} → {self.target}: {self.flow}/{self.capacity}'

    def __repr__(self):
        """Возвращает параметры ребра для отладки"""
        return f'Edge({self.source!r}, {self.target!r}, {self.capacity}, {self.flow})'

@dataclass
class FlowNetwork(GraphEntity):
    """Сеть ориентированных рёбер"""
    edges: list[Edge] = field(default_factory=list)

    def add_edge(self, source, target, capacity):
        """Проверяет и добавляет ребро"""
        if len(self.edges) >= 500:
            raise ValueError('Сеть не может содержать более 500 рёбер')
        edge = Edge(source, target, capacity)
        # Встречное ребро допустимо, повтор ребра в том же направлении — нет
        if any(e.source == edge.source and e.target == edge.target for e in self.edges):
            raise ValueError(f'Ребро {source} → {target} уже существует')
        self.edges.append(edge)

    @property
    def vertices(self):
        """Возвращает упорядоченные имена вершин"""
        # Вершины получаем из концов рёбер, не храним отдельный список
        return sorted({v for e in self.edges for v in (e.source, e.target)})

    def describe(self):
        """Описывает размер сети"""
        return f'Сеть: {len(self.vertices)} вершин, {len(self.edges)} рёбер'

    def copy(self):
        """Создаёт копию сети"""
        # Копируем и сами рёбра, чтобы изменение копии не затронуло оригинал
        return FlowNetwork([Edge(e.source, e.target, e.capacity, e.flow) for e in self.edges])

    def __len__(self):
        """Возвращает число рёбер"""
        return len(self.edges)

    def __iter__(self):
        """Перебирает рёбра сети"""
        return iter(self.edges)

    def __repr__(self):
        """Возвращает представление сети для отладки"""
        return f'FlowNetwork(edges={self.edges!r})'

@dataclass
class FlowResult(GraphEntity):
    """Результат расчёта максимального потока"""
    value: int
    source: str
    sink: str
    edge_flows: list[tuple[str, str, int, int]]
    augmentations: list[dict]
    min_cut: list[str]

    def describe(self):
        """Описывает результат расчёта"""
        return f'Максимальный поток: {self.value}'

    def __repr__(self):
        """Возвращает представление результата для отладки"""
        return f'FlowResult(value={self.value}, source={self.source!r}, sink={self.sink!r})'
