"""Read-only Home Assistant tools; credentials stay on the Hermes server."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit

CREDENTIALS = Path('/root/.hermes/profiles/agent/secrets/homeassistant.json')
MAX_RESPONSE = 4 * 1024 * 1024
ENTITY = re.compile(r'[a-z0-9_]+\.[a-z0-9_]+\Z')
DOMAIN = re.compile(r'[a-z0-9_]+\Z')
JWT = re.compile(r'[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\Z')
ATTRIBUTES = frozenset({
    'friendly_name', 'unit_of_measurement', 'device_class', 'state_class',
    'brightness', 'color_temp_kelvin', 'temperature', 'current_temperature',
    'target_temp_high', 'target_temp_low', 'current_humidity', 'humidity',
    'hvac_action', 'hvac_mode', 'fan_mode', 'preset_mode', 'percentage',
    'current_position', 'battery_level', 'volume_level', 'is_volume_muted',
})


class HouseError(RuntimeError):
    """Credential-free public errors only."""


def _settings():
    info = CREDENTIALS.lstat()
    if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_uid != os.geteuid() or info.st_size > 16384):
        raise HouseError('Home Assistant credentials require an owner-only regular file (0600).')
    data = json.loads(CREDENTIALS.read_text())
    url, token = data.get('url'), data.get('token')
    if not isinstance(url, str) or not isinstance(token, str) or not JWT.fullmatch(token):
        raise HouseError('Home Assistant credentials are invalid.')
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
        raise HouseError('Home Assistant URL must be an HTTPS origin without credentials or a path.')
    try:
        parsed.port
    except ValueError:
        raise HouseError('Home Assistant URL port is invalid.') from None
    return url.rstrip('/'), token


async def _fetch(url, token, path):
    import aiohttp
    timeout = aiohttp.ClientTimeout(total=10, connect=5)
    async with aiohttp.ClientSession(timeout=timeout, headers={
            'Authorization': 'Bearer ' + token,
            'User-Agent': 'Hermes-HomeAssistant/1.0', 'Accept': 'application/json'}) as session:
        # These tools have no POST path and never follow a redirect with the token.
        async with session.get(url + path, allow_redirects=False) as response:
            if response.status != 200:
                raise HouseError('Home Assistant returned HTTP ' + str(response.status) + '.')
            chunks = bytearray()
            async for block in response.content.iter_chunked(16384):
                chunks.extend(block)
                if len(chunks) > MAX_RESPONSE:
                    raise HouseError('Home Assistant response exceeded the size limit.')
            return json.loads(chunks)


def _read(path):
    url, token = _settings()
    try:
        return asyncio.run(_fetch(url, token, path)), token
    except HouseError:
        raise
    except Exception:
        # HTTP exception strings may contain a URL or credentials.
        raise HouseError('Home Assistant request failed or timed out.') from None


def _safe(value, token, limit=200):
    if isinstance(value, str):
        value = value.replace(token, '[REDACTED]')
        value = re.sub(r'eyJ[A-Za-z0-9_-]*\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+', '[REDACTED]', value)
        return ''.join(c for c in value if c >= ' ' and c != '\x7f')[:limit]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return None


def _state(raw, token, include_attributes):
    entity = raw.get('entity_id')
    if not isinstance(entity, str) or not ENTITY.fullmatch(entity):
        raise HouseError('Home Assistant returned an invalid entity.')
    attrs = raw.get('attributes')
    attrs = attrs if isinstance(attrs, dict) else {}
    # Text helpers can intentionally contain passwords or API keys. Omit their
    # values rather than assuming an arbitrary string is safe home telemetry.
    sensitive = entity.split('.', 1)[0] in ('input_text', 'text')
    result = {'entity_id': entity, 'name': _safe(attrs.get('friendly_name', entity), token, 100),
              'state': '[HIDDEN: text helper]' if sensitive else _safe(raw.get('state'), token),
              'available': raw.get('state') not in ('unavailable', 'unknown', None)}
    if include_attributes:
        result['attributes'] = {k: _safe(v, token) for k, v in attrs.items()
                                if k in ATTRIBUTES and (v is None or isinstance(v, (str, bool, int, float)))}
        for key in ('last_changed', 'last_updated'):
            if isinstance(raw.get(key), str):
                result[key] = _safe(raw[key], token, 50)
    return result


def _result(handler, args):
    try:
        value = handler(args)
        return json.dumps({'success': True, **value}, ensure_ascii=False, allow_nan=False)
    except HouseError as exc:
        return json.dumps({'success': False, 'error': str(exc)})
    except Exception:
        return json.dumps({'success': False, 'error': 'Home Assistant data or configuration is invalid.'})


def _list(args):
    if not isinstance(args, dict) or set(args) - {'domain', 'limit', 'offset'}:
        raise HouseError('Expected only domain, limit and offset.')
    domain, limit, offset = args.get('domain'), args.get('limit', 40), args.get('offset', 0)
    if domain is not None and (not isinstance(domain, str) or not DOMAIN.fullmatch(domain)):
        raise HouseError('Invalid entity domain.')
    if type(limit) is not int or not 1 <= limit <= 100 or type(offset) is not int or not 0 <= offset <= 100000:
        raise HouseError('Limit must be 1..100 and offset 0..100000.')
    raw, token = _read('/api/states')
    if not isinstance(raw, list) or any(not isinstance(x, dict) for x in raw):
        raise HouseError('Home Assistant returned an invalid entity list.')
    states = [_state(x, token, False) for x in raw]
    if domain is not None:
        states = [x for x in states if x['entity_id'].split('.', 1)[0] == domain]
    states.sort(key=lambda x: x['entity_id'])
    return {'entities': states[offset:offset + limit], 'total': len(states),
            'next_offset': offset + limit if offset + limit < len(states) else None}


def _get(args):
    if not isinstance(args, dict) or set(args) != {'entity_id'}:
        raise HouseError('Expected only entity_id.')
    entity = args['entity_id']
    if not isinstance(entity, str) or not ENTITY.fullmatch(entity):
        raise HouseError('Invalid entity_id.')
    raw, token = _read('/api/states/' + entity)
    if not isinstance(raw, dict) or raw.get('entity_id') != entity:
        raise HouseError('Home Assistant returned an unexpected entity.')
    return {'entity': _state(raw, token, True)}


def house_list_entities(args, **_kwargs):
    return _result(_list, args)


def house_get_state(args, **_kwargs):
    return _result(_get, args)


def available():
    try:
        _settings()
        import aiohttp  # noqa: F401
        return True
    except Exception:
        return False


LIST_SCHEMA = {
    'name': 'house_list_entities',
    'description': 'Read Home Assistant entity names and current states. Supports domain filtering and pagination. No device controls.',
    'parameters': {'type': 'object', 'properties': {
        'domain': {'type': 'string', 'description': 'Optional entity domain, such as light or sensor.'},
        'limit': {'type': 'integer', 'minimum': 1, 'maximum': 100, 'default': 40},
        'offset': {'type': 'integer', 'minimum': 0, 'default': 0}}, 'additionalProperties': False},
}
GET_SCHEMA = {
    'name': 'house_get_state',
    'description': 'Read one Home Assistant entity state and selected telemetry attributes. Does not change any state or device.',
    'parameters': {'type': 'object', 'properties': {
        'entity_id': {'type': 'string', 'description': 'Exact entity ID obtained from house_list_entities.'}},
        'required': ['entity_id'], 'additionalProperties': False},
}


def register(ctx):
    for schema, handler in ((LIST_SCHEMA, house_list_entities), (GET_SCHEMA, house_get_state)):
        ctx.register_tool(name=schema['name'], toolset='house_readonly', schema=schema,
                          handler=handler, check_fn=available,
                          description=schema['description'], emoji='🏠')
