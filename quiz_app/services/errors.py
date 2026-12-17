"""Exceptions raised by the quiz generation pipeline."""


class QuizGenerationError(Exception):
    """Raised when the AI pipeline cannot produce a valid quiz."""


class InvalidVideoError(QuizGenerationError):
    """Raised when the audio of the given video cannot be obtained."""
