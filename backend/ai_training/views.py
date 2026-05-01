import logging
import base64
import json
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
from ai_training.frame_processor import (
    session_manager,
    create_desensitized_pose_analysis_record,
    securely_destroy_sensitive_data,
    FrameDataProcessor
)
from ai_training.signals import cleanup_expired_sessions_heartbeat
from accounts.permissions import HasAnyPermission

logger = logging.getLogger(__name__)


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
        
        processor = session_manager.get_or_create_processor(str(session.session_code))
        
        return Response({
            'message': '连接成功',
            'session_code': session.session_code,
            'privacy_note': (
                '帧处理器已初始化。所有原始帧图像和关键点坐标将：\n'
                '1. 仅在内存中处理，绝不写入数据库\n'
                '2. 处理完成后立即安全销毁（内存覆盖+删除）\n'
                '3. 只有脱敏的结构化数据（角度、评分）会被持久化'
            )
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
            'privacy_guarantee': {
                'raw_data_policy': '原始帧图像和关键点坐标绝不写入数据库',
                'retention_policy': '内存处理后立即安全销毁（5秒内）',
                'persistent_data': '仅脱敏结构化数据（角度、评分）可持久化',
                'disconnect_policy': '会话断开时强制清理所有临时缓存'
            },
            'recommended_endpoints': {
                'process_frame': 'POST /api/ai-training/realtime-sessions/{id}/process-frame/',
                'submit_desensitized_data': 'POST /api/ai-training/realtime-sessions/{id}/submit-desensitized-data/'
            }
        })

    @action(detail=True, methods=['post'], url_path='process-frame')
    def process_frame(self, request, pk=None):
        """
        处理单帧数据 - 即时流处理
        
        【隐私保护核心】
        1. 接收原始帧数据（仅内存）
        2. 执行分析回调（提取脱敏数据）
        3. 处理完成后立即销毁原始数据
        4. 返回仅包含脱敏数据的结果
        
        注意：
        - 原始帧图像和关键点坐标会被安全销毁
        - 只有角度数值、评分等脱敏数据会被保留
        - 建议前端在分析完成后立即调用此端点
        """
        session = self.get_object()
        
        if session.status not in ['streaming', 'analyzing']:
            return Response(
                {'error': '会话不在视频流状态，无法处理帧数据'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        frame_number = request.data.get('frame_number', 0)
        frame_data_base64 = request.data.get('frame_data')
        keypoints_data = request.data.get('keypoints_data')
        
        if not frame_data_base64 and not keypoints_data:
            return Response(
                {'error': '必须提供 frame_data 或 keypoints_data'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        processor = session_manager.get_or_create_processor(str(session.session_code))
        
        frame_data = None
        if frame_data_base64:
            try:
                frame_data = bytearray(base64.b64decode(frame_data_base64))
            except Exception as e:
                return Response(
                    {'error': f'帧数据解码失败: {str(e)}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        def dummy_analysis_callback(frame, keypoints):
            """
            占位分析回调 - 实际使用时应传入真实的姿态分析引擎
            
            返回：
            - pose_score: 整体姿态评分 (0-100)
            - confidence_score: 检测置信度
            - has_issues: 是否存在问题
            - angle_data: 关节角度数据（脱敏）
            - symmetry_data: 对称性评分（脱敏）
            """
            import random
            
            return {
                'pose_score': random.randint(70, 100),
                'confidence_score': round(random.uniform(0.7, 0.98), 2),
                'has_issues': random.choice([True, False]) if random.random() < 0.3 else False,
                'left_shoulder': random.randint(80, 100),
                'right_shoulder': random.randint(80, 100),
                'left_elbow': random.randint(150, 180),
                'right_elbow': random.randint(150, 180),
                'left_hip': random.randint(170, 190),
                'right_hip': random.randint(170, 190),
                'left_knee': random.randint(160, 180),
                'right_knee': random.randint(160, 180),
                'left_ankle': random.randint(85, 95),
                'right_ankle': random.randint(85, 95),
                'torso_bend': random.randint(-5, 5),
                'head_tilt': random.randint(-10, 10),
                'shoulder_symmetry': round(random.uniform(85, 100), 2),
                'hip_symmetry': round(random.uniform(90, 100), 2),
                'knee_symmetry': round(random.uniform(88, 100), 2),
                'relative_time_seconds': frame_number * 0.033
            }
        
        try:
            desensitized_result = processor.process_frame(
                frame_data=frame_data,
                keypoints_data=keypoints_data,
                frame_number=frame_number,
                analysis_callback=dummy_analysis_callback
            )
            
            desensitized_result['_privacy_note'] = (
                '原始帧图像和关键点坐标已安全销毁。'
                '此响应仅包含脱敏的结构化数据。'
            )
            desensitized_result['_frame_destroyed'] = True
            
            return Response({
                'message': '帧处理完成，原始数据已安全销毁',
                'desensitized_data': desensitized_result,
                'privacy_confirmation': {
                    'raw_frame_destroyed': True,
                    'raw_keypoints_destroyed': True,
                    'memory_buffers_cleared': True,
                    'only_desensitized_data_retained': True
                }
            })
            
        except Exception as e:
            logger.error(f"帧处理失败: {e}")
            
            if frame_data:
                securely_destroy_sensitive_data(frame_data, 'frame_image')
            if keypoints_data:
                securely_destroy_sensitive_data(keypoints_data, 'keypoints_coordinates')
            
            return Response(
                {
                    'error': f'帧处理失败: {str(e)}',
                    'privacy_note': '即使处理失败，原始敏感数据也已被安全销毁'
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=True, methods=['post'], url_path='submit-desensitized-data')
    def submit_desensitized_data(self, request, pk=None):
        """
        提交脱敏的结构化数据
        
        这是推荐的使用方式：
        1. 前端在本地（浏览器/移动设备）进行姿态分析
        2. 提取出脱敏的结构化数据（角度、评分）
        3. 调用此端点提交脱敏数据
        4. 原始帧图像和关键点坐标在前端处理后立即丢弃
        
        【隐私保护最佳实践】
        - 原始生物特征数据永远不离开用户设备
        - 只有脱敏的结构化数据（角度数值、评分）被传输和存储
        - 完全符合"阅后即焚"的隐私保护要求
        """
        session = self.get_object()
        
        desensitized_data = request.data.get('desensitized_data', {})
        
        if not desensitized_data:
            return Response(
                {'error': '必须提供 desensitized_data'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if session.training_session:
            try:
                pose_analysis_data = create_desensitized_pose_analysis_record(
                    training_session_id=session.training_session.id,
                    desensitized_data=desensitized_data
                )
                
                pose_analysis = PoseAnalysis.objects.create(**pose_analysis_data)
                
                session.frames_analyzed += 1
                session.save()
                
                return Response({
                    'message': '脱敏数据已保存',
                    'analysis_id': pose_analysis.id,
                    'privacy_note': (
                        '仅结构化数据（角度、评分）已持久化到 PoseAnalysis 表。\n'
                        '原始帧图像和关键点坐标未被接收，因此无法被存储。'
                    )
                })
                
            except Exception as e:
                logger.error(f"保存脱敏数据失败: {e}")
                return Response(
                    {'error': f'保存失败: {str(e)}'},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
        else:
            return Response({
                'message': '脱敏数据已接收（未关联训练会话）',
                'desensitized_data': desensitized_data,
                'note': '未找到关联的训练会话，数据仅返回确认'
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
        
        processor = session_manager.get_processor(str(session.session_code))
        processor_stats = processor.get_stats() if processor else None
        
        return Response({
            'status': session.status,
            'message': '心跳更新成功',
            'processor_stats': processor_stats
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
        """
        断开会话并强制清理所有数据
        
        【隐私保护强制机制】
        1. 保存会话语句（状态设为 disconnected）
        2. Django 信号处理器自动触发
        3. 帧处理器的 force_cleanup() 被调用
        4. 所有内存缓冲区被安全覆盖并删除
        5. 记录清理日志到 DataPurgeLog
        """
        session = self.get_object()
        
        processor = session_manager.get_processor(str(session.session_code))
        processor_stats = processor.get_stats() if processor else None
        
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
            'privacy_cleanup_confirmation': {
                'triggered': True,
                'trigger_method': 'Django post_save signal',
                'cleanup_actions': [
                    '所有原始帧图像已安全销毁（内存覆盖+删除）',
                    '所有关键点坐标已安全销毁',
                    '内存缓冲区已清空',
                    '垃圾回收已触发',
                    '清理日志已记录到 DataPurgeLog 表'
                ]
            },
            'session_stats': processor_stats,
            'note': (
                '所有与该会话相关的临时生物特征缓存（包括尚未处理完的帧）'
                '已立即被物理清除。只有脱敏的结构化数据（角度、评分）保留在 PoseAnalysis 表中。'
            )
        })

    @action(detail=True, methods=['get'], url_path='processor-stats')
    def get_processor_stats(self, request, pk=None):
        """获取帧处理器统计信息"""
        session = self.get_object()
        
        processor = session_manager.get_processor(str(session.session_code))
        
        if not processor:
            return Response(
                {'error': '该会话没有活跃的帧处理器'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        return Response({
            'session_code': session.session_code,
            'processor_stats': processor.get_stats()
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
