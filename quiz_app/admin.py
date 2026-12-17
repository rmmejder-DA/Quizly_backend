"""Admin configuration for quizzes and their questions."""

from django.contrib import admin

from quiz_app.forms import QuizQuestionForm
from quiz_app.models import Quiz, QuizQuestion


class QuizQuestionInline(admin.StackedInline):
    """Edit the questions directly on the quiz page."""

    model = QuizQuestion
    form = QuizQuestionForm
    extra = 0
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    """Manage quizzes including their questions."""

    list_display = ('id', 'title', 'owner', 'created_at')
    search_fields = ('title', 'owner__username')
    readonly_fields = ('created_at', 'updated_at')
    inlines = [QuizQuestionInline]


@admin.register(QuizQuestion)
class QuizQuestionAdmin(admin.ModelAdmin):
    """Manage single quiz questions."""

    form = QuizQuestionForm
    list_display = ('id', 'quiz', 'question_title', 'answer')
    search_fields = ('question_title', 'quiz__title')
    readonly_fields = ('created_at', 'updated_at')
