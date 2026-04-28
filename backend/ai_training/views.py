from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from django.utils import timezone

from ai_training.models import (
    Exercise, KeypointStandard, FeedbackMessage,
    TrainingSession, PoseAnalysis, FeedbackLog, RealtimeSession,
    UserConsent, ArchivedBiometricData, DataPurgeLog
)
from ai_training.serializers import (
    ExerciseSerializer, ExerciseCreateSerializer, ExerciseUpdateSerializer,
    KeypointStandardSerializer, FeedbackMessageSerializer,
    TrainingSessionSerializer, TrainingSessionCreateSerializer,
    PoseAnalysisSerializer, PoseAnalysisCreateSerializer, FeedbackLogSerializer,
    RealtimeSessionSerializer, RealtimeSessionCreateSerializer,
    UserConsentSerializer, UserConsentCreateSerializer,
    ArchivedBiometricDataSerializer, ArchivedBiometricDataCreateSerializer,
    DataPurgeLogSerializer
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
        return [permissions.IsAuthenticated()]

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

    def get_serializer_class(self):
        if self.action == 'create':
            return PoseAnalysisCreateSerializer
        return PoseAnalysisSerializer

    def get_permissions(self):
        return [permissions.IsAuthenticated()]

    def create(self, request, *args, **kwargs):
        return Response(
            {'error': '姿态分析记录仅用于存储脱敏后的角度数据。原始生物特征数据（关键点坐标、帧图像）不应写入数据库。'},
            status=status.HTTP_403_FORBIDDEN
        )

    @action(detail=False, methods=['post'], url_path='submit-angle-data')
    def submit_angle_data(self, request):
        training_session_id = request.data.get('training_session_id')
        frame_number = request.data.get('frame_number')
        relative_time_seconds = request.data.get('relative_time_seconds')
        
        pose_score = request.data.get('pose_score')
        confidence_score = request.data.get('confidence_score')
        has_issues = request.data.get('has_issues', False)
        
        angle_data = request.data.get('angle_data', {})
        
        try:
            analysis = PoseAnalysis.objects.create(
                training_session_id=training_session_id,
                frame_number=frame_number,
                relative_time_seconds=relative_time_seconds,
                status='completed',
                pose_score=pose_score,
                confidence_score=confidence_score,
                has_issues=has_issues,
                left_shoulder_angle=angle_data.get('left_shoulder'),
                right_shoulder_angle=angle_data.get('right_shoulder'),
                left_elbow_angle=angle_data.get('left_elbow'),
                right_elbow_angle=angle_data.get('right_elbow'),
                left_hip_angle=angle_data.get('left_hip'),
                right_hip_angle=angle_data.get('right_hip'),
                left_knee_angle=angle_data.get('left_knee'),
                right_knee_angle=angle_data.get('right_knee'),
                left_ankle_angle=angle_data.get('left_ankle'),
                right_ankle_angle=angle_data.get('right_ankle'),
                torso_bend_angle=angle_data.get('torso_bend'),
                head_tilt_angle=angle_data.get('head_tilt'),
                shoulder_symmetry=angle_data.get('shoulder_symmetry'),
                hip_symmetry=angle_data.get('hip_symmetry'),
                knee_symmetry=angle_data.get('knee_symmetry'),
                processed_at=timezone.now(),
            )
            
            return Response({
                'message': '角度数据已保存',
                'analysis_id': analysis.id
            })
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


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
        
        return Response({
            'message': '开始视频流',
            'note': '原始帧图像和关键点坐标应仅在内存中处理，不应写入数据库。'
        })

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

    @action(detail=True, methods=['post'], url_path='disconnect')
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
            'duration_seconds': session.total_duration_seconds,
            'note': '所有内存中的生物特征数据（帧图像、关键点坐标）应已被清理。'
        })


