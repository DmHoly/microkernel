import logging

import pytest
from fastapi.testclient import TestClient
from uk_data import module as data
from uk_projects import module as projects

from ukernel import Module, create_app
from ukernel.security import Throttle, account_record

HEAD = {'X-UKernel-Request': '1'}
PASSWORD = 'correct-horse-battery'  # noqa: S105 - test fixture, not a credential
LOCAL = ('127.0.0.1', 50000)


def make_app(tmp_path, auth='enabled = true', modules=None):
    config = tmp_path / 'soft.toml'
    config.write_text(f'[auth]\n{auth}\n')
    return create_app(config, modules=modules or [data(), projects()])


def add_user(app, name, permissions, role=None, active=True):
    app.state.store.scope('_users').set(name, account_record(PASSWORD, permissions, role, active))


def sign_in(client, name):
    response = client.post('/kernel/api/login', json={'username': name, 'password': PASSWORD}, headers=HEAD)
    assert response.status_code == 200, response.text


@pytest.fixture
def admin_client(tmp_path):
    app = make_app(tmp_path)
    add_user(app, 'root', ['*'], 'admin')
    with TestClient(app) as client:
        sign_in(client, 'root')
        yield client


def test_permission_catalogue_comes_from_modules(admin_client):
    body = admin_client.get('/kernel/api/admin/permissions').json()
    assert {g['id']: g['permissions'] for g in body['groups']} == {'data': ['data.read', 'data.write'], 'projects': ['projects.read', 'projects.write']}
    assert body['roles']['admin'] == ['*'] and 'data.write' in body['roles']['member']
    assert body['roles']['guest'] == ['data.read', 'projects.read']


def test_admin_endpoints_require_an_administrator(tmp_path):
    app = make_app(tmp_path)
    add_user(app, 'root', ['*'], 'admin')
    add_user(app, 'reader', ['data.read'], 'custom')
    with TestClient(app) as client:
        for path in ('accounts', 'overview', 'modules', 'events', 'permissions'):
            assert client.get(f'/kernel/api/admin/{path}').status_code == 401
        sign_in(client, 'reader')
        for path in ('accounts', 'overview', 'modules', 'events', 'permissions'):
            assert client.get(f'/kernel/api/admin/{path}').status_code == 403
        assert client.post('/kernel/api/admin/accounts', json={'username': 'x', 'password': PASSWORD}, headers=HEAD).status_code == 403


def test_account_lifecycle(admin_client):
    created = admin_client.post('/kernel/api/admin/accounts', json={'username': 'ana', 'password': PASSWORD, 'role': 'member'}, headers=HEAD)
    assert created.status_code == 201 and created.json()['permissions'] == ['data.read', 'data.write', 'projects.read', 'projects.write']
    assert 'password' not in created.json()
    assert admin_client.post('/kernel/api/admin/accounts', json={'username': 'ana', 'password': PASSWORD}, headers=HEAD).status_code == 409
    assert admin_client.post('/kernel/api/admin/accounts', json={'username': 'bad name', 'password': PASSWORD}, headers=HEAD).status_code == 422
    assert admin_client.post('/kernel/api/admin/accounts', json={'username': 'short', 'password': 'tiny'}, headers=HEAD).status_code == 422
    assert admin_client.post('/kernel/api/admin/accounts', json={'username': 'odd', 'password': PASSWORD, 'role': 'custom', 'permissions': ['nope.read']}, headers=HEAD).status_code == 422
    assert admin_client.post('/kernel/api/admin/accounts', json={'username': 'odd', 'password': PASSWORD, 'role': 'member', 'permissions': ['*']}, headers=HEAD).status_code == 422
    patched = admin_client.patch('/kernel/api/admin/accounts/ana', json={'role': 'guest'}, headers=HEAD).json()
    assert patched['role'] == 'guest' and patched['permissions'] == ['data.read', 'projects.read']
    custom = admin_client.patch('/kernel/api/admin/accounts/ana', json={'role': 'custom', 'permissions': ['data.write']}, headers=HEAD).json()
    assert custom['permissions'] == ['data.write']
    assert [a['username'] for a in admin_client.get('/kernel/api/admin/accounts').json()] == ['ana', 'root']
    assert admin_client.patch('/kernel/api/admin/accounts/ghost', json={'active': False}, headers=HEAD).status_code == 404
    assert admin_client.delete('/kernel/api/admin/accounts/ana', headers=HEAD).json() == {'ok': True}
    assert admin_client.delete('/kernel/api/admin/accounts/ana', headers=HEAD).status_code == 404


