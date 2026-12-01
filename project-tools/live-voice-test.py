#!/usr/bin/env python3
"""Operate the isolated Live Voice trial on the Hermes server, without printing keys."""
import argparse
import getpass
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

RUNTIME = Path('/root/.hermes/profiles/agent/tools/live-voice-test-20261107')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['configurar', 'check', 'voz', 'iniciar'])
    parser.add_argument('provider', nargs='?', choices=['gemini', 'openai'])
    args = parser.parse_args()
    config = RUNTIME / 'config.env'
    info = config.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        parser.error('A configuração deve ser um ficheiro privado pertencente ao utilizador atual.')
    if args.action == 'configurar':
        if not args.provider or not sys.stdin.isatty():
            parser.error('Usa configurar gemini|openai num terminal interativo.')
        key = getpass.getpass('Chave de voz (oculta; nunca é mostrada): ').strip()
        if not key or any(ord(c) < 33 or ord(c) > 126 for c in key):
            parser.error('Chave vazia ou com caracteres inválidos.')
        values = {}
        for line in config.read_text().splitlines():
            if line.strip():
                name, value = line.split('=', 1)
                values[name] = json.loads(value)
        values.pop('OPENAI_API_KEY', None)
        values.pop('GEMINI_API_KEY', None)
        values['HERMES_LIVE_PROVIDER'] = args.provider
        values['OPENAI_API_KEY' if args.provider == 'openai' else 'GEMINI_API_KEY'] = key
        fd, temporary = tempfile.mkstemp(prefix='.config-', dir=RUNTIME)
        try:
            with os.fdopen(fd, 'w') as out:
                for name, value in values.items():
                    out.write(name + '=' + json.dumps(value) + '\n')
                out.flush()
                os.fsync(out.fileno())
            os.replace(temporary, config)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        print('Chave guardada com permissões 600. Nenhuma chamada foi iniciada.')
        return
    if args.provider:
        parser.error('O fornecedor só é usado com configurar.')
    os.environ['HERMES_HOME'] = '/root/.hermes/profiles/agent'
    os.environ['HERMES_LIVE_CONFIG_FILE'] = str(config)
    command = {'check': 'check', 'voz': 'provider-smoke', 'iniciar': 'serve'}[args.action]
    os.execvp('node', ['node', str(RUNTIME / 'node_modules/hermes-live-voice/dist/cli.js'), command])


if __name__ == '__main__':
    main()