class UserConsentViewSet(viewsets.ModelViewSet):
    queryset = UserConsent.objects.all().order_by('-created_at')
    serializer_class = UserConsentSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['member', 'consent_type', 'consent_signed', 'is_active']
    search_fields = ['data_usage_purpose', 'additional_notes']
    ordering_fields = ['created_at', 'consent_signed_at']

    def get_serializer_class(self):
        if self.action == 'create':
            return UserConsentCreateSerializer
        return UserConsentSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['consent_view', 'consent_manage']
        else:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['consent_manage']
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser:
            return UserConsent.objects.all().order_by('-created_at')
        return UserConsent.objects.filter(
            signed_by=user
        ).order_by('-created_at')

    @action(detail=True, methods=['post'], url_path='sign')
    def sign_consent(self, request, pk=None):
        consent = self.get_object()
        
        if consent.consent_signed:
            return Response(
                {'error': '该授权已签署'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        consent.consent_signed = True
        consent.consent_signed_at = timezone.now()
        consent.signed_by = request.user
        consent.save()
        
        return Response({
            'message': '授权已签署',
            'consent_id': consent.id
        })

    @action(detail=True, methods=['post'], url_path='revoke')
    def revoke_consent(self, request, pk=None):
        consent = self.get_object()
        
        reason = request.data.get('reason', '用户主动撤销')
        
        consent.is_active = False
        consent.revoked_at = timezone.now()
        consent.revoked_reason = reason
        consent.save()
        
        return Response({
            'message': '授权已撤销',
            'reason': reason
        })


class ArchivedBiometricDataViewSet(viewsets.ModelViewSet):
    queryset = ArchivedBiometricData.objects.all().order_by('-created_at')
    serializer_class = ArchivedBiometricDataSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['member', 'consent', 'archive_status', 'storage_type']
    search_fields = ['session_code', 'archive_notes']
    ordering_fields = ['created_at', 'archive_started_at', 'scheduled_deletion_at']

    def get_serializer_class(self):
        if self.action == 'create':
            return ArchivedBiometricDataCreateSerializer
        return ArchivedBiometricDataSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['archive_view', 'archive_manage']
        else:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['archive_manage']
        return [permission() for permission in permission_classes]

    def create(self, request, *args, **kwargs):
        consent_id = request.data.get('consent')
        
        if not consent_id:
            return Response(
                {'error': '必须提供关联的用户授权记录'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            consent = UserConsent.objects.get(id=consent_id)
            if not consent.is_valid():
                return Response(
                    {'error': '授权无效或已过期/撤销'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            if consent.consent_type not in ['medical_archive', 'research']:
                return Response(
                    {'error': '该授权类型不允许数据归档'},
                    status=status.HTTP_403_FORBIDDEN
                )
        except UserConsent.DoesNotExist:
            return Response(
                {'error': '授权记录不存在'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        return super().create(request, *args, **kwargs)

    @action(detail=True, methods=['post'], url_path='mark-deleted')
    def mark_deleted(self, request, pk=None):
        archived_data = self.get_object()
        
        reason = request.data.get('reason', '数据保留期限到期')
        
        archived_data.mark_deleted(reason)
        
        return Response({
            'message': '数据已标记为删除',
            'reason': reason,
            'note': '实际数据应从隔离存储区物理删除，此处仅记录日志。'
        })

    @action(detail=True, methods=['post'], url_path='request-access')
    def request_access(self, request, pk=None):
        archived_data = self.get_object()
        
        archived_data.access_count += 1
        archived_data.last_accessed_at = timezone.now()
        archived_data.last_accessed_by = request.user
        archived_data.save()
        
        return Response({
            'message': '访问请求已记录',
            'note': '实际数据访问需要额外的安全验证流程。'
        })


class DataPurgeLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DataPurgeLog.objects.all().order_by('-created_at')
    serializer_class = DataPurgeLogSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['purge_type', 'purge_status', 'member']
    search_fields = ['data_description', 'purge_details', 'error_message']
    ordering_fields = ['created_at', 'purge_started_at']

    def get_permissions(self):
        permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
        self.permission_codes = ['purge_log_view']
        return [permission() for permission in permission_classes]

    @action(detail=False, methods=['post'], url_path='log-purge')
    def log_purge(self, request):
        purge_type = request.data.get('purge_type')
        purge_status = request.data.get('purge_status', 'completed')
        data_description = request.data.get('data_description', '')
        records_count = request.data.get('records_count', 0)
        data_size_bytes = request.data.get('data_size_bytes', 0)
        purge_details = request.data.get('purge_details', {})
        error_message = request.data.get('error_message')
        
        purge_log = DataPurgeLog.objects.create(
            purge_type=purge_type,
            purge_status=purge_status,
            member_id=request.data.get('member_id'),
            session_code=request.data.get('session_code'),
            data_description=data_description,
            records_count=records_count,
            data_size_bytes=data_size_bytes,
            purge_started_at=timezone.now(),
            purge_completed_at=timezone.now() if purge_status == 'completed' else None,
            triggered_by=request.user,
            purge_details=purge_details,
            error_message=error_message
        )
        
        return Response({
            'message': '数据清理已记录',
            'purge_log_id': purge_log.id
        })
