from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from ukernel.core import Module, resolve, create_app

def test_order():
    a=Module('data','Data',provides=('query',)); b=Module('report','Report','leaf','data',('query',))
    assert resolve([b,a]) == [a,b]

def test_missing_parent():
    with pytest.raises(ValueError): resolve([Module('report','Report','leaf','data')])

def test_cycle():
    with pytest.raises(ValueError): resolve([Module('a','A',parent='b'),Module('b','B',parent='a')])

def test_missing_capability():
    with pytest.raises(ValueError): resolve([Module('a','A',requires=('missing',))])

def test_demo(tmp_path):
    from uk_data import module as data
    from uk_report import module as report
    from uk_ml import module as ml
    config=tmp_path/'soft.toml'; config.write_text('[auth]\nenabled = false\n')
    with TestClient(create_app(config,modules=[ml(),report(),data()])) as client:
        assert client.get('/').status_code==200
        assert client.get('/api/report/summary').json()['count']==12
        assert 1.9<client.get('/api/ml/fit').json()['slope']<2.1
        assert client.get('/modules/ml/app.js').status_code==200

def test_theme_lint_and_scaffold(tmp_path, monkeypatch, capsys):
    from ukernel.theme import contrast, lint_theme
    from ukernel.cli import main
    import sys
    assert round(contrast('#000000', '#FFFFFF'), 1) == 21.0 and contrast('red', '#fff') is None
    assert lint_theme({'brand': '#0F766E', 'brand_dark': '#2DD4BF'}) == [] and lint_theme({}) == []
    assert 'white text' in lint_theme({'primary': '#7AA2FF'})[0] and 'dark surface' in lint_theme({'brand_dark': '#1D4ED8'})[0]
    monkeypatch.chdir(tmp_path)
    for argv in (['ukernel', 'init', 'app', '--dev'], ['ukernel', 'new-plugin', 'stock', '--directory', 'app/plugins'], ['ukernel', 'new-plugin', 'shelf', '--parent', 'stock', '--directory', 'app/plugins']):
        monkeypatch.setattr(sys, 'argv', argv); main()
    soft = (tmp_path / 'app' / 'soft.toml').read_text()
    assert 'enabled = false' in soft and 'name = "app"' in soft
    leaf = (tmp_path / 'app/plugins/shelf/src/uk_shelf/__init__.py').read_text()
    assert "kind='leaf', parent='stock'" in leaf and "icon='box'" in leaf
    assert 'ukernel-stock' in (tmp_path / 'app/plugins/stock/pyproject.toml').read_text()
