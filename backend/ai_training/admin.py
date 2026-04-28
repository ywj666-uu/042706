from django.contrib import admin
from ai_training.models import (
    Exercise, KeypointStandard, FeedbackMessage,
    TrainingSession, PoseAnalysis, FeedbackLog, RealtimeSession
)


class KeypointStandardInline(admin.TabularInline):
    model = KeypointStandard
    extra = 0
    fields = ('keypoint_name', 'min_angle', 'max_angle', 'tolerance', 'weight', 'is_critical')


class FeedbackMessageInline(admin.TabularInline):
    model = FeedbackMessage
    extra = 0
    fields = ('feedback_type', 'priority', 'short_message', 'trigger_condition')


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'category', 'difficulty', 'target_sets', 'target_reps', 'is_active')
    list_filter = ('category', 'difficulty', 'is_active')
    search_fields = ('name', 'code', 'description')
    inlines = [KeypointStandardInline, FeedbackMessageInline]


@admin.register(KeypointStandard)
class KeypointStandardAdmin(admin.ModelAdmin):
    list_display = ('exercise', 'keypoint_name', 'min_angle', 'max_angle', 'tolerance', 'weight', 'is_critical')
    list_filter = ('exercise', 'keypoint_name', 'is_critical')
    search_fields = ('exercise__name', 'keypoint_name')


@admin.register(FeedbackMessage)
class FeedbackMessageAdmin(admin.ModelAdmin):
    list_display = ('exercise', 'feedback_type', 'priority', 'short_message', 'is_active')
    list_filter = ('exercise', 'feedback_type', 'priority', 'is_active')
    search_fields = ('exercise__name', 'message', 'short_message')


@admin.register(TrainingSession)
class TrainingSessionAdmin(admin.ModelAdmin):
    list_display = ('session_code', 'member', 'exercise', 'status', 'overall_score', 'actual_start')
    list_filter = ('status', 'exercise')
    search_fields = ('session_code', 'member__user__username', 'exercise__name')
    readonly_fields = ('session_code',)


@admin.register(PoseAnalysis)
class PoseAnalysisAdmin(admin.ModelAdmin):
    list_display = ('training_session', 'frame_number', 'pose_score', 'confidence_score', 'status')
    list_filter = ('status', 'has_issues')
    search_fields = ('training_session__session_code',)


@admin.register(FeedbackLog)
class FeedbackLogAdmin(admin.ModelAdmin):
    list_display = ('training_session', 'feedback_type', 'short_message', 'was_played', 'created_at')
    list_filter = ('feedback_type', 'was_played')
    search_fields = ('training_session__session_code', 'message')


@admin.register(RealtimeSession)
class RealtimeSessionAdmin(admin.ModelAdmin):
    list_display = ('session_code', 'member', 'status', 'started_at', 'frames_received')
    list_filter = ('status', 'voice_enabled')
    search_fields = ('session_code', 'member__user__username')
    readonly_fields = ('session_code',)
