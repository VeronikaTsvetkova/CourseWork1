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


