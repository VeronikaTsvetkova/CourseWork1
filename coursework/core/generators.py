# Вспомогательные генераторы тестовых и демонстрационных сетей

def edge_rows(edges):
    """Перебирает строки с параметрами рёбер"""
    # Возвращаем рёбра по одному, без промежуточного списка
    yield from ((e.source, e.target, e.capacity) for e in edges)

def positive_capacity_edges(edges):
    """Выбирает рёбра положительной ёмкости"""
    return filter(lambda row: row[2] > 0, edge_rows(edges))

def pair_path(path):
    """Перебирает соседние вершины пути"""
    # Сдвиг списка на один элемент даёт пары соседних вершин
    return zip(path, path[1:])

def format_edge_rows(edges):
    """Форматирует строки с параметрами рёбер"""
    return list(map(lambda row: f'{row[0]} → {row[1]} ({row[2]})', edge_rows(edges)))
