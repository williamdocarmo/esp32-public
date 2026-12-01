"""Optional Gadget client for the private Hermes Live Voice gateway.

Quick dialogue uses an unbound realtime session; memory/tools remain Hermes tasks.
Protocol v5 deliberately omits voice-requested microphone pause: the hardware's
visible mute button controls capture. No remote wake, call start, or task stop.
"""
from __future__ import annotations

import asyncio
import base64
import io
import json
import logging
from pathlib import Path
import re
import stat
import subprocess
import time
from urllib.parse import urlsplit
import uuid
import wave

log = logging.getLogger(__name__)
OUTPUT_STALL_S = 15


def pcm_rate(mime):
    found = re.fullmatch(r'audio/pcm;rate=(16000|24000|48000)', mime or '')
    if not found:
        raise ValueError('Unsupported realtime PCM format')
    return int(found.group(1))


def wav_pcm(data, rate):
    if len(data) > 4000000:
        raise ValueError('Realtime recording exceeds limit')
    with wave.open(io.BytesIO(data)) as audio:
        if audio.getnchannels() == 1 and audio.getsampwidth() == 2 and audio.getframerate() == rate:
            return audio.readframes(rate * 60)
    return subprocess.run([
        'ffmpeg', '-v', 'error', '-nostdin', '-i', 'pipe:0', '-t', '60', '-ac', '1',
        '-ar', str(rate), '-acodec', 'pcm_s16le', '-f', 's16le', 'pipe:1',
    ], input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10, check=True).stdout


class LiveVoiceBridge:
    def __init__(self, config):
        self.url = str(config['url'])
        parsed = urlsplit(self.url)
        if (parsed.scheme != 'ws' or parsed.hostname not in ('127.0.0.1', 'localhost', '::1')
                or parsed.username or parsed.password or parsed.query or parsed.fragment
                or parsed.path != '/v1/live'):
            raise ValueError('Live Voice gateway must be an authenticated loopback endpoint')
        self.token_file = Path(config['token_file'])
        self.devices = set(config.get('devices') or [])
        if not self.devices:
            raise ValueError('Live Voice requires an explicit device allowlist')
        self.clients = {}

    def handles(self, device):
        return bool(device.paired and device.device_id in self.devices)

    async def respond(self, device, *, wav=None, text=None):
        if not self.handles(device):
            return False
        client = self.clients.get(device.device_id)
        if client is None or client.device is not device:
            if client:
                await client.close()
            client = _Client(self, device)
            self.clients[device.device_id] = client
        await client.respond(wav=wav, text=text)
        return True

    async def begin(self, device, rate):
        if not self.handles(device):
            return
        client = self.clients.get(device.device_id)
        if (client is None or client.device is not device
                or client.capture_task is not None or client.finish_task is not None
                or (client.reader is not None and client.reader.done())):
            if client:
                # Finish cancellation before accepting another recording. Otherwise
                # cleanup from the old turn can clear or close the new capture.
                await client.close()
            client = _Client(self, device)
            self.clients[device.device_id] = client
        client.begin_capture(rate)

    def feed(self, device, pcm):
        client = self.clients.get(device.device_id)
        if client and client.device is device and client.capture_queue is not None:
            try:
                client.capture_queue.put_nowait(pcm)
            except asyncio.QueueFull:
                asyncio.create_task(client.close())

    def capturing(self, device):
        client = self.clients.get(device.device_id)
        return bool(client and client.device is device and client.capture_task is not None)

    async def end(self, device):
        client = self.clients.get(device.device_id)
        if client and client.device is device:
            client.finish_task = asyncio.current_task()
            try:
                await client.finish_capture()
            finally:
                client.finish_task = None

    async def close_device(self, device):
        client = self.clients.get(device.device_id)
        if client and client.device is device:
            self.clients.pop(device.device_id, None)
            await client.close()

    async def close(self):
        clients = list(self.clients.values())
        self.clients.clear()
        await asyncio.gather(*(c.close() for c in clients), return_exceptions=True)


