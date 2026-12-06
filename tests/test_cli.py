"""Command-line interface: scaffolding, checks, account creation and the network-exposure guard."""
import json
import sys

import pytest

from ukernel import cli
from ukernel.storage import Store


def run(monkeypatch, *argv):
    monkeypatch.setattr(sys, 'argv', ['ukernel', *argv])
    cli.main()


def test_init_creates_secure_profile_by_default(tmp_path, monkeypatch, capsys):
    run(monkeypatch, 'init', str(tmp_path / 'app'))
    text = (tmp_path / 'app' / 'soft.toml').read_text()
    assert 'enabled = true' in text and 'first-run' in capsys.readouterr().out


def test_init_dev_profile_disables_authentication(tmp_path, monkeypatch):
    run(monkeypatch, 'init', str(tmp_path / 'app'), '--dev')
    assert 'enabled = false' in (tmp_path / 'app' / 'soft.toml').read_text()


def test_new_plugin_scaffolds_a_package(tmp_path, monkeypatch):
    run(monkeypatch, 'new-plugin', 'hello', '--directory', str(tmp_path))
    assert (tmp_path / 'hello' / 'src' / 'uk_hello' / '__init__.py').exists()
    assert (tmp_path / 'hello' / 'src' / 'uk_hello' / 'static' / 'app.js').exists()
    assert 'ukernel>=' in (tmp_path / 'hello' / 'pyproject.toml').read_text()


@pytest.mark.parametrize('bad', ['Bad Name', '1abc', '../x'])
def test_new_plugin_rejects_unsafe_identifiers(tmp_path, monkeypatch, bad):
    with pytest.raises(SystemExit) as exc:
        run(monkeypatch, 'new-plugin', bad, '--directory', str(tmp_path))
    assert exc.value.code == 2


def test_check_reports_theme_problems(tmp_path, monkeypatch, capsys):
    config = tmp_path / 'soft.toml'
    config.write_text('[plugins]\nenabled = []\n[theme]\nbrand = "#FFEE00"\n[storage]\npath = "s.sqlite3"\n')
    with pytest.raises(SystemExit) as exc:
        run(monkeypatch, 'check', '--config', str(config))
    assert exc.value.code == 1 and 'Theme:' in capsys.readouterr().out


def test_check_accepts_a_valid_composition(tmp_path, monkeypatch, capsys):
    config = tmp_path / 'soft.toml'
    config.write_text('[plugins]\nenabled = []\n[storage]\npath = "s.sqlite3"\n')
    run(monkeypatch, 'check', '--config', str(config))
    assert 'Valid composition' in capsys.readouterr().out


def test_user_add_stores_a_hashed_account(tmp_path, monkeypatch):
    config = tmp_path / 'soft.toml'
    config.write_text('[plugins]\nenabled = []\n[storage]\npath = "s.sqlite3"\n')
    monkeypatch.setattr('getpass.getpass', lambda prompt='': 'a-long-enough-password')
    run(monkeypatch, 'user-add', 'ada', '--permission', '*', '--config', str(config))
    record = Store(tmp_path / 's.sqlite3').scope('_users').get('ada')
    assert record['permissions'] == ['*'] and 'a-long-enough-password' not in json.dumps(record)


def test_user_add_rejects_short_or_mismatched_passwords(tmp_path, monkeypatch):
    config = tmp_path / 'soft.toml'
    config.write_text('[plugins]\nenabled = []\n[storage]\npath = "s.sqlite3"\n')
    monkeypatch.setattr('getpass.getpass', lambda prompt='': 'short')
    with pytest.raises(SystemExit):
        run(monkeypatch, 'user-add', 'ada', '--config', str(config))


@pytest.mark.parametrize(('auth', 'message'), [('enabled = false', 'Authentication required'), ('enabled = true', 'secure_cookie')])
def test_run_refuses_unsafe_network_exposure(tmp_path, monkeypatch, capsys, auth, message):
    config = tmp_path / 'soft.toml'
    config.write_text(f'[plugins]\nenabled = []\n[auth]\n{auth}\n[storage]\npath = "s.sqlite3"\n')
    monkeypatch.setattr(cli.uvicorn, 'run', lambda *a, **k: pytest.fail('server must not start'))
    with pytest.raises(SystemExit):
        run(monkeypatch, 'run', '--config', str(config), '--host', '0.0.0.0')  # noqa: S104 - the point of the test
    assert message in capsys.readouterr().err


def test_run_starts_on_loopback(tmp_path, monkeypatch):
    config = tmp_path / 'soft.toml'
    config.write_text('[plugins]\nenabled = []\n[storage]\npath = "s.sqlite3"\n')
    called = {}
    monkeypatch.setattr(cli.uvicorn, 'run', lambda app, **k: called.update(k))
    run(monkeypatch, 'run', '--config', str(config), '--port', '9999')
    assert called == {'host': '127.0.0.1', 'port': 9999}