def test_last_administrator_and_self_protection(admin_client):
    assert admin_client.delete('/kernel/api/admin/accounts/root', headers=HEAD).status_code == 409
    assert admin_client.patch('/kernel/api/admin/accounts/root', json={'active': False}, headers=HEAD).status_code == 409
    assert admin_client.patch('/kernel/api/admin/accounts/root', json={'role': 'member'}, headers=HEAD).status_code == 409
    admin_client.post('/kernel/api/admin/accounts', json={'username': 'second', 'password': PASSWORD, 'role': 'admin'}, headers=HEAD)
    assert admin_client.patch('/kernel/api/admin/accounts/root', json={'role': 'member'}, headers=HEAD).status_code == 200


def test_deactivation_and_password_reset_revoke_sessions(tmp_path):
    app = make_app(tmp_path)
    add_user(app, 'root', ['*'], 'admin')
    add_user(app, 'ana', ['data.read'], 'custom')
    with TestClient(app) as admin, TestClient(app) as ana:
        sign_in(admin, 'root')
        sign_in(ana, 'ana')
        assert ana.get('/api/data/rows').status_code == 200
        admin.patch('/kernel/api/admin/accounts/ana', json={'password': 'a-brand-new-password'}, headers=HEAD)
        assert ana.get('/api/data/rows').status_code == 401
        assert ana.post('/kernel/api/login', json={'username': 'ana', 'password': PASSWORD}, headers=HEAD).status_code == 401
        assert ana.post('/kernel/api/login', json={'username': 'ana', 'password': 'a-brand-new-password'}, headers=HEAD).status_code == 200
        admin.patch('/kernel/api/admin/accounts/ana', json={'active': False}, headers=HEAD)
        assert ana.get('/api/data/rows').status_code == 401
        assert ana.post('/kernel/api/login', json={'username': 'ana', 'password': 'a-brand-new-password'}, headers=HEAD).status_code == 401


def test_first_run_setup_is_local_and_one_shot(tmp_path):
    app = make_app(tmp_path)
    body = {'username': 'owner', 'password': PASSWORD}
    with TestClient(app) as remote:
        assert remote.get('/kernel/api/session').json()['needs_setup'] is True
        assert remote.post('/kernel/api/setup', json=body, headers=HEAD).status_code == 403
    with TestClient(app, client=LOCAL) as local:
        assert local.post('/kernel/api/setup', json={'username': 'owner', 'password': 'short'}, headers=HEAD).status_code == 422
        assert local.post('/kernel/api/setup', json=body, headers=HEAD).status_code == 200
        session = local.get('/kernel/api/session').json()
        assert session['needs_setup'] is False and session['user']['permissions'] == ['*'] and session['user']['role'] == 'admin'
        assert local.post('/kernel/api/setup', json={'username': 'thief', 'password': PASSWORD}, headers=HEAD).status_code in (403, 409)
    assert list(app.state.store.scope('_users').items()) == ['owner']


def test_setup_can_be_disabled(tmp_path):
    app = make_app(tmp_path, 'enabled = true\nallow_setup = false')
    with TestClient(app, client=LOCAL) as client:
        assert client.get('/kernel/api/session').json()['needs_setup'] is False
        assert client.post('/kernel/api/setup', json={'username': 'owner', 'password': PASSWORD}, headers=HEAD).status_code == 403


def test_guest_access_is_read_only_by_default(tmp_path):
    app = make_app(tmp_path, 'enabled = true\nguest = true')
    add_user(app, 'root', ['*'], 'admin')
    with TestClient(app) as client:
        assert client.get('/kernel/api/session').json()['guest_enabled'] is True
        assert client.post('/kernel/api/guest', headers=HEAD).status_code == 200
        me = client.get('/kernel/api/session').json()['user']
        assert me['guest'] is True and me['role'] == 'guest' and me['permissions'] == ['data.read', 'projects.read']
        assert client.get('/api/data/rows').status_code == 200
        assert client.put('/api/data/rows', json=[], headers=HEAD).status_code == 403
        assert client.get('/kernel/api/admin/accounts').status_code == 403
        assert client.post('/kernel/api/account/password', json={'current': 'x', 'new': PASSWORD}, headers=HEAD).status_code == 403
        assert client.post('/kernel/api/logout', headers=HEAD).status_code == 200
        assert client.get('/api/data/rows').status_code == 401


def test_guest_disabled_and_validated(tmp_path):
    with TestClient(make_app(tmp_path)) as client:
        assert client.post('/kernel/api/guest', headers=HEAD).status_code == 403
    with pytest.raises(ValueError, match='guest_permissions'):
        make_app(tmp_path, 'enabled = true\nguest = true\nguest_permissions = ["*"]')
    with pytest.raises(ValueError, match='guest_permissions'):
        make_app(tmp_path, 'enabled = true\nguest = true\nguest_permissions = ["nope.read"]')
    (tmp_path / 'custom').mkdir()
    app = make_app(tmp_path / 'custom', 'enabled = true\nguest = true\nguest_permissions = ["projects.read"]')
    with TestClient(app) as client:
        client.post('/kernel/api/guest', headers=HEAD)
        assert client.get('/api/data/rows').status_code == 403 and client.get('/api/projects/tasks').status_code == 200


