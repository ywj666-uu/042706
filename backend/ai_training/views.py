from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from django.utils import timezone

from ai_training.models import (
    Exercise, KeypointStandard, FeedbackMessage,
    TrainingSession, PoseAnalysis, FeedbackLog, RealtimeSession
)
from ai_training.serializers import (
    ExerciseSerializer, ExerciseCreateSerializer, ExerciseUpdateSerializer,
    KeypointStandardSerializer, FeedbackMessageSerializer,
    TrainingSessionSerializer, TrainingSessionCreateSerializer,
    PoseAnalysisSerializer, FeedbackLogSerializer,
    RealtimeSessionSerializer, RealtimeSessionCreateSerializer
)
from accounts.permissions import HasAnyPermission


class ExerciseViewSet(viewsets.ModelViewSet):
    queryset = Exercise.objects.all().order_by('code')
    serializer_class = ExerciseSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['category', 'difficulty', 'is_active']
    search_fields = ['name', 'code', 'description']
    ordering_fields = ['code', 'name', 'created_at', 'updated_at']

    def get_serializer_class(self):
        if self.action == 'create':
            return ExerciseCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return ExerciseUpdateSerializer
        return ExerciseSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.IsAuthenticated]
        else:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['exercise_manage']
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        return Exercise.objects.filter(is_active=True).order_by('code')


class KeypointStandardViewSet(viewsets.ModelViewSet):
    queryset = KeypointStandard.objects.all().order_by('exercise', 'id')
    serializer_class = KeypointStandardSerializer
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['exercise', 'keypoint_name', 'is_critical']
    ordering_fields = ['id', 'weight']

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.IsAuthenticated]
        else:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['exercise_manage']
        return [permission() for permission in permission_classes]


class FeedbackMessageViewSet(viewsets.ModelViewSet):
    queryset = FeedbackMessage.objects.all().order_by('exercise', '-priority')
    serializer_class = FeedbackMessageSerializer
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['exercise', 'feedback_type', 'priority', 'is_active']
    ordering_fields = ['id', 'priority']

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.IsAuthenticated]
        else:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['exercise_manage']
        return [permission() for permission in permission_classes]


