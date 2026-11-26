import pytest

from coursework.core.algorithms import ford_fulkerson
from coursework.core.models import FlowNetwork
from coursework.core.network_io import DEMO_EDGES, read_network, write_network


def test_demo_maximum_flow():
    """В демонстрационной сети максимальный поток из A в E равен 80"""
    network = FlowNetwork()
    for edge in DEMO_EDGES:
        network.add_edge(*edge)
    assert ford_fulkerson(network, 'A', 'E').value == 80


def test_disconnected_network():
    """Без пути от истока до стока поток равен нулю"""
    network = FlowNetwork()
    network.add_edge('S', 'A', 5)
    network.add_edge('B', 'T', 4)
    assert ford_fulkerson(network, 'S', 'T').value == 0


def test_invalid_vertex():
    """При добавлении ребра имя вершины с цифрой отклоняется"""
    network = FlowNetwork()
    with pytest.raises(ValueError, match='вершин'):
        network.add_edge('A1', 'B', 5)
    assert len(network) == 0


def test_zero_capacity():
    """Ребро с нулевой пропускной способностью отклоняется"""
    with pytest.raises(ValueError, match='положительным'):
        FlowNetwork().add_edge('A', 'B', 0)


def test_save_and_load(tmp_path):
    """После сохранения и загрузки сеть сохраняет рёбра и их ёмкости"""
    network = FlowNetwork()
    network.add_edge('A', 'B', 12)
    network.add_edge('B', 'C', 7)
    path = tmp_path / 'network.txt'
    write_network(path, network)
    assert read_network(path) == network


def test_duplicate_edge():
    """Повторное ребро в том же направлении отклоняется"""
    network = FlowNetwork()
    network.add_edge('S', 'T', 4)
    with pytest.raises(ValueError, match='уже существует'):
        network.add_edge('S', 'T', 8)


def test_self_loop():
    """Петлю нельзя добавить в сеть"""
    with pytest.raises(ValueError, match='разные вершины'):
        FlowNetwork().add_edge('A', 'A', 1)


def test_antiparallel_edges():
    """Встречные рёбра сохраняют независимые потоки"""
    network = FlowNetwork()
    network.add_edge('S', 'T', 4)
    network.add_edge('T', 'S', 7)
    result = ford_fulkerson(network, 'S', 'T')
    assert result.edge_flows == [('S', 'T', 4, 4), ('T', 'S', 0, 7)]


def test_bottleneck():
    """Ёмкость самого узкого ребра ограничивает поток по пути"""
    network = FlowNetwork()
    network.add_edge('S', 'A', 10)
    network.add_edge('A', 'T', 3)
    assert ford_fulkerson(network, 'S', 'T').value == 3


def test_min_cut():
    """После насыщения первого ребра на стороне истока остаётся одна вершина"""
    network = FlowNetwork()
    network.add_edge('S', 'A', 2)
    network.add_edge('A', 'T', 5)
    assert ford_fulkerson(network, 'S', 'T').min_cut == ['S']


def test_invalid_import(tmp_path):
    """Импорт указывает номер строки с ошибочной ёмкостью"""
    path = tmp_path / 'network.txt'
    path.write_text('A B 2\nB C 0\n')
    with pytest.raises(ValueError, match='Строка 2'):
        read_network(path)
