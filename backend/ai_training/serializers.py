from rest_framework import serializers
from ai_training.models import (
    Exercise, KeypointStandard, FeedbackMessage,
    TrainingSession, PoseAnalysis, FeedbackLog, RealtimeSession,
    UserConsent, ArchivedBiometricData, DataPurgeLog
)


class KeypointStandardSerializer(serializers.ModelSerializer):
    class Meta:
        model = KeypointStandard
        fields = [
            'id', 'exercise', 'keypoint_name', 'keypoint_code',
            'min_angle', 'max_angle', 'tolerance',
            'reference_side', 'symmetry_check', 'symmetry_tolerance',
            'weight', 'is_critical',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class FeedbackMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeedbackMessage
        fields = [
            'id', 'exercise', 'feedback_type', 'priority',
            'message', 'message_zh', 'short_message',
            'trigger_condition', 'trigger_keypoint',
            'trigger_angle_min', 'trigger_angle_max',
            'repeat_count', 'cooldown_seconds',
            'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ExerciseSerializer(serializers.ModelSerializer):
    keypoint_standards = KeypointStandardSerializer(many=True, read_only=True)
    feedback_messages = FeedbackMessageSerializer(many=True, read_only=True)

    class Meta:
        model = Exercise
        fields = [
            'id', 'name', 'code', 'category', 'difficulty',
            'description', 'instructions', 'precautions',
            'target_duration', 'target_sets', 'target_reps', 'rest_between_sets',
            'calories_per_minute', 'equipment_required',
            'image', 'video_url',
            'is_active', 'keypoint_standards', 'feedback_messages',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ExerciseCreateSerializer(serializers.ModelSerializer):
    keypoint_standards_data = serializers.ListField(
        child=serializers.JSONField(),
        write_only=True,
        required=False
    )
    feedback_messages_data = serializers.ListField(
        child=serializers.JSONField(),
        write_only=True,
        required=False
    )

    class Meta:
        model = Exercise
        fields = [
            'name', 'code', 'category', 'difficulty',
            'description', 'instructions', 'precautions',
            'target_duration', 'target_sets', 'target_reps', 'rest_between_sets',
            'calories_per_minute', 'equipment_required',
            'image', 'video_url', 'is_active',
            'keypoint_standards_data', 'feedback_messages_data'
        ]

    def create(self, validated_data):
        keypoint_data = validated_data.pop('keypoint_standards_data', [])
        feedback_data = validated_data.pop('feedback_messages_data', [])
        
        exercise = Exercise.objects.create(**validated_data)
        
        for kp in keypoint_data:
            KeypointStandard.objects.create(exercise=exercise, **kp)
        
        for fb in feedback_data:
            FeedbackMessage.objects.create(exercise=exercise, **fb)
        
        return exercise


class ExerciseUpdateSerializer(serializers.ModelSerializer):
    keypoint_standards_data = serializers.ListField(
        child=serializers.JSONField(),
        write_only=True,
        required=False
    )
    feedback_messages_data = serializers.ListField(
        child=serializers.JSONField(),
        write_only=True,
        required=False
    )

    class Meta:
        model = Exercise
        fields = [
            'name', 'category', 'difficulty',
            'description', 'instructions', 'precautions',
            'target_duration', 'target_sets', 'target_reps', 'rest_between_sets',
            'calories_per_minute', 'equipment_required',
            'image', 'video_url', 'is_active',
            'keypoint_standards_data', 'feedback_messages_data'
        ]

    def update(self, instance, validated_data):
        keypoint_data = validated_data.pop('keypoint_standards_data', None)
        feedback_data = validated_data.pop('feedback_messages_data', None)
        
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        if keypoint_data is not None:
            instance.keypoint_standards.all().delete()
            for kp in keypoint_data:
                KeypointStandard.objects.create(exercise=instance, **kp)
        
        if feedback_data is not None:
            instance.feedback_messages.all().delete()
            for fb in feedback_data:
                FeedbackMessage.objects.create(exercise=instance, **fb)
        
        return instance


class PoseAnalysisSerializer(serializers.ModelSerializer):
    class Meta:
        model = PoseAnalysis
        fields = [
            'id', 'training_session', 'frame_number', 'timestamp',
            'relative_time_seconds', 'status',
            'pose_score', 'confidence_score',
            'has_issues',
            'left_shoulder_angle', 'right_shoulder_angle',
            'left_elbow_angle', 'right_elbow_angle',
            'left_hip_angle', 'right_hip_angle',
            'left_knee_angle', 'right_knee_angle',
            'left_ankle_angle', 'right_ankle_angle',
            'torso_bend_angle', 'head_tilt_angle',
            'shoulder_symmetry', 'hip_symmetry', 'knee_symmetry',
            'processed_at', 'processing_duration_ms',
            'created_at'
        ]
        read_only_fields = ['id', 'timestamp', 'created_at']


class PoseAnalysisCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = PoseAnalysis
        fields = [
            'training_session', 'frame_number', 'relative_time_seconds',
            'status', 'pose_score', 'confidence_score',
            'has_issues',
            'left_shoulder_angle', 'right_shoulder_angle',
            'left_elbow_angle', 'right_elbow_angle',
            'left_hip_angle', 'right_hip_angle',
            'left_knee_angle', 'right_knee_angle',
            'left_ankle_angle', 'right_ankle_angle',
            'torso_bend_angle', 'head_tilt_angle',
            'shoulder_symmetry', 'hip_symmetry', 'knee_symmetry',
        ]


class FeedbackLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeedbackLog
        fields = [
            'id', 'training_session', 'pose_analysis', 'feedback_message',
            'feedback_type', 'message', 'short_message',
            'trigger_keypoint', 'current_angle', 'target_angle_range',
            'was_played', 'play_timestamp',
            'user_dismissed', 'dismissed_at',
            'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class TrainingSessionSerializer(serializers.ModelSerializer):
    exercise_info = serializers.SerializerMethodField()
    member_info = serializers.SerializerMethodField()
    coach_info = serializers.SerializerMethodField()
    pose_analyses = PoseAnalysisSerializer(many=True, read_only=True)
    feedback_logs = FeedbackLogSerializer(many=True, read_only=True)

    class Meta:
        model = TrainingSession
        fields = [
            'id', 'session_code', 'member', 'member_info',
            'coach', 'coach_info', 'exercise', 'exercise_info',
            'status', 'scheduled_start', 'actual_start', 'actual_end',
            'target_sets', 'completed_sets', 'target_reps_per_set',
            'actual_duration_seconds', 'estimated_calories',
            'overall_score', 'posture_score', 'rhythm_score',
            'stability_score', 'symmetry_score',
            'feedback_count', 'warning_count',
            'notes', 'coach_feedback',
            'is_archived', 'pose_analyses', 'feedback_logs',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'session_code', 'created_at', 'updated_at']

    def get_exercise_info(self, obj):
        if obj.exercise:
            return {
                'id': obj.exercise.id,
                'name': obj.exercise.name,
                'code': obj.exercise.code,
                'category': obj.exercise.category
            }
        return None

    def get_member_info(self, obj):
        if obj.member:
            return {
                'id': obj.member.id,
                'member_number': obj.member.member_number,
                'username': obj.member.user.username if obj.member.user else None
            }
        return None

    def get_coach_info(self, obj):
        if obj.coach:
            return {
                'id': obj.coach.id,
                'username': obj.coach.username,
                'full_name': obj.coach.get_full_name()
            }
        return None


class TrainingSessionCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrainingSession
        fields = [
            'member', 'coach', 'exercise',
            'scheduled_start', 'target_sets', 'target_reps_per_set',
            'notes'
        ]


class RealtimeSessionSerializer(serializers.ModelSerializer):
    training_session_info = serializers.SerializerMethodField()
    member_info = serializers.SerializerMethodField()
    coach_info = serializers.SerializerMethodField()

    class Meta:
        model = RealtimeSession
        fields = [
            'id', 'session_code', 'training_session', 'training_session_info',
            'member', 'member_info', 'coach', 'coach_info',
            'status', 'device_id', 'camera_type', 'resolution', 'fps',
            'voice_enabled', 'voice_volume', 'feedback_frequency',
            'started_at', 'ended_at', 'total_duration_seconds',
            'frames_received', 'frames_analyzed', 'frames_dropped',
            'error_message', 'last_heartbeat',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'session_code', 'created_at', 'updated_at']

    def get_training_session_info(self, obj):
        if obj.training_session:
            return {
                'id': obj.training_session.id,
                'session_code': obj.training_session.session_code,
                'status': obj.training_session.status,
                'exercise_name': obj.training_session.exercise.name if obj.training_session.exercise else None
            }
        return None

    def get_member_info(self, obj):
        if obj.member:
            return {
                'id': obj.member.id,
                'member_number': obj.member.member_number,
                'username': obj.member.user.username if obj.member.user else None
            }
        return None

    def get_coach_info(self, obj):
        if obj.coach:
            return {
                'id': obj.coach.id,
                'username': obj.coach.username,
                'full_name': obj.coach.get_full_name()
            }
        return None


class RealtimeSessionCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = RealtimeSession
        fields = [
            'member', 'coach', 'device_id', 'camera_type',
            'voice_enabled', 'voice_volume', 'feedback_frequency'
        ]


class UserConsentSerializer(serializers.ModelSerializer):
    member_info = serializers.SerializerMethodField()
    signed_by_info = serializers.SerializerMethodField()
    is_valid = serializers.ReadOnlyField()

    class Meta:
        model = UserConsent
        fields = [
            'id', 'member', 'member_info',
            'consent_type', 'data_retention_policy',
            'consent_signed', 'consent_signed_at', 'consent_expires_at',
            'signed_by', 'signed_by_info',
            'consent_document_reference', 'consent_document_hash',
            'data_usage_purpose', 'additional_notes',
            'is_active', 'revoked_at', 'revoked_reason',
            'is_valid',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'is_valid', 'created_at', 'updated_at']

    def get_member_info(self, obj):
        if obj.member:
            return {
                'id': obj.member.id,
                'member_number': obj.member.member_number,
                'username': obj.member.user.username if obj.member.user else None
            }
        return None

    def get_signed_by_info(self, obj):
        if obj.signed_by:
            return {
                'id': obj.signed_by.id,
                'username': obj.signed_by.username,
                'full_name': obj.signed_by.get_full_name()
            }
        return None


class UserConsentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserConsent
        fields = [
            'member', 'consent_type', 'data_retention_policy',
            'consent_signed', 'consent_expires_at',
            'signed_by', 'consent_document_reference', 'consent_document_hash',
            'data_usage_purpose', 'additional_notes'
        ]


class ArchivedBiometricDataSerializer(serializers.ModelSerializer):
    consent_info = serializers.SerializerMethodField()
    member_info = serializers.SerializerMethodField()

    class Meta:
        model = ArchivedBiometricData
        fields = [
            'id', 'session_code', 'training_session',
            'member', 'member_info', 'consent', 'consent_info',
            'archive_status', 'storage_type',
            'storage_location', 'encryption_key_reference',
            'data_hash_sha256', 'data_size_bytes', 'frame_count',
            'archive_started_at', 'archive_completed_at',
            'scheduled_deletion_at', 'actual_deletion_at',
            'access_count', 'last_accessed_at', 'last_accessed_by',
            'archive_notes', 'deletion_reason',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'archive_started_at', 'created_at', 'updated_at',
            'access_count', 'last_accessed_at', 'last_accessed_by'
        ]

    def get_consent_info(self, obj):
        if obj.consent:
            return {
                'id': obj.consent.id,
                'consent_type': obj.consent.consent_type,
                'consent_type_display': obj.consent.get_consent_type_display(),
                'data_retention_policy': obj.consent.data_retention_policy
            }
        return None

    def get_member_info(self, obj):
        if obj.member:
            return {
                'id': obj.member.id,
                'member_number': obj.member.member_number,
                'username': obj.member.user.username if obj.member.user else None
            }
        return None


class ArchivedBiometricDataCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArchivedBiometricData
        fields = [
            'session_code', 'training_session', 'member', 'consent',
            'storage_type', 'storage_location', 'encryption_key_reference',
            'data_hash_sha256', 'data_size_bytes', 'frame_count',
            'scheduled_deletion_at', 'archive_notes'
        ]


class DataPurgeLogSerializer(serializers.ModelSerializer):
    member_info = serializers.SerializerMethodField()
    triggered_by_info = serializers.SerializerMethodField()

    class Meta:
        model = DataPurgeLog
        fields = [
            'id', 'purge_type', 'purge_status',
            'member', 'member_info', 'session_code',
            'data_description', 'records_count', 'data_size_bytes',
            'purge_started_at', 'purge_completed_at',
            'triggered_by', 'triggered_by_info',
            'purge_details', 'error_message',
            'created_at'
        ]
        read_only_fields = ['id', 'purge_started_at', 'created_at']

    def get_member_info(self, obj):
        if obj.member:
            return {
                'id': obj.member.id,
                'member_number': obj.member.member_number,
                'username': obj.member.user.username if obj.member.user else None
            }
        return None

    def get_triggered_by_info(self, obj):
        if obj.triggered_by:
            return {
                'id': obj.triggered_by.id,
                'username': obj.triggered_by.username,
                'full_name': obj.triggered_by.get_full_name()
            }
        return None
