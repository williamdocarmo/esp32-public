"""Optional realtime bridge: PCM contract, interruption, and trust boundary."""
import asyncio
import base64
import importlib.util
import io
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
import wave

import pytest

spec = importlib.util.spec_from_file_location('gadget_live_voice_test', Path(__file__).parents[1]/'plugin/live_voice.py')
live = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live)


def bridge(tmp_path):
    token = tmp_path/'token'
    token.write_text('private-test-token-not-real')
    token.chmod(0o600)
    return live.LiveVoiceBridge({'url':'ws://127.0.0.1:8792/v1/live', 'token_file':str(token),
                                 'devices':['hg-1234567890123456']})


def device():
    out = SimpleNamespace(closed=False, write=lambda b: out.data.append(b), data=[], abort=AsyncMock())
    def finish():
        out.closed = True
    out.finish = finish
    return SimpleNamespace(device_id='hg-1234567890123456', paired=True,
                           turn_start=AsyncMock(), turn_end=AsyncMock(), send_reply=AsyncMock(),
                           send_transcript=AsyncMock(), send_status=AsyncMock(), send_notice=AsyncMock(),
                           open_audio=AsyncMock(return_value=out)), out


@pytest.mark.parametrize('url',['ws://example.com/v1/live','ws://127.0.0.1/v1/live?token=x',
                               'ws://u:p@127.0.0.1/v1/live','ws://127.0.0.1/other'])
def test_remote_or_credential_urls_are_rejected(tmp_path,url):
    with pytest.raises(ValueError):
        live.LiveVoiceBridge({'url':url,'token_file':str(tmp_path/'x'),'devices':['a']})


def test_allowlist_requires_pairing(tmp_path):
    b = bridge(tmp_path)
    d,_ = device()
    assert b.handles(d)
    d.paired = False
    assert not b.handles(d)
    d.paired = True
    d.device_id = 'hg-0000000000000000'
    assert not b.handles(d)


