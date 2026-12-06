# Общая библиотека сетей для настольной и веб-версий
import json
import logging
import os
from contextlib import contextmanager
from pathlib import Path

from coursework.core.models import FlowNetwork


class LibraryError(RuntimeError):
    """Ошибка работы с PostgreSQL"""


class NetworkNotFound(LibraryError):
    """Сохранённая сеть не найдена"""


def validate_network(network, source, sink):
    # Проверяем терминалы до обращения к базе
    if not len(network):
        raise ValueError('Добавьте рёбра или загрузите пример')
    if source == sink or source not in network.vertices or sink not in network.vertices:
        raise ValueError('Выберите разные исток и сток из вершин сети')


def connection_info():
    return os.getenv('DATABASE_URL') or (
        'host=127.0.0.1 port=5433 dbname=coursework user=coursework password=coursework'
    )


@contextmanager
def _connection():
    try:
        import psycopg
    except ImportError as exc:
        raise LibraryError('Не установлен драйвер psycopg') from exc
    try:
        with psycopg.connect(connection_info(), connect_timeout=3,
                             options='-c statement_timeout=5000') as conn:
            # Создаём таблицу и в старом томе Docker, где init.sql уже не запускается
            if not conn.execute("SELECT to_regclass('saved_networks')").fetchone()[0]:
                # Два интерфейса могут впервые открыть библиотеку одновременно
                conn.execute('SELECT pg_advisory_xact_lock(726413002)')
                conn.execute((Path(__file__).resolve().parents[2] / 'database' / 'init.sql').read_text(encoding='utf-8'))
            yield conn
    except psycopg.errors.UniqueViolation as exc:
        raise ValueError('Сеть с таким названием уже существует') from exc
    except psycopg.Error as exc:
        # В журнал не выводим строку подключения с паролем
        logging.warning('Ошибка PostgreSQL: %s, SQLSTATE=%s', type(exc).__name__, exc.sqlstate)
        raise LibraryError('PostgreSQL недоступен. Проверьте запуск БД, порт и DATABASE_URL') from exc


def save_network(name, network, source, sink):
    name = name.strip()
    if not 1 <= len(name) <= 100:
        raise ValueError('Введите название сети от 1 до 100 символов')
    validate_network(network, source, sink)
    # Храним исходные ёмкости, а не промежуточные потоки алгоритма
    edges = [{'source': e.source, 'target': e.target, 'capacity': e.capacity} for e in network]
    with _connection() as conn:
        return conn.execute('''INSERT INTO saved_networks (name, source, sink, edges)
            VALUES (%s, %s, %s, %s::jsonb) RETURNING id''',
            (name, source, sink, json.dumps(edges))).fetchone()[0]


def list_networks():
    with _connection() as conn:
        rows = conn.execute('''SELECT id, name, source, sink, jsonb_array_length(edges), created_at
            FROM saved_networks ORDER BY created_at DESC, id DESC''').fetchall()
    return [dict(zip(('id', 'name', 'source', 'sink', 'edge_count', 'created_at'), row)) for row in rows]


def load_network(network_id):
    with _connection() as conn:
        row = conn.execute('SELECT name, source, sink, edges FROM saved_networks WHERE id = %s', (network_id,)).fetchone()
    if row is None:
        raise NetworkNotFound('Сеть не найдена')
    name, source, sink, edges = row
    network = FlowNetwork()
    # При загрузке снова проверяем данные через модель графа
    for edge in edges:
        network.add_edge(edge['source'], edge['target'], edge['capacity'])
    validate_network(network, source, sink)
    return name, network, source, sink


def delete_network(network_id):
    with _connection() as conn:
        if not conn.execute('DELETE FROM saved_networks WHERE id = %s RETURNING id', (network_id,)).fetchone():
            raise NetworkNotFound('Сеть не найдена')
