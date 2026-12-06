from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from ukernel import Module, create_app
from ukernel.security import password_hash
from ukernel.storage import Store
from ukernel.events import EventBus
from ukernel.core import resolve
from uk_data import module as data
from uk_report import module as report
from uk_projects import module as projects
from uk_kanban import module as kanban

HEAD={'X-UKernel-Request':'1'}
def app(tmp_path,auth=True):
    config=tmp_path/'soft.toml';config.write_text(f'[auth]\nenabled = {str(auth).lower()}\n')
    return create_app(config,modules=[data(),report(),projects(),kanban()])
def account(a,name,perms): a.state.store.scope('_users').set(name,{'password':password_hash('test-password-123'),'permissions':perms})
def login(c,name): return c.post('/kernel/api/login',json={'username':name,'password':'test-password-123'},headers=HEAD)
def test_auth_permissions(tmp_path):
    a=app(tmp_path);account(a,'reader',['data.read']);account(a,'admin',['*'])
    with TestClient(a) as c:
        assert c.get('/api/report/summary').status_code==401
        assert c.get('/kernel/api/config').status_code==401
        assert c.post('/kernel/api/login',json={'username':'reader','password':'wrong'},headers=HEAD).status_code==401
        assert login(c,'reader').status_code==200
        assert c.get('/api/report/summary').status_code==200
        assert c.get('/api/kanban/tasks').status_code==403
        assert {m['id'] for m in c.get('/kernel/api/config').json()['modules']}=={'data','report'}
        assert c.put('/api/data/rows',json=[],headers=HEAD).status_code==403
        assert login(c,'admin').status_code==200
        assert c.put('/api/data/rows',json=[]).status_code==403
        assert c.put('/api/data/rows',json=[],headers=HEAD).status_code==200
        token=c.cookies.get('ukernel_session');assert c.post('/kernel/api/logout',headers=HEAD).status_code==200
        c.cookies.set('ukernel_session',token);assert c.get('/api/report/summary').status_code==401

def test_persistent_plugins(tmp_path):
    with TestClient(app(tmp_path,False)) as c:
        assert c.put('/api/data/rows',json=[{'x':1,'y':8}],headers=HEAD).status_code==200
        task=c.post('/api/projects/tasks',json={'title':'Validate model'},headers=HEAD).json()
        assert c.patch('/api/kanban/tasks/'+task['id'],json={'status':'done'},headers=HEAD).status_code==200
        assert c.patch('/api/kanban/tasks/missing',json={'status':'done'},headers=HEAD).status_code==404
    with TestClient(app(tmp_path,False)) as c:
        summary=c.get('/api/report/summary').json();assert (summary['count'],summary['mean_y'],summary['stdev_y'])==(1,8,0)
        assert c.get('/api/projects/tasks').json()[0]['status']=='done'

def test_storage(tmp_path):
    s=Store(tmp_path/'db');a=s.scope('a');b=s.scope('b');a.set('key',1)
    assert b.get('key') is None
    assert a.update('key',lambda x:x+1)==2
    with pytest.raises(ZeroDivisionError): a.update('key',lambda x:x/0)
    assert a.get('key')==2
    a.delete('key');assert a.get('key') is None

def test_events():
    bus=EventBus();seen=[];off=bus.subscribe('event',seen.append);bus.emit('event',1);off();bus.emit('event',2);assert seen==[1]

def test_sdk_version():
    with pytest.raises(ValueError):resolve([Module('new','New',sdk_version=9)])

def test_lifecycle(tmp_path):
    p=tmp_path/'soft.toml';p.write_text('');seen=[]
    async def start(ctx):seen.append('start '+ctx.module.id)
    def stop(ctx):seen.append('stop '+ctx.module.id)
    with TestClient(create_app(p,modules=[Module('b','B','leaf','a',startup=start,shutdown=stop),Module('a','A',startup=start,shutdown=stop)])): pass
    assert seen==['start a','start b','stop b','stop a']

def test_regression_and_distribution(tmp_path):
    from uk_ml import module as ml
    config=tmp_path/'soft.toml';config.write_text('[auth]\nenabled = false\n')
    with TestClient(create_app(config,modules=[data(),report(),ml()])) as c:
        c.put('/api/data/rows',json=[{'x':x,'y':2*x+1} for x in range(10)],headers=HEAD)
        fit=c.get('/api/ml/fit').json()
        assert round(fit['slope'],9)==2 and round(fit['intercept'],9)==1 and round(fit['r2'],9)==1 and len(fit['points'])==10
        assert round(c.get('/api/ml/predict',params={'x':20}).json()['y'],9)==41
        c.put('/api/data/rows',json=[{'x':1,'y':1}],headers=HEAD);assert c.get('/api/ml/fit').status_code==422
        c.put('/api/data/rows',json=[{'x':x,'y':x} for x in range(60)],headers=HEAD)
        summary=c.get('/api/report/summary').json()
        assert (summary['min_y'],summary['max_y'])==(0,59) and sum(b['count'] for b in summary['histogram'])==60 and len(summary['histogram'])==6
        c.put('/api/data/rows',json=[],headers=HEAD);assert c.get('/api/report/summary').json()['histogram']==[]

def test_projects_priority_and_seed(tmp_path):
    config=tmp_path/'soft.toml';config.write_text('[auth]\nenabled = false\n[[module.projects.seed]]\ntitle = "Seeded"\nstatus = "doing"\npriority = "high"\n')
    with TestClient(create_app(config,modules=[projects(),kanban()])) as c:
        seeded=c.get('/api/projects/tasks').json();assert [(t['title'],t['status'],t['priority']) for t in seeded]==[('Seeded','doing','high')]
        assert c.post('/api/projects/tasks',json={'title':'New'},headers=HEAD).json()['priority']=='medium'
        assert c.post('/api/projects/tasks',json={'title':'Bad','priority':'urgent'},headers=HEAD).status_code==422
    with TestClient(create_app(config,modules=[projects(),kanban()])) as c:
        assert len(c.get('/api/projects/tasks').json())==2
