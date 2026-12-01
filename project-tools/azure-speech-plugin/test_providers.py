"""Contract tests; mocked HTTP/ffmpeg, with real Hermes provider ABCs."""
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import urllib.error
import wave

from providers import AzureTranscription, AzureVoice


def wav_bytes(seconds=1):
    out = io.BytesIO()
    with wave.open(out, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b'\0\0' * (16000 * seconds))
    return out.getvalue()


class ProvidersTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.key = 'test-key-never-return-in-errors'
        self.config = self.root / 'config.json'
        self.config.write_text(json.dumps({'AZURE_SPEECH_KEY': self.key, 'AZURE_SPEECH_REGION': 'eastus'}))
        self.config.chmod(0o600)
        self.tts = AzureVoice(self.config)
        self.stt = AzureTranscription(self.config)

    def test_private_credentials_and_no_network_availability(self):
        with patch('urllib.request.urlopen', side_effect=AssertionError('unexpected network')):
            self.assertTrue(self.tts.is_available())
            self.config.chmod(0o644)
            self.assertFalse(self.tts.is_available())

    def test_pcm_alignment_and_generator_close_releases_response(self):
        class Response(io.BytesIO):
            def read(self, count=-1):
                return super().read(3)  # fragmented PCM, including half samples
        response = Response(b'abcdef')
        with patch('urllib.request.urlopen', return_value=response):
            chunks = list(self.tts.stream('Olá & adeus.'))
        self.assertEqual(b''.join(chunks), b'abcdef')
        self.assertTrue(all(len(c) % 2 == 0 for c in chunks))
        self.assertTrue(response.closed)
        response = io.BytesIO(b'abcd' * 2000)
        with patch('urllib.request.urlopen', return_value=response):
            stream = self.tts.stream('Teste de interrupção.')
            next(stream)
            stream.close()
        self.assertTrue(response.closed)

    def test_truncated_pcm_is_rejected(self):
        with patch('urllib.request.urlopen', return_value=io.BytesIO(b'abc')):
            with self.assertRaisesRegex(RuntimeError, 'invalid PCM'):
                list(self.tts.stream('Teste.'))

    def test_ssml_is_escaped_and_file_format_matches_extension(self):
        seen = []
        def request(req, **kwargs):
            seen.append(req)
            return io.BytesIO(b'RIFF-test')
        with patch('urllib.request.urlopen', side_effect=request):
            result = self.tts.synthesize('Olá <Will> & família.', str(self.root/'out.ogg'), format='ogg')
        self.assertTrue(result.endswith('.wav'))
        self.assertEqual(Path(result).read_bytes(), b'RIFF-test')
        self.assertIn(b'&lt;Will&gt; &amp;', seen[0].data)

    def test_http_errors_do_not_return_credentials_or_body(self):
        failure = urllib.error.HTTPError('https://example.invalid', 401, self.key, {}, io.BytesIO(self.key.encode()))
        with patch('urllib.request.urlopen', side_effect=failure):
            with self.assertRaisesRegex(RuntimeError, 'HTTP 401') as caught:
                self.tts.synthesize('Teste.', str(self.root/'out.mp3'))
        self.assertNotIn(self.key, str(caught.exception))

    def test_stt_segments_long_audio_and_normalizes_language(self):
        source = self.root/'input.wav'
        source.write_bytes(b'test source')
        payloads = []
        def request(req, **kwargs):
            payloads.append(req)
            return io.BytesIO(json.dumps({'RecognitionStatus':'Success', 'DisplayText':'Olá.'}).encode())
        with patch('subprocess.run', return_value=SimpleNamespace(stdout=wav_bytes(51))), \
             patch('urllib.request.urlopen', side_effect=request):
            result = self.stt.transcribe(str(source), language='pt')
        self.assertTrue(result['success'])
        self.assertEqual(result['transcript'], 'Olá. Olá.')
        self.assertEqual(len(payloads), 2)
        for req in payloads:
            self.assertIn('language=pt-BR', req.full_url)
            with wave.open(io.BytesIO(req.data)) as audio:
                self.assertLessEqual(audio.getnframes()/audio.getframerate(), 50)

    def test_no_speech_is_a_failure_not_a_fabricated_transcript(self):
        source = self.root/'input.wav'
        source.write_bytes(b'test source')
        with patch('subprocess.run', return_value=SimpleNamespace(stdout=wav_bytes())), \
             patch('urllib.request.urlopen', return_value=io.BytesIO(b'{"RecognitionStatus":"NoMatch"}')):
            result = self.stt.transcribe(str(source))
        self.assertFalse(result['success'])
        self.assertEqual(result['transcript'], '')


if __name__ == '__main__':
    unittest.main()
