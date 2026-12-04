from pathlib import Path


def test_workspace_title():
    page = Path(__file__).resolve().parents[1] / 'coursework' / 'workspace.html'
    assert '<title>Визуализатор потоковых сетей</title>' in page.read_text(encoding='utf-8')
