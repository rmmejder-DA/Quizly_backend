"""Helper functions for the quiz generation pipeline.

The pipeline downloads the audio of a YouTube video with yt-dlp (FFmpeg is
used for the conversion), transcribes it with Whisper and lets Gemini Flash
create the quiz questions.
"""

import functools
import json
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import yt_dlp
from django.conf import settings
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from quizzes.models import Quiz, QuizQuestion

YOUTUBE_HOSTS = {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be'}
MAX_AUDIO_SECONDS = 180
QUESTION_COUNT = 10
OPTION_COUNT = 4
TITLE_MAX_LENGTH = 255
INVALID_QUIZ_MESSAGE = 'Die KI hat kein gültiges Quiz erstellt.'
GEMINI_REQUEST_FAILED_MESSAGE = 'Die KI-Anfrage ist fehlgeschlagen.'
GEMINI_MODEL_FALLBACKS = (
    'gemini-3.5-flash',
    'gemini-3.8-flash',
    'gemini-3.5-flash-lite',
)
RETRYABLE_GEMINI_CODES = {429, 503}


class QuizGenerationError(Exception):
    """Raised when the AI pipeline cannot produce a valid quiz."""


class InvalidVideoError(QuizGenerationError):
    """Raised when the audio of the given video cannot be obtained."""


def is_youtube_url(url):
    """Return True if the URL points to a YouTube host."""
    return urlparse(url).hostname in YOUTUBE_HOSTS


def youtube_video_id(url):
    """Return the video id from a watch, short, embed or youtu.be URL."""
    parsed = urlparse(url)
    query_id = parse_qs(parsed.query).get('v', [None])[0]
    if query_id:
        return query_id
    parts = [part for part in parsed.path.split('/') if part]
    if parsed.hostname == 'youtu.be' and parts:
        return parts[0]
    if parts and parts[0] in {'shorts', 'embed', 'live'} and len(parts) > 1:
        return parts[1]
    return None


def canonical_youtube_url(url):
    """Return a watch URL. The frontend embed code only reads the v= parameter."""
    video_id = youtube_video_id(url)
    if not video_id:
        return url
    return f'https://www.youtube.com/watch?v={video_id}'


def audio_download_range():
    """Limit the download to the opening section of the video."""
    return yt_dlp.utils.download_range_func(None, [(0, MAX_AUDIO_SECONDS)])


def build_download_options(target_dir):
    """Return the yt-dlp options that extract a short audio clip as MP3."""
    return {
        'format': 'bestaudio/best',
        'noplaylist': True,
        'quiet': True,
        'outtmpl': str(Path(target_dir) / '%(id)s.%(ext)s'),
        'download_ranges': audio_download_range(),
        'force_keyframes_at_cuts': True,
        'postprocessors': [
            {'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3'}
        ],
    }


def find_mp3_file(target_dir):
    """Return the first MP3 file in target_dir or raise InvalidVideoError."""
    audio_files = list(Path(target_dir).glob('*.mp3'))
    if not audio_files:
        raise InvalidVideoError('Das Audio konnte nicht erzeugt werden.')
    return audio_files[0]


def download_audio(video_url, target_dir):
    """Download the audio track of a YouTube video as MP3 into target_dir."""
    options = build_download_options(target_dir)
    try:
        with yt_dlp.YoutubeDL(options) as downloader:
            downloader.download([video_url])
    except yt_dlp.utils.DownloadError as error:
        raise InvalidVideoError(
            'Das Video konnte nicht geladen werden.'
        ) from error
    return find_mp3_file(target_dir)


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


def build_quiz_prompt(transcript):
    """Build the prompt that asks Gemini for a quiz in JSON format."""
    return (
        'Erstelle aus dem folgenden Video-Transkript ein Quiz mit genau '
        f'{QUESTION_COUNT} Fragen auf Deutsch. Jede Frage hat genau '
        f'{OPTION_COUNT} Antwortmöglichkeiten. "answer" muss exakt eine '
        'dieser Antwortmöglichkeiten sein. Gib außerdem einen kurzen '
        '"title" und eine "description" für das Quiz zurück. Antworte '
        'ausschließlich als JSON im Format {"title": str, "description": '
        'str, "questions": [{"question_title": str, "question_options": '
        '[str], "answer": str}]}.\n\n'
        f'Transkript:\n{transcript}'
    )


def parse_quiz_json(response_text):
    """Parse the JSON text returned by Gemini."""
    try:
        return json.loads(response_text)
    except (TypeError, json.JSONDecodeError) as error:
        raise QuizGenerationError(INVALID_QUIZ_MESSAGE) from error


def gemini_models():
    """Return the configured model first, then known fallbacks."""
    models = [settings.GEMINI_MODEL, *GEMINI_MODEL_FALLBACKS]
    unique_models = []
    for model in models:
        if model and model not in unique_models:
            unique_models.append(model)
    return unique_models


def request_quiz_data(transcript):
    """Ask Gemini Flash for the quiz content and return it as a dict."""
    if not settings.GEMINI_API_KEY:
        raise QuizGenerationError('GEMINI_API_KEY ist nicht gesetzt.')
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    prompt = build_quiz_prompt(transcript)
    last_error = None
    for model in gemini_models():
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type='application/json'
                ),
            )
        except genai_errors.APIError as error:
            last_error = error
            if error.code in RETRYABLE_GEMINI_CODES:
                continue
            raise QuizGenerationError(GEMINI_REQUEST_FAILED_MESSAGE) from error
        return parse_quiz_json(response.text)
    raise QuizGenerationError(GEMINI_REQUEST_FAILED_MESSAGE) from last_error


def is_valid_question(question):
    """Check title, option count and that the answer is one of the options."""
    if not isinstance(question, dict) or not question.get('question_title'):
        return False
    options = question.get('question_options')
    return (
        isinstance(options, list)
        and len(options) == OPTION_COUNT
        and question.get('answer') in options
    )


def validate_quiz_data(quiz_data):
    """Raise QuizGenerationError unless the quiz has the requested shape."""
    questions = (
        quiz_data.get('questions') if isinstance(quiz_data, dict) else None
    )
    is_valid = (
        isinstance(questions, list)
        and len(questions) == QUESTION_COUNT
        and all(is_valid_question(question) for question in questions)
    )
    if not is_valid:
        raise QuizGenerationError(INVALID_QUIZ_MESSAGE)


def save_quiz(owner, video_url, quiz_data):
    """Store the generated quiz and its questions for the given owner."""
    quiz = Quiz.objects.create(
        owner=owner,
        video_url=canonical_youtube_url(video_url),
        title=(quiz_data.get('title') or 'Neues Quiz')[:TITLE_MAX_LENGTH],
        description=quiz_data.get('description') or '',
    )
    save_questions(quiz, quiz_data['questions'])
    return quiz


def save_questions(quiz, questions_data):
    """Create the QuizQuestion rows of a quiz in a single query."""
    QuizQuestion.objects.bulk_create(
        QuizQuestion(
            quiz=quiz,
            question_title=question['question_title'],
            question_options=question['question_options'],
            answer=question['answer'],
        )
        for question in questions_data
    )


def create_quiz_from_url(video_url, owner):
    """Run the full pipeline and return the stored quiz for the owner."""
    with tempfile.TemporaryDirectory() as temp_dir:
        audio_path = download_audio(video_url, temp_dir)
        transcript = transcribe_audio(audio_path)
    quiz_data = request_quiz_data(transcript)
    validate_quiz_data(quiz_data)
    return save_quiz(owner, video_url, quiz_data)
