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
        assert client.get('/api/report/summary').json()['count']==4
        assert 1.9<client.get('/api/ml/fit').json()['slope']<2.1
        assert client.get('/modules/ml/app.js').status_code==200
