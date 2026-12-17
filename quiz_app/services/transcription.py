"""Speech-to-text with a locally running Whisper model."""

import functools

from django.conf import settings


@functools.lru_cache(maxsize=1)
def load_whisper_model():
    """Load the configured Whisper model once and reuse it."""
    # Imported lazily because torch is heavy and only needed for transcription.
    import whisper

    return whisper.load_model(settings.WHISPER_MODEL)


def whisper_options():
    """Return decode options that keep CPU transcription short."""
    return {'fp16': False, 'beam_size': 1, 'best_of': 1, 'temperature': 0}


def transcribe_audio(audio_path):
    """Transcribe the audio file to plain text using Whisper."""
    result = load_whisper_model().transcribe(
        str(audio_path), **whisper_options()
    )
    return result['text'].strip()