def test_native_wav_pcm_is_headerless():
    buf = io.BytesIO()
    with wave.open(buf,'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b'\1\0\2\0')
    assert live.wav_pcm(buf.getvalue(),16000) == b'\1\0\2\0'


def test_response_audio_finishes_and_cancel_discards_even_finished_queue(tmp_path):
    async def run():
        d,out = device()
        c = live._Client(bridge(tmp_path),d)
        c.turn = 'live-test'
        c.future = asyncio.get_running_loop().create_future()
        await c._dispatch({'type':'audio.output','data':base64.b64encode(b'abcd').decode(),
                           'mimeType':'audio/pcm;rate=24000'})
        await c._dispatch({'type':'response.completed'})
        assert out.data == [b'abcd'] and out.closed
        assert c.future.result() is True
        d.turn_end.assert_awaited_once_with('live-test','success')
        c.ws = SimpleNamespace(close=AsyncMock(),send=AsyncMock())
        ws = c.ws
        await c.close()
        out.abort.assert_awaited_once()
        ws.close.assert_awaited_once()
        ws.send.assert_not_called()  # speech cancellation never cancels Hermes tasks
    asyncio.run(run())


def test_replaced_device_cannot_close_existing_conversation(tmp_path):
    async def run():
        b = bridge(tmp_path)
        d,_ = device()
        c = live._Client(b,d)
        c.close = AsyncMock()
        b.clients[d.device_id] = c
        other,_ = device()
        await b.close_device(other)
        c.close.assert_not_called()
        await b.close_device(d)
        c.close.assert_awaited_once()
    asyncio.run(run())


def test_bad_audio_cannot_reach_speaker(tmp_path):
    async def run():
        d,_ = device()
        c = live._Client(bridge(tmp_path),d)
        with pytest.raises(ValueError):
            await c._dispatch({'type':'audio.output','data':'YQ==','mimeType':'audio/pcm;rate=24000'})
        d.open_audio.assert_not_called()
    asyncio.run(run())


def test_model_output_waits_until_recording_ends(tmp_path):
    async def run():
        d,out = device()
        c = live._Client(bridge(tmp_path),d)
        c.capture_open = True
        c.turn = 'live-test'
        c.future = asyncio.get_running_loop().create_future()
        await c._dispatch({'type':'audio.output','data':base64.b64encode(b'abcd').decode(),
                           'mimeType':'audio/pcm;rate=24000'})
        await c._dispatch({'type':'response.completed'})
        d.open_audio.assert_not_called()
        assert not c.future.done()
        c.capture_open = False
        messages,c.deferred = c.deferred,[]
        for message in messages:
            await c._dispatch(message)
        assert out.data == [b'abcd'] and c.future.result() is True
    asyncio.run(run())


def test_task_notification_is_acknowledged_after_showing_status(tmp_path):
    import json
    async def run():
        d,_ = device()
        c = live._Client(bridge(tmp_path),d)
        c.ws = SimpleNamespace(send=AsyncMock())
        event = {'type':'task.notification','taskId':'task-test',
                 'notification':{'kind':'completed','acknowledged':False,'notificationId':'notice-test'}}
        await c._dispatch(event)
        d.send_notice.assert_awaited_once_with('Hermes: tarefa concluída')
        sent = json.loads(c.ws.send.await_args.args[0])
        assert sent['type'] == 'task.notification.ack' and sent['taskId'] == 'task-test'
        event['notification']['acknowledged'] = True
        await c._dispatch(event)
        assert c.ws.send.await_count == 1
    asyncio.run(run())


def test_provider_disconnect_releases_unsolicited_playback(tmp_path):
    async def run():
        d,out = device()
        c = live._Client(bridge(tmp_path),d)
        c.future = asyncio.get_running_loop().create_future()
        c.future.set_result(True)  # previous submitted turn already completed
        c.turn = 'unsolicited'
        c.out = out
        class ClosedSocket:
            def __aiter__(self):
                return self
            async def __anext__(self):
                raise StopAsyncIteration
            close = AsyncMock()
        c.ws = ClosedSocket()
        await c._read()
        out.abort.assert_awaited_once()
        d.turn_end.assert_awaited_once_with('unsolicited','cancelled')
        assert c.ws is None
    asyncio.run(run())


def test_missing_response_end_releases_playback(tmp_path,monkeypatch):
    monkeypatch.setattr(live,'OUTPUT_STALL_S',0.01)
    async def run():
        d,out = device()
        c = live._Client(bridge(tmp_path),d)
        c.turn = 'stalled'
        c.ws = SimpleNamespace(close=AsyncMock())
        await c._dispatch({'type':'audio.output','data':'YWJjZA==','mimeType':'audio/pcm;rate=24000'})
        watch = c.output_watch
        await asyncio.wait_for(watch,1)
        out.abort.assert_awaited_once()
        assert c.ws is None
        d.send_notice.assert_awaited_once()
    asyncio.run(run())


def test_overlapping_recording_cleans_old_turn_before_new_capture(tmp_path,monkeypatch):
    async def run():
        b = bridge(tmp_path)
        d,_ = device()
        old = live._Client(b,d)
        b.clients[d.device_id] = old
        old.capture_task = asyncio.create_task(asyncio.sleep(100))
        cleaned = asyncio.Event()
        async def finishing():
            try:
                await asyncio.sleep(100)
            finally:
                await old.close()  # cancellation cleanup may re-enter close
                cleaned.set()
        old.finish_task = asyncio.create_task(finishing())
        await asyncio.sleep(0)
        def start_new(c,rate):
            assert cleaned.is_set()
            assert old.capture_task is None
            c.capture_open = True
        monkeypatch.setattr(live._Client,'begin_capture',start_new)
        await asyncio.wait_for(b.begin(d,24000),1)
        assert b.clients[d.device_id] is not old
        assert b.clients[d.device_id].capture_open
    asyncio.run(run())
