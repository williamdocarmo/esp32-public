"""Read-only boundaries with synthetic credentials and fake HTTP only."""
import asyncio
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location('house_plugin_test', Path(__file__).with_name('__init__.py'))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
TOKEN = 'eyJTEST.eyJTEST.fake_signature'


@pytest.fixture
def credentials(tmp_path, monkeypatch):
    path = tmp_path / 'credentials.json'
    path.write_text(json.dumps({'url': 'https://home.example.test', 'token': TOKEN}))
    path.chmod(0o600)
    monkeypatch.setattr(p, 'CREDENTIALS', path)
    return path


def state(entity='sensor.room'):
    return {'entity_id': entity, 'state': '21.5', 'attributes': {
        'friendly_name': 'Room', 'unit_of_measurement': '°C',
        'access_token': TOKEN, 'entity_picture': 'https://private.example/path?token=secret',
        'custom': {'secret': 'private'}, 'device_class': 'temperature'}}


def test_registers_exactly_two_read_only_tools():
    tools = []
    p.register(SimpleNamespace(register_tool=lambda **kw: tools.append(kw)))
    assert {x['name'] for x in tools} == {'house_list_entities', 'house_get_state'}
    assert all(x['toolset'] == 'house_readonly' and x['check_fn'] is p.available for x in tools)
    assert all(x['schema']['parameters']['additionalProperties'] is False for x in tools)


def test_private_file_and_https_origin_required(credentials):
    assert p._settings() == ('https://home.example.test', TOKEN)
    credentials.chmod(0o644)
    with pytest.raises(p.HouseError):
        p._settings()
    credentials.chmod(0o600)
    credentials.write_text(json.dumps({'url': 'http://home.example.test', 'token': TOKEN}))
    with pytest.raises(p.HouseError):
        p._settings()


@pytest.mark.parametrize('url', ['https://user:pass@home.example.test',
                                'https://home.example.test/profile/security',
                                'https://home.example.test/?token=secret',
                                'https://home.example.test/#fragment'])
def test_url_cannot_carry_credentials_path_or_query(credentials, url):
    credentials.write_text(json.dumps({'url': url, 'token': TOKEN}))
    with pytest.raises(p.HouseError):
        p._settings()


def test_symlink_credentials_rejected(credentials, monkeypatch):
    link = credentials.with_name('link')
    link.symlink_to(credentials)
    monkeypatch.setattr(p, 'CREDENTIALS', link)
    with pytest.raises(p.HouseError):
        p._settings()


def test_list_filters_and_paginates_without_arbitrary_attributes(monkeypatch):
    monkeypatch.setattr(p, '_read', lambda path: ([state('sensor.b'), state('light.a'), state('sensor.a')], TOKEN))
    result = json.loads(p.house_list_entities({'domain': 'sensor', 'limit': 1}))
    assert result['success'] and result['total'] == 2 and result['next_offset'] == 1
    assert result['entities'][0]['entity_id'] == 'sensor.a'
    assert 'attributes' not in result['entities'][0]
    assert TOKEN not in json.dumps(result) and 'private.example' not in json.dumps(result)


def test_get_uses_matching_entity_and_attribute_allowlist(monkeypatch):
    paths = []
    def read(path):
        paths.append(path)
        return state(), TOKEN
    monkeypatch.setattr(p, '_read', read)
    result = json.loads(p.house_get_state({'entity_id': 'sensor.room'}))
    assert result['success'] and paths == ['/api/states/sensor.room']
    assert result['entity']['attributes'] == {'friendly_name': 'Room', 'unit_of_measurement': '°C',
                                              'device_class': 'temperature'}
    assert not json.loads(p.house_get_state({'entity_id': 'light.other'}))['success']


@pytest.mark.parametrize('args', [{'entity_id': '../../config'}, {'entity_id': 'sensor.room?x=1'},
                                  {'entity_id': 'sensor.room', 'service': 'turn_on'}])
def test_get_rejects_path_injection_or_control_arguments(monkeypatch, args):
    monkeypatch.setattr(p, '_read', lambda *_: pytest.fail('Invalid input reached HTTP'))
    assert not json.loads(p.house_get_state(args))['success']


def test_text_helpers_hidden_and_tokens_redacted(monkeypatch):
    s = state('input_text.password')
    s['state'] = 'a plain password'
    s['attributes']['friendly_name'] = TOKEN
    monkeypatch.setattr(p, '_read', lambda *_: (s, TOKEN))
    text = p.house_get_state({'entity_id': 'input_text.password'})
    assert 'a plain password' not in text and TOKEN not in text
    assert '[REDACTED]' in text


class Context:
    def __init__(self, value):
        self.value = value
    async def __aenter__(self):
        return self.value
    async def __aexit__(self, *_):
        pass


def fake_http(monkeypatch, status=200, blocks=None):
    calls = []
    class Body:
        async def iter_chunked(self, size):
            for block in blocks if blocks is not None else [b'{"message":"API running."}']:
                yield block
    response = SimpleNamespace(status=status, content=Body())
    class Session:
        def __init__(self, **kwargs):
            calls.append(('session', kwargs))
        async def __aenter__(self):
            return self
        async def __aexit__(self, *_):
            pass
        def get(self, url, **kwargs):
            calls.append(('GET', url, kwargs))
            return Context(response)
    monkeypatch.setitem(sys.modules, 'aiohttp', SimpleNamespace(
        ClientTimeout=lambda **kw: kw, ClientSession=Session))
    return calls


def test_http_get_only_no_redirects_and_custom_user_agent(credentials, monkeypatch):
    calls = fake_http(monkeypatch)
    result, token = p._read('/api/')
    assert result == {'message': 'API running.'} and token == TOKEN
    assert calls[0][1]['headers']['User-Agent'] == 'Hermes-HomeAssistant/1.0'
    assert calls[0][1]['headers']['Authorization'] == 'Bearer ' + TOKEN
    assert calls[1] == ('GET', 'https://home.example.test/api/', {'allow_redirects': False})
    assert p.available()


@pytest.mark.parametrize('status', [301, 302, 401, 403, 500])
def test_http_errors_do_not_follow_or_return_remote_body(credentials, monkeypatch, status):
    fake_http(monkeypatch, status=status, blocks=[TOKEN.encode()])
    result = json.loads(p.house_get_state({'entity_id': 'sensor.room'}))
    assert not result['success'] and str(status) in result['error']
    assert TOKEN not in result['error']


def test_response_limit_and_network_error_do_not_leak(credentials, monkeypatch):
    monkeypatch.setattr(p, 'MAX_RESPONSE', 2)
    fake_http(monkeypatch, blocks=[b'abc'])
    assert not json.loads(p.house_list_entities({}))['success']
    async def fail(*_):
        raise RuntimeError(TOKEN + ' https://private.example')
    monkeypatch.setattr(p, '_fetch', fail)
    result = p.house_get_state({'entity_id': 'sensor.room'})
    assert TOKEN not in result and 'private.example' not in result
    assert 'timed out' in result
