import pytest
from coursework.core import library
from coursework.core.models import FlowNetwork


def test_empty_network():
    # Пустую сеть нельзя сохранить даже при доступной базе
    with pytest.raises(ValueError, match='Добавьте рёбра'):
        library.save_network('Пустая сеть', FlowNetwork(), 'A', 'B')


def test_missing_terminal():
    network = FlowNetwork()
    network.add_edge('A', 'B', 5)
    with pytest.raises(ValueError, match='исток и сток'):
        library.save_network('Сеть', network, 'A', 'C')