class _Client:
    def __init__(self, bridge, device):
        self.bridge, self.device = bridge, device
        self.ws = self.reader = self.idle = self.out = self.future = None
        self.turn = None
        self.text = {'user': '', 'assistant': ''}
        self.started = 0
        self.audio_bytes = 0
        self.input_mime = None
        self.capture_queue = self.capture_task = None
        self.finish_task = None
        self.capture_open = False
        self.deferred = []
        self.output_watch = None
        self.last_output = 0
        self.closing = False

    def begin_capture(self, rate):
        if self.capture_task and not self.capture_task.done():
            raise RuntimeError('Realtime capture already active')
        if self.idle:
            self.idle.cancel()
            self.idle = None
        self.capture_queue = asyncio.Queue(maxsize=256)
        self.capture_open = True
        self.deferred = []
        self.turn = 'live-' + uuid.uuid4().hex[:12]
        self.text = {'user': '', 'assistant': ''}
        self.audio_bytes = 0
        self.future = asyncio.get_running_loop().create_future()
        self.capture_task = asyncio.create_task(self._capture(rate, self.capture_queue))

    async def _capture(self, rate, queue):
        from .audio import Resampler
        try:
            await self._connect()
            converter = Resampler(rate, pcm_rate(self.input_mime))
            while True:
                chunk = await queue.get()
                if chunk is None:
                    break
                pcm = converter.process(chunk)
                if pcm:
                    await self.ws.send(json.dumps({'type': 'audio.input', 'mimeType': self.input_mime,
                                                   'data': base64.b64encode(pcm).decode()}))
            await self.ws.send(json.dumps({'type': 'audio.end', 'id': self.turn}))
        except asyncio.CancelledError:
            raise
        except Exception:
            if self.future and not self.future.done():
                self.future.set_exception(RuntimeError('Live Voice capture failed'))

    async def finish_capture(self):
        try:
            if self.capture_queue is None:
                raise RuntimeError('No realtime capture')
            await asyncio.wait_for(self.capture_queue.put(None), timeout=5)
            await asyncio.wait_for(self.capture_task, timeout=30)
            self.started = time.monotonic()
            self.capture_open = False
            await self.device.turn_start(self.turn)
            await self.device.send_status('Conversa ao vivo')
            queued, self.deferred = self.deferred, []
            for message in queued:
                await self._dispatch(message)
            await asyncio.wait_for(asyncio.shield(self.future), timeout=60)
        except asyncio.CancelledError:
            await self.close()
            raise
        except Exception as exc:
            log.warning('Live Voice capture turn failed (%s)', type(exc).__name__)
            await self.close()
            await self.device.send_notice('Voz ao vivo indisponível. Tente novamente.')
        finally:
            self.capture_task = self.capture_queue = None
            self.capture_open = False
            if self.ws is not None:
                self.idle = asyncio.create_task(self._expire())

    async def _connect(self):
        if self.ws is not None and self.reader is not None and self.reader.done():
            await self.close()
        if self.ws is not None:
            return
        from websockets.asyncio.client import connect
        info = self.bridge.token_file.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError('Live Voice token must be a private regular file')
        token = self.bridge.token_file.read_text().strip()
        if len(token) < 16:
            raise ValueError('Live Voice token is missing')
        self.ws = await connect(self.bridge.url, additional_headers={'Authorization': 'Bearer ' + token},
                                open_timeout=10, close_timeout=3, max_size=2000000)
        await self.ws.send(json.dumps({'type': 'session.start', 'protocolVersion': 5,
                                       'conversation': {'mode': 'unbound'}}))
        async with asyncio.timeout(20):
            while True:
                message = json.loads(await self.ws.recv())
                if message.get('type') == 'session.error':
                    raise RuntimeError('Live Voice session refused')
                if message.get('type') == 'session.ready':
                    audio = message['realtime']['audio']
                    if not audio['input']['enabled'] or not audio['output']['enabled']:
                        raise RuntimeError('Live Voice audio unavailable')
                    self.input_mime = audio['input']['mimeType']
                    pcm_rate(self.input_mime)
                    pcm_rate(audio['output']['mimeType'])
                    break
        self.reader = asyncio.create_task(self._read())

    async def respond(self, *, wav=None, text=None):
        if self.idle:
            self.idle.cancel()
            self.idle = None
        if self.future and not self.future.done():
            await self.close()
        if self.ws is not None and self.reader is not None and self.reader.done():
            await self.close()
        self.started = time.monotonic()
        self.turn = 'live-' + uuid.uuid4().hex[:12]
        self.text = {'user': '', 'assistant': ''}
        self.audio_bytes = 0
        self.future = asyncio.get_running_loop().create_future()
        try:
            await self.device.turn_start(self.turn)
            await self.device.send_status('Conversa ao vivo')
            await self._connect()
            if wav is not None:
                rate = pcm_rate(self.input_mime)
                pcm = await asyncio.to_thread(wav_pcm, wav, rate)
                if not pcm:
                    raise ValueError('Empty realtime recording')
                for offset in range(0, len(pcm), rate // 10):  # 50 ms PCM frames
                    await self.ws.send(json.dumps({'type': 'audio.input', 'mimeType': self.input_mime,
                                                   'data': base64.b64encode(pcm[offset:offset+rate//10]).decode()}))
                await self.ws.send(json.dumps({'type': 'audio.end', 'id': self.turn}))
            else:
                await self.ws.send(json.dumps({'type': 'text.input', 'id': self.turn, 'text': text}))
            await asyncio.wait_for(asyncio.shield(self.future), timeout=90)
        except asyncio.CancelledError:
            await self.close()
            raise
        except Exception as exc:
            log.warning('Live Voice turn failed (%s)', type(exc).__name__)
            await self.close()
            await self.device.send_notice('Voz ao vivo indisponível. Tente novamente.')
        finally:
            if self.ws is not None:
                self.idle = asyncio.create_task(self._expire())

    async def _expire(self):
        try:
            await asyncio.sleep(90)
            await self.close()
        except asyncio.CancelledError:
            pass

    async def _read(self):
        try:
            async for payload in self.ws:
                await self._dispatch(json.loads(payload))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning('Live Voice connection ended (%s)', type(exc).__name__)
        finally:
            if not asyncio.current_task().cancelling():
                # A provider can disconnect after the submitted turn has completed,
                # while a subsequent unsolicited response is still playing.
                if self.future and not self.future.done():
                    self.future.set_exception(RuntimeError('Live Voice disconnected'))
                await self.close()

    async def _watch_output(self):
        while self.out is not None and not self.out.closed:
            await asyncio.sleep(OUTPUT_STALL_S)
            if self.out is not None and not self.out.closed and time.monotonic() - self.last_output >= OUTPUT_STALL_S:
                log.warning('Live Voice output stalled; releasing playback')
                await self.close()
                await self.device.send_notice('Voice interrupted. Please try again.')
                return

    async def _dispatch(self, message):
        kind = message.get('type')
        if kind in ('session.error', 'response.failed'):
            raise RuntimeError('Live Voice provider failed')
        if self.capture_open and kind in ('response.started', 'audio.output', 'response.completed',
                                         'response.cancelled', 'transcript.delta'):
            # The model may answer during the firmware's final silence window.
            # Hold output until audio.end so playback cannot cut the user's recording.
            if kind != 'transcript.delta' or message.get('speaker') != 'user':
                if len(self.deferred) >= 512 or sum(len(m.get('data', '')) for m in self.deferred) > 2000000:
                    raise ValueError('Realtime deferred audio exceeds limit')
                self.deferred.append(message)
                return
        if kind == 'response.started' and self.turn is None:
            self.turn = 'live-' + uuid.uuid4().hex[:12]
            self.text['assistant'] = ''
            self.audio_bytes = 0
            self.started = time.monotonic()
            await self.device.turn_start(self.turn)
        if kind == 'transcript.delta':
            speaker = message.get('speaker')
            if speaker not in self.text:
                return
            text = str(message.get('text', ''))
            self.text[speaker] = (text if message.get('final') else self.text[speaker] + text)[-6000:]
            if speaker == 'user':
                await self.device.send_transcript(self.text[speaker])
            else:
                await self.device.send_reply(self.text[speaker], turn=self.turn, interim=not message.get('final'))
        elif kind == 'audio.output':
            data = base64.b64decode(message['data'], validate=True)
            rate = pcm_rate(message['mimeType'])
            self.audio_bytes += len(data)
            if len(data) % 2 or self.audio_bytes > 8000000:
                raise ValueError('Invalid realtime PCM output')
            if self.out is None or self.out.closed:
                self.out = await self.device.open_audio(rate, turn=self.turn)
                if self.output_watch:
                    self.output_watch.cancel()
                self.output_watch = asyncio.create_task(self._watch_output())
                log.info('Live Voice first PCM after %d ms', round((time.monotonic()-self.started)*1000))
            self.last_output = time.monotonic()
            self.out.write(data)
        elif kind in ('response.completed', 'response.cancelled'):
            if self.out and not self.out.closed:
                if kind == 'response.cancelled':
                    await self.out.abort()
                else:
                    self.out.finish()
            if self.turn:
                await self.device.turn_end(self.turn, 'cancelled' if kind == 'response.cancelled' else 'success')
            self.turn = None
            if self.future and not self.future.done():
                self.future.set_result(True)
        elif kind in ('task.accepted', 'task.progress'):
            await self.device.send_status('Hermes a trabalhar...')
        elif kind == 'task.notification':
            notice = message.get('notification', {})
            if not notice.get('acknowledged') and self.ws is not None:
                labels = {'completed': 'concluída', 'failed': 'falhou', 'cancelled': 'cancelada',
                          'unknown': 'com resultado por confirmar'}
                await self.device.send_notice('Hermes: tarefa ' + labels.get(notice.get('kind'), 'atualizada'))
                await self.ws.send(json.dumps({'type': 'task.notification.ack',
                                               'id': 'ack-' + uuid.uuid4().hex[:12],
                                               'taskId': message['taskId'],
                                               'notificationId': notice['notificationId']}))

    async def close(self):
        if self.closing:
            return
        self.closing = True
        try:
            current = asyncio.current_task()
            pending = []
            for task in (self.idle, self.reader, self.capture_task, self.finish_task, self.output_watch):
                if task is not None and task is not current:
                    task.cancel()
                    pending.append(task)
            self.idle = self.reader = None
            self.output_watch = None
            self.capture_task = self.capture_queue = None
            self.capture_open = False
            self.deferred = []
            # Stop playback before closing the network; never send task.stop.
            if self.out:
                await self.out.abort()
            self.out = None
            if self.turn:
                await self.device.turn_end(self.turn, 'cancelled')
            self.turn = None
            if self.future and not self.future.done():
                self.future.set_result(False)
            elif self.future and not self.future.cancelled():
                self.future.exception()  # collect a failed capture even when the user cancels it
            ws, self.ws = self.ws, None
            if ws is not None:
                await ws.close()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
        finally:
            self.closing = False
