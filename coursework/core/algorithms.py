# Реализация поиска максимального потока и построения минимального разреза
from collections import deque
from .models import FlowResult, valid_label, LABEL_ERROR
from .exceptions import GraphValidationError

class _ResidualArc:
    """Дуга остаточной сети"""
    __slots__ = ('to', 'capacity', 'reverse', 'original')

    def __init__(self, to, capacity, reverse=None, original=None):
        """Сохраняет параметры дуги и обратную связь"""
        self.to = to
        self.capacity = capacity
        self.reverse = reverse
        self.original = original

class MaxFlowAlgorithm:
    """Алгоритм поиска максимального потока"""
    def __init__(self, network):
        """Сохраняет исходную сеть"""
        self.edges = list(network)
        self.vertices = network.vertices

    def __str__(self):
        """Возвращает название алгоритма"""
        return f'MaxFlowAlgorithm(vertices={len(self.vertices)}, edges={len(self.edges)})'

    def __repr__(self):
        """Возвращает представление алгоритма для отладки"""
        return f'MaxFlowAlgorithm(edges={len(self.edges)})'

    def run(self, source, sink):
        """Ищет увеличивающие пути и вычисляет максимальный поток"""
        if not all(valid_label(v) for v in (source, sink)):
            raise GraphValidationError(LABEL_ERROR)
        if len(self.edges) > 500:
            raise GraphValidationError('Сеть не может содержать более 500 рёбер')
        if source == sink:
            raise GraphValidationError('Исток и сток должны различаться')
        if source not in self.vertices or sink not in self.vertices:
            raise GraphValidationError('Исток и сток должны присутствовать в сети')

        # У каждого исходного ребра своя пара дуг, даже если встречное ребро уже есть
        residual = {vertex: [] for vertex in self.vertices}
        originals = []
        for edge in self.edges:
            forward = _ResidualArc(edge.target, edge.capacity, original=edge)
            backward = _ResidualArc(edge.source, 0)
            forward.reverse = backward
            backward.reverse = forward
            residual[edge.source].append(forward)
            residual[edge.target].append(backward)
            originals.append((edge, forward))

        augmentations = []
        total = 0
        while True:
            # BFS находит кратчайший увеличивающий путь по числу рёбер
            parent = {source: None}
            parent_arc = {}
            queue = deque([source])
            while queue and sink not in parent:
                u = queue.popleft()
                for arc in residual[u]:
                    if arc.capacity > 0 and arc.to not in parent:
                        parent[arc.to] = u
                        parent_arc[arc.to] = arc
                        queue.append(arc.to)
                        if arc.to == sink:
                            break
            # Если сток недостижим, увеличивать поток больше некуда
            if sink not in parent:
                break

            # Идём от стока к истоку и ищем самое узкое ребро пути
            path = []
            current = sink
            bottleneck = None
            while current != source:
                arc = parent_arc[current]
                path.append(current)
                bottleneck = arc.capacity if bottleneck is None else min(bottleneck, arc.capacity)
                current = parent[current]
            path.append(source)
            path.reverse()

            # Запоминаем изменения для пошаговой демонстрации
            changes = []
            current = sink
            while current != source:
                arc = parent_arc[current]
                edge = arc.original or arc.reverse.original
                # Проход по обратной дуге уменьшает поток исходного ребра
                delta = bottleneck if arc.original is not None else -bottleneck
                changes.append((edge.source, edge.target, delta))
                # Освобождаем возможность отменить часть потока в обратном направлении
                arc.capacity -= bottleneck
                arc.reverse.capacity += bottleneck
                current = parent[current]
            total += bottleneck
            augmentations.append({'path': path, 'bottleneck': bottleneck, 'total': total, 'changes': changes[::-1]})

        # Достижимые из истока вершины образуют одну сторону минимального разреза
        reachable = {source}
        queue = deque([source])
        while queue:
            u = queue.popleft()
            for arc in residual[u]:
                if arc.capacity > 0 and arc.to not in reachable:
                    reachable.add(arc.to)
                    queue.append(arc.to)

        # Поток равен разнице исходной и оставшейся пропускной способности
        edge_flows = [(edge.source, edge.target, edge.capacity - arc.capacity, edge.capacity)
                      for edge, arc in originals]
        return FlowResult(total, source, sink, edge_flows, augmentations, sorted(reachable))

def ford_fulkerson(network, source, sink):
    """Рассчитывает поток между истоком и стоком"""
    return MaxFlowAlgorithm(network).run(source, sink)