class TrainingSessionViewSet(viewsets.ModelViewSet):
    queryset = TrainingSession.objects.all().order_by('-created_at')
    serializer_class = TrainingSessionSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['member', 'coach', 'exercise', 'status', 'is_archived']
    search_fields = ['session_code', 'notes']
    ordering_fields = ['created_at', 'actual_start', 'overall_score']

    def get_serializer_class(self):
        if self.action == 'create':
            return TrainingSessionCreateSerializer
        return TrainingSessionSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.IsAuthenticated]
        else:
            permission_classes = [permissions.IsAuthenticated]
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser:
            return TrainingSession.objects.all().order_by('-created_at')
        return TrainingSession.objects.filter(
            coach=user
        ).order_by('-created_at')

    @action(detail=True, methods=['post'], url_path='start')
    def start_session(self, request, pk=None):
        session = self.get_object()
        if session.status != 'pending':
            return Response(
                {'error': '只能开始待开始的训练会话'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session.status = 'in_progress'
        session.actual_start = timezone.now()
        session.save()
        
        return Response({
            'message': '训练开始',
            'session_code': session.session_code
        })

    @action(detail=True, methods=['post'], url_path='pause')
    def pause_session(self, request, pk=None):
        session = self.get_object()
        if session.status != 'in_progress':
            return Response(
                {'error': '只能暂停进行中的训练会话'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session.status = 'paused'
        session.save()
        
        return Response({'message': '训练已暂停'})

    @action(detail=True, methods=['post'], url_path='complete')
    def complete_session(self, request, pk=None):
        session = self.get_object()
        if session.status not in ['in_progress', 'paused']:
            return Response(
                {'error': '只能完成进行中或已暂停的训练会话'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session.status = 'completed'
        session.actual_end = timezone.now()
        if session.actual_start:
            session.actual_duration_seconds = int(
                (session.actual_end - session.actual_start).total_seconds()
            )
        session.completed_sets = session.target_sets
        session.save()
        
        return Response({
            'message': '训练已完成',
            'duration_seconds': session.actual_duration_seconds
        })

    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel_session(self, request, pk=None):
        session = self.get_object()
        if session.status not in ['pending', 'paused']:
            return Response(
                {'error': '只能取消待开始或已暂停的训练会话'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session.status = 'cancelled'
        session.save()
        
        return Response({'message': '训练已取消'})


class PoseAnalysisViewSet(viewsets.ModelViewSet):
    queryset = PoseAnalysis.objects.all().order_by('training_session', 'frame_number')
    serializer_class = PoseAnalysisSerializer
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['training_session', 'status', 'has_issues']
    ordering_fields = ['frame_number', 'timestamp']

    def get_permissions(self):
        return [permissions.IsAuthenticated()]


class FeedbackLogViewSet(viewsets.ModelViewSet):
    queryset = FeedbackLog.objects.all().order_by('-created_at')
    serializer_class = FeedbackLogSerializer
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['training_session', 'feedback_type', 'was_played']
    ordering_fields = ['created_at']

    def get_permissions(self):
        return [permissions.IsAuthenticated()]


class RealtimeSessionViewSet(viewsets.ModelViewSet):
    queryset = RealtimeSession.objects.all().order_by('-created_at')
    serializer_class = RealtimeSessionSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['member', 'coach', 'status', 'voice_enabled']
    search_fields = ['session_code', 'device_id']
    ordering_fields = ['created_at', 'started_at']

    def get_serializer_class(self):
        if self.action == 'create':
            return RealtimeSessionCreateSerializer
        return RealtimeSessionSerializer

    def get_permissions(self):
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser:
            return RealtimeSession.objects.all().order_by('-created_at')
        return RealtimeSession.objects.filter(
            coach=user
        ).order_by('-created_at')

    @action(detail=True, methods=['post'], url_path='connect')
    def connect_session(self, request, pk=None):
        session = self.get_object()
        session.status = 'connected'
        session.started_at = timezone.now()
        session.save()
        
        return Response({
            'message': '连接成功',
            'session_code': session.session_code
        })

    @action(detail=True, methods=['post'], url_path='start-streaming')
    def start_streaming(self, request, pk=None):
        session = self.get_object()
        if session.status != 'connected':
            return Response(
                {'error': '会话未连接'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session.status = 'streaming'
        session.save()
        
        return Response({'message': '开始视频流'})

    @action(detail=True, methods=['post'], url_path='heartbeat')
    def heartbeat(self, request, pk=None):
        session = self.get_object()
        session.last_heartbeat = timezone.now()
        
        frames_received = request.data.get('frames_received')
        frames_analyzed = request.data.get('frames_analyzed')
        
        if frames_received:
            session.frames_received = frames_received
        if frames_analyzed:
            session.frames_analyzed = frames_analyzed
        
        session.save()
        
        return Response({
            'status': session.status,
            'message': '心跳更新成功'
        })

    @action(detail=True, methods=['post'], url_path='submit-feedback')
    def submit_feedback(self, request, pk=None):
        session = self.get_object()
        
        feedback_type = request.data.get('feedback_type')
        message = request.data.get('message')
        short_message = request.data.get('short_message')
        trigger_keypoint = request.data.get('trigger_keypoint')
        current_angle = request.data.get('current_angle')
        target_angle_range = request.data.get('target_angle_range')
        
        training_session = session.training_session
        
        feedback_log = FeedbackLog.objects.create(
            training_session=training_session,
            feedback_type=feedback_type,
            message=message,
            short_message=short_message,
            trigger_keypoint=trigger_keypoint,
            current_angle=current_angle,
            target_angle_range=target_angle_range,
            was_played=True,
            play_timestamp=timezone.now()
        )
        
        if training_session:
            if feedback_type in ['warning', 'corrective']:
                training_session.warning_count += 1
            training_session.feedback_count += 1
            training_session.save()
        
        return Response({
            'message': '反馈已记录',
            'feedback_id': feedback_log.id
        })

    @action(detail=True, methods=['post'], url-path='disconnect')
    def disconnect_session(self, request, pk=None):
        session = self.get_object()
        session.status = 'disconnected'
        session.ended_at = timezone.now()
        if session.started_at:
            session.total_duration_seconds = int(
                (session.ended_at - session.started_at).total_seconds()
            )
        session.save()
        
        return Response({
            'message': '已断开连接',
            'duration_seconds': session.total_duration_seconds
        })
