"""Database models for AI generated quizzes and their questions."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Quiz(models.Model):
    """A quiz generated from a YouTube video and owned by one user."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='quizzes',
    )
    video_url = models.URLField(max_length=500)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        """Return the quiz title."""
        return self.title


class QuizQuestion(models.Model):
    """A single multiple-choice question belonging to a quiz."""

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name='questions',
    )
    question_title = models.TextField()
    question_options = models.JSONField()
    answer = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        """Return the question text."""
        return self.question_title

    def clean(self):
        """Ensure the correct answer is one of the offered options."""
        if self.answer not in (self.question_options or []):
            raise ValidationError(
                {'answer': 'Die Antwort muss eine der Optionen sein.'}
            )