def test_login_throttle_and_audit_trail(admin_client, tmp_path):
    (tmp_path / 'throttle').mkdir()
    app = make_app(tmp_path / 'throttle', 'enabled = true\nlogin_attempts = 3')
    add_user(app, 'root', ['*'], 'admin')
    with TestClient(app) as client:
        for _ in range(3):
            assert client.post('/kernel/api/login', json={'username': 'root', 'password': 'wrong-password'}, headers=HEAD).status_code == 401
        blocked = client.post('/kernel/api/login', json={'username': 'root', 'password': PASSWORD}, headers=HEAD)
        assert blocked.status_code == 429 and int(blocked.headers['Retry-After']) > 0
    events = admin_client.get('/kernel/api/admin/events').json()
    assert events[0]['action'] == 'login' and events[0]['actor'] == 'root'
    admin_client.post('/kernel/api/admin/accounts', json={'username': 'ana', 'password': PASSWORD}, headers=HEAD)
    assert [e['action'] for e in admin_client.get('/kernel/api/admin/events?limit=1').json()] == ['account.create']
    overview = admin_client.get('/kernel/api/admin/overview').json()
    assert overview['accounts'] == {'total': 2, 'active': 2, 'admins': 1} and overview['last_24h']['logins'] == 1
    assert overview['sessions'] == 1 and overview['auth'] == {'enabled': True, 'guest': False, 'setup_open': False}


def test_throttle_unit():
    throttle = Throttle(limit=2, window=60)
    assert throttle.retry_after('k') == 0
    throttle.fail('k')
    throttle.fail('k')
    assert 0 < throttle.retry_after('k') <= 60
    throttle.clear('k')
    assert throttle.retry_after('k') == 0


def test_change_own_password(tmp_path):
    app = make_app(tmp_path)
    add_user(app, 'ana', ['data.read'], 'custom')
    with TestClient(app) as one, TestClient(app) as other:
        sign_in(one, 'ana')
        sign_in(other, 'ana')
        assert one.post('/kernel/api/account/password', json={'current': 'wrong-password', 'new': 'another-long-password'}, headers=HEAD).status_code == 403
        assert one.post('/kernel/api/account/password', json={'current': PASSWORD, 'new': 'another-long-password'}, headers=HEAD).status_code == 200
        assert one.get('/api/data/rows').status_code == 200 and other.get('/api/data/rows').status_code == 401


def test_modules_inventory_and_authentication_off(tmp_path):
    with TestClient(make_app(tmp_path, 'enabled = false')) as client:
        inventory = {m['id']: m for m in client.get('/kernel/api/admin/modules').json()}
        assert inventory['data']['provides'] == ['data.query'] and inventory['data']['permissions'] == ['data.read', 'data.write']
        assert client.get('/kernel/api/session').json()['user']['role'] == 'admin'
        assert client.post('/kernel/api/admin/accounts', json={'username': 'prep', 'password': PASSWORD, 'role': 'guest'}, headers=HEAD).status_code == 201


def test_shell_option_is_validated(tmp_path):
    config = tmp_path / 'soft.toml'
    config.write_text('[shell]\nnavigation = "header"\n[auth]\nenabled = false\n')
    with TestClient(create_app(config, modules=[])) as client:
        assert client.get('/kernel/api/config').json()['shell'] == {'navigation': 'header'}
    config.write_text('[shell]\nnavigation = "floating"\n')
    with pytest.raises(ValueError, match='navigation'):
        create_app(config, modules=[])


def test_undeclared_permission_is_reported(tmp_path, caplog):
    def setup(ctx):
        ctx.permission('rogue.write')

    with caplog.at_level(logging.WARNING):
        create_app(_config(tmp_path), modules=[Module('rogue', 'Rogue', setup=setup)])
    assert 'rogue.write' in caplog.text


def _config(tmp_path):
    config = tmp_path / 'soft.toml'
    config.write_text('[auth]\nenabled = false\n')
    return config


def test_public_view_is_available_before_sign_in(tmp_path):
    config = tmp_path / 'soft.toml'
    config.write_text('[soft]\nname = "Lab"\n[theme]\nbrand = "#1D4ED8"\n[auth]\nenabled = true\n')
    with TestClient(create_app(config, modules=[])) as client:
        assert client.get('/kernel/api/config').status_code == 401
        public = client.get('/kernel/api/public').json()
        assert public['soft'] == {'name': 'Lab'} and public['theme'] == {'brand': '#1D4ED8'}
