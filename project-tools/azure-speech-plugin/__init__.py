"""Profile-scoped Azure Speech backends using Hermes' public provider APIs."""
from pathlib import Path


def register(ctx):
    from .providers import AzureTranscription, AzureVoice

    credentials = Path(__file__).resolve().parents[2] / 'tools/azure-speech-test-20261107/config.json'
    ctx.register_transcription_provider(AzureTranscription(credentials))
    ctx.register_tts_provider(AzureVoice(credentials))
