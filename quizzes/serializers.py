"""Serializers for quiz creation, retrieval and partial updates."""

from rest_framework import serializers

from quizzes.models import Quiz, QuizQuestion
from quizzes.utils import is_youtube_url


class QuestionSerializer(serializers.ModelSerializer):
    """Read-only representation of a quiz question."""

    class Meta:
        model = QuizQuestion
        fields = [
            'id',
            'question_title',
            'question_options',
            'answer',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields


class QuizSerializer(serializers.ModelSerializer):
    """Quiz with its questions. Only title and description are writable."""

    questions = QuestionSerializer(many=True, read_only=True)

    class Meta:
        model = Quiz
        fields = [
            'id',
            'title',
            'description',
            'created_at',
            'updated_at',
            'video_url',
            'questions',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'video_url']


class QuizCreateSerializer(serializers.Serializer):
    """Validates the YouTube URL used to generate a new quiz."""

    url = serializers.URLField(max_length=500)

    def validate_url(self, value):
        """Accept only YouTube video URLs."""
        if not is_youtube_url(value):
            raise serializers.ValidationError('Nur YouTube-URLs sind erlaubt.')
        return value
