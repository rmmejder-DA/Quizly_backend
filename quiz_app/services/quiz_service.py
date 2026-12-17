"""Pipeline that turns a YouTube URL into a stored quiz."""

import tempfile

from quiz_app.models import Quiz, QuizQuestion
from quiz_app.services.errors import QuizGenerationError
from quiz_app.services.gemini import (
    INVALID_QUIZ_MESSAGE,
    OPTION_COUNT,
    QUESTION_COUNT,
    request_quiz_data,
)
from quiz_app.services.transcription import transcribe_audio
from quiz_app.services.youtube import canonical_youtube_url, download_audio

TITLE_MAX_LENGTH = 255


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


def transcribe_video(video_url):
    """Download the opening audio of the video and return its transcript."""
    with tempfile.TemporaryDirectory() as temp_dir:
        audio_path = download_audio(video_url, temp_dir)
        return transcribe_audio(audio_path)


def create_quiz_from_url(video_url, owner):
    """Run the full pipeline and return the stored quiz for the owner."""
    transcript = transcribe_video(video_url)
    quiz_data = request_quiz_data(transcript)
    validate_quiz_data(quiz_data)
    return save_quiz(owner, video_url, quiz_data)
