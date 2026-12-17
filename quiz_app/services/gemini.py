"""Quiz generation with Google Gemini Flash."""

import json

from django.conf import settings
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from quiz_app.services.errors import QuizGenerationError

QUESTION_COUNT = 10
OPTION_COUNT = 4
INVALID_QUIZ_MESSAGE = 'Die KI hat kein gültiges Quiz erstellt.'
GEMINI_REQUEST_FAILED_MESSAGE = 'Die KI-Anfrage ist fehlgeschlagen.'
GEMINI_MODEL_FALLBACKS = (
    'gemini-3.5-flash',
    'gemini-3.8-flash',
    'gemini-3.5-flash-lite',
)
RETRYABLE_GEMINI_CODES = {429, 503}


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


def generate_with_model(client, model, prompt):
    """Call one Gemini model and return its response text."""
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type='application/json'
        ),
    )
    return response.text


def request_quiz_data(transcript):
    """Ask Gemini Flash for the quiz content and return it as a dict."""
    if not settings.GEMINI_API_KEY:
        raise QuizGenerationError('GEMINI_API_KEY ist nicht gesetzt.')
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    prompt = build_quiz_prompt(transcript)
    last_error = None
    for model in gemini_models():
        try:
            return parse_quiz_json(generate_with_model(client, model, prompt))
        except genai_errors.APIError as error:
            last_error = error
            if error.code not in RETRYABLE_GEMINI_CODES:
                break
    raise QuizGenerationError(GEMINI_REQUEST_FAILED_MESSAGE) from last_error
