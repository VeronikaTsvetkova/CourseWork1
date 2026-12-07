from fastapi.testclient import TestClient

from coursework import web


client = TestClient(web.app)


def test_workspace():
    """Главная страница открывает рабочую область графа"""
    page = client.get('/')
    assert page.status_code == 200
    assert 'Пошаговая демонстрация' in page.text
    assert 'Рёбра сети' in page.text


def test_step_changes():
    """Ответ расчёта содержит путь и изменения рёбер для анимации"""
    response = client.post('/api/calculate', json={
        'edges': [{'source': 'A', 'target': 'B', 'capacity': 5}], 'source': 'A', 'sink': 'B'
    })
    assert response.status_code == 200
    assert response.json()['augmentations'] == [
        {'path': ['A', 'B'], 'total': 5, 'bottleneck': 5, 'changes': [['A', 'B', 5]]}
    ]


def test_invalid_terminals():
    """Совпадающие исток и сток вызывают понятную ошибку"""
    response = client.post('/api/calculate', json={
        'edges': [{'source': 'A', 'target': 'B', 'capacity': 5}], 'source': 'A', 'sink': 'A'
    })
    assert response.status_code == 422
    assert 'должны различаться' in response.json()['detail']


def test_library_unavailable(monkeypatch):
    # Недоступная БД не мешает обычному расчёту
    def unavailable():
        raise web.library.LibraryError('Не удалось подключиться к PostgreSQL')

    monkeypatch.setattr(web.library, 'list_networks', unavailable)
    response = client.get('/api/networks')
    assert response.status_code == 503
    assert 'PostgreSQL' in response.json()['detail']
    assert client.post('/api/calculate', json=PAYLOAD).status_code == 200


PAYLOAD = {'edges': [{'source': 'A', 'target': 'B', 'capacity': 5}], 'source': 'A', 'sink': 'B'}


def test_library_save(monkeypatch):
    # API передаёт в библиотеку проверенную модель сети
    def save(name, network, source, sink):
        assert (name, source, sink) == ('Моя сеть', 'A', 'B')
        assert network.edges[0].capacity == 5
        return 12

    monkeypatch.setattr(web.library, 'save_network', save)
    response = client.post('/api/networks', json={**PAYLOAD, 'name': 'Моя сеть'})
    assert response.status_code == 201
    assert response.json() == {'id': 12}


def test_library_list(monkeypatch):
    # Список содержит метаданные, полный граф загружается отдельно
    monkeypatch.setattr(web.library, 'list_networks', lambda: [{'id': 12, 'name': 'Моя сеть', 'edge_count': 1}])
    assert client.get('/api/networks').json()[0]['edge_count'] == 1


def test_library_open(monkeypatch):
    from coursework.core.models import FlowNetwork
    network = FlowNetwork()
    network.add_edge('A', 'B', 5)
    monkeypatch.setattr(web.library, 'load_network', lambda network_id: ('Моя сеть', network, 'A', 'B'))
    assert client.get('/api/networks/12').json() == {**PAYLOAD, 'id': 12, 'name': 'Моя сеть'}


def test_library_delete(monkeypatch):
    deleted = []
    monkeypatch.setattr(web.library, 'delete_network', deleted.append)
    assert client.delete('/api/networks/12').json() == {'deleted': True}
    assert deleted == [12]


def test_library_missing(monkeypatch):
    def missing(network_id):
        raise web.library.NetworkNotFound('Сеть не найдена')
    monkeypatch.setattr(web.library, 'load_network', missing)
    monkeypatch.setattr(web.library, 'delete_network', missing)
    assert client.get('/api/networks/12').status_code == 404
    assert client.delete('/api/networks/12').status_code == 404


def test_library_invalid_terminals():
    # Ошибка терминалов обнаруживается до подключения к PostgreSQL
    assert client.post('/api/networks', json={**PAYLOAD, 'name': 'Сеть', 'sink': 'A'}).status_code == 422


def test_library_invalid_label():
    assert client.post('/api/networks', json={**PAYLOAD, 'name': 'Сеть', 'source': 'a'}).status_code == 422


def test_library_empty_name():
    assert client.post('/api/networks', json={**PAYLOAD, 'name': '   '}).status_code == 422
