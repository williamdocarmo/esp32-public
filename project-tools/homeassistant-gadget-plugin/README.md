# Home Assistant read-only tools

Install this plugin only into the intended Hermes profile. It registers
`house_list_entities` (domain filter, pagination) and `house_get_state`.
There are no service calls, POST requests, device controls or configuration writes.

Credentials are read on demand from
`/root/.hermes/profiles/agent/secrets/homeassistant.json`, owned by the service
user and mode **0600**. Its JSON has `url` (HTTPS origin only) and `token`
(Home Assistant long-lived token). Never put this file in firmware, source,
`.env`, tool arguments or prompts. This plugin needs the host's `aiohttp` package.
The availability check validates the private file without making a network request.

Requests verify TLS, reject redirects, use a bounded timeout and response size,
and supply `User-Agent: Hermes-HomeAssistant/1.0`. Authentication errors are
reported by status only. Network exception bodies/URLs are never returned.

Only selected telemetry attributes are returned. Entity picture URLs, arbitrary
attributes, access tokens and values of text helpers are excluded; a known token
and JWT-shaped values are redacted. The token's Home Assistant account permissions
still determine which entities it can read. This plugin does not narrow permissions
of a separate Home Assistant plugin or the account itself: leave broad control
plugins disabled if the desired scope is read-only.

A successful state read is not proof of a device's physical output. The two tools
are available to sessions in the profile where this plugin is enabled; use the
profile/device admission policy to limit who reaches that profile.

Run `python -m pytest project-tools/homeassistant-gadget-plugin/test_plugin.py`.
Tests use fake HTTP and synthetic credentials, never the user's Home Assistant.
