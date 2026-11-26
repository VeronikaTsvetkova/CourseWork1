from pathlib import Path
from .models import FlowNetwork, valid_label

DEMO_EDGES = [
    ('A', 'B', 30), ('A', 'D', 10), ('A', 'C', 40),
    ('B', 'C', 50), ('B', 'E', 40), ('C', 'D', 20),
    ('C', 'E', 30), ('D', 'E', 30),
]
DEMO_VERTICES = set('ABCDE')


def read_network(path):
    """Читает потоковую сеть из файла"""
    network = FlowNetwork()
    # utf-8-sig позволяет читать TXT с BOM, сохранённый в Windows
    for number, line in enumerate(Path(path).read_text(encoding='utf-8-sig').splitlines(), 1):
        if not line.strip():
            continue
        try:
            source, target, capacity = line.split()
            # Имена и ёмкость проверяются при добавлении ребра
            network.add_edge(source, target, int(capacity))
        except ValueError as exc:
            raise ValueError(f'Строка {number}: {exc}') from exc
    if not len(network):
        raise ValueError('Файл не содержит рёбер')
    return network


def write_network(path, network):
    """Записывает потоковую сеть в файл"""
    # В файл идут только рёбра, без координат и вычисленных потоков
    Path(path).write_text(''.join(f'{e.source} {e.target} {e.capacity}\n' for e in network), encoding='utf-8')
