"""Azure REST STT and PCM-streaming TTS. No credentials in source or errors."""
from __future__ import annotations

import io
import json
import logging
from pathlib import Path
import re
import stat
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
from xml.sax.saxutils import escape

from agent.transcription_provider import TranscriptionProvider
from agent.tts_provider import TTSProvider

log = logging.getLogger(__name__)
NAME = 'gadget_azure'
RATE = 24000
VOICE = 'pt-BR-AntonioNeural'


class AzureError(RuntimeError):
    """Public, credential-free failure."""


class AzureBackend:
    def __init__(self, credentials: Path):
        self.credentials = Path(credentials)

    def _settings(self):
        info = self.credentials.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise AzureError('Azure Speech credentials must be a private regular file')
        config = json.loads(self.credentials.read_text())
        key = config.get('AZURE_SPEECH_KEY', '')
        region = config.get('AZURE_SPEECH_REGION', '')
        if not isinstance(key, str) or not key or any(ord(c) < 33 or ord(c) > 126 for c in key):
            raise AzureError('Azure Speech key is missing or invalid')
        if not isinstance(region, str) or not re.fullmatch(r'[a-z][a-z0-9-]{1,39}', region):
            raise AzureError('Azure Speech region is invalid')
        return key, region

    def is_available(self):
        try:
            self._settings()
            return True
        except Exception:
            return False

    def _request(self, service, path, data, headers):
        key, region = self._settings()
        request = urllib.request.Request(
            f'https://{region}.{service}.speech.microsoft.com/{path}', data=data,
            headers={**headers, 'Ocp-Apim-Subscription-Key': key, 'User-Agent': 'Hermes-Gadget-Azure/0.1'},
        )
        try:
            return urllib.request.urlopen(request, timeout=25)
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            raise AzureError(f'Azure {service} returned HTTP {code}') from None
        except Exception:
            raise AzureError(f'Azure {service} connection failed') from None


class AzureVoice(AzureBackend, TTSProvider):
    name = NAME
    streams_pcm = True
    stream_sample_rate = RATE
    voice_compatible = True

    def default_voice(self):
        return VOICE

    def _audio(self, text, output_format, voice=None):
        voice = voice or VOICE
        if not re.fullmatch(r'[A-Za-z0-9-]{2,100}', voice):
            raise AzureError('Invalid Azure voice name')
        if not isinstance(text, str) or not text.strip() or len(text) > 10000:
            raise AzureError('Azure speech text must contain 1 to 10000 characters')
        ssml = f'<speak version="1.0" xml:lang="pt-BR"><voice name="{voice}">{escape(text)}</voice></speak>'
        return self._request('tts', 'cognitiveservices/v1', ssml.encode(), {
            'Content-Type': 'application/ssml+xml', 'X-Microsoft-OutputFormat': output_format,
        })

    def synthesize(self, text, output_path, *, voice=None, model=None, speed=None, format='mp3', **extra):
        formats = {
            'mp3': ('audio-24khz-48kbitrate-mono-mp3', '.mp3'),
            'wav': ('riff-24khz-16bit-mono-pcm', '.wav'),
        }
        azure_format, suffix = formats.get(format, formats['wav'])
        target = Path(output_path).with_suffix(suffix)
        try:
            with self._audio(text, azure_format, voice) as response:
                data = response.read(4000001)
            if not data or len(data) > 4000000:
                raise AzureError('Azure speech returned empty or excessive audio')
            target.write_bytes(data)
            return str(target)
        except AzureError:
            raise
        except Exception:
            raise AzureError('Azure speech synthesis failed') from None

    def stream(self, text, *, voice=None, model=None, format='pcm', **extra):
        if format != 'pcm':
            raise NotImplementedError('Azure streaming supplies PCM only')
        started = time.monotonic()
        count = 0
        carry = b''
        try:
            with self._audio(text, 'raw-24khz-16bit-mono-pcm', voice) as response:
                while True:
                    block = response.read(4800)
                    if not block:
                        break
                    data = carry + block
                    end = len(data) - len(data) % 2
                    carry = data[end:]
                    if end:
                        if count == 0:
                            log.info('Azure TTS first PCM after %d ms', round((time.monotonic()-started)*1000))
                        count += end
                        yield data[:end]
            if carry or count == 0:
                raise AzureError('Azure speech returned invalid PCM')
            log.info('Azure TTS PCM complete: %d bytes', count)
        except AzureError:
            raise
        except Exception:
            raise AzureError('Azure speech streaming failed') from None


class AzureTranscription(AzureBackend, TranscriptionProvider):
    name = NAME

    def transcribe(self, file_path, *, model=None, language=None, **extra):
        result = {'success': False, 'transcript': '', 'provider': NAME}
        started = time.monotonic()
        try:
            language = {'pt': 'pt-BR', 'en': 'en-US', 'es': 'es-ES'}.get(language, language) or 'pt-BR'
            if not re.fullmatch(r'[a-z]{2,3}-[A-Za-z0-9-]{2,20}', language):
                raise AzureError('Azure STT requires a language such as pt-BR')
            path = Path(file_path)
            if path.stat().st_size > 20000000:
                raise AzureError('Audio exceeds the Azure integration limit')
            converted = subprocess.run([
                'ffmpeg', '-v', 'error', '-nostdin', '-i', str(path), '-ac', '1', '-ar', '16000',
                '-acodec', 'pcm_s16le', '-f', 'wav', 'pipe:1',
            ], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20, check=True)
            with wave.open(io.BytesIO(converted.stdout)) as audio:
                pcm = audio.readframes(16000 * 600 + 1)
            if not pcm or len(pcm) > 16000 * 2 * 600:
                raise AzureError('Audio is empty or longer than ten minutes')
            pieces = []
            # Short-audio REST is limited to 60 s. Preserve longer recordings in 50 s segments.
            for offset in range(0, len(pcm), 16000 * 2 * 50):
                segment = io.BytesIO()
                with wave.open(segment, 'wb') as audio:
                    audio.setnchannels(1)
                    audio.setsampwidth(2)
                    audio.setframerate(16000)
                    audio.writeframes(pcm[offset:offset + 16000 * 2 * 50])
                query = urllib.parse.urlencode({'language': language, 'format': 'simple'})
                with self._request('stt', 'speech/recognition/conversation/cognitiveservices/v1?' + query,
                                   segment.getvalue(), {'Content-Type': 'audio/wav; codecs=audio/pcm; samplerate=16000',
                                                        'Accept': 'application/json'}) as response:
                    data = json.loads(response.read(100000))
                status = data.get('RecognitionStatus')
                if status == 'Success' and isinstance(data.get('DisplayText'), str):
                    pieces.append(data['DisplayText'])
                elif status != 'NoMatch':
                    raise AzureError('Azure did not complete speech recognition')
            transcript = ' '.join(pieces).strip()
            if not transcript:
                raise AzureError('Azure detected no speech')
            result.update(success=True, transcript=transcript)
            log.info('Azure STT complete after %d ms', round((time.monotonic()-started)*1000))
        except AzureError as exc:
            result['error'] = str(exc)
        except Exception:
            result['error'] = 'Azure speech recognition failed'
        return result
