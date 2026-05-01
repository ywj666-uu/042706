"""
WebXR 健身视图层

核心端点：
1. 数字分身管理：创建、配置
2. 虚拟场景管理：浏览、下载
3. 沉浸式训练会话：开始、结束、进度
4. 运动数据转换：脱敏数据 → 数字分身动作
5. 成就系统：获取、展示

数据隐私保证：
- 仅使用脱敏的结构化数据（角度、评分）
- 不接触任何原始生物特征数据
- 原始数据（帧图像、关键点坐标）绝不离开用户设备
"""

import logging
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from django.utils import timezone
from django.db import transaction

from webxr_fitness.models import (
    AvatarProfile, VirtualScene, ImmersiveTrainingSession,
    AvatarAchievement, MemberAchievement, XRDevice
)
from webxr_fitness.serializers import (
    AvatarProfileSerializer, AvatarProfileCreateSerializer,
    VirtualSceneSerializer, VirtualSceneDetailSerializer, VirtualSceneListSerializer,
    ImmersiveTrainingSessionSerializer, ImmersiveTrainingSessionCreateSerializer,
    AvatarAchievementSerializer, MemberAchievementSerializer,
    XRDeviceSerializer,
    MotionDataRequestSerializer, SceneProgressResponseSerializer,
    PresetSceneListSerializer
)
from webxr_fitness import (
    AvatarPowerSourceEngine, get_preset_scene, PRESET_SCENES,
    create_motion_data_from_pose_analysis, create_jingyuetan_scene
)
from accounts.permissions import HasAnyPermission

logger = logging.getLogger(__name__)


class AvatarProfileViewSet(viewsets.ModelViewSet):
    """数字分身管理"""
    
    queryset = AvatarProfile.objects.all().order_by('-created_at')
    serializer_class = AvatarProfileSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['member', 'gender', 'body_type', 'is_active']
    search_fields = ['avatar_name']
    ordering_fields = ['created_at', 'updated_at']
    
    def get_serializer_class(self):
        if self.action == 'create':
            return AvatarProfileCreateSerializer
        return AvatarProfileSerializer
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.IsAuthenticated]
        else:
            permission_classes = [permissions.IsAuthenticated]
        return [permission() for permission in permission_classes]
    
    def get_queryset(self):
        user = self.request.user
        if user.is_superuser:
            return AvatarProfile.objects.all().order_by('-created_at')
        
        try:
            member = user.member_profile
            return AvatarProfile.objects.filter(member=member).order_by('-created_at')
        except:
            return AvatarProfile.objects.none()
    
    def perform_create(self, serializer):
        try:
            member = self.request.user.member_profile
            serializer.save(member=member)
        except:
            pass


class VirtualSceneViewSet(viewsets.ReadOnlyModelViewSet):
    """虚拟场景管理（只读，管理员可通过其他方式添加）"""
    
    queryset = VirtualScene.objects.filter(is_active=True).order_by('-is_featured', '-usage_count')
    serializer_class = VirtualSceneListSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['scene_type', 'difficulty', 'is_featured']
    search_fields = ['name', 'scene_id', 'description', 'location']
    ordering_fields = ['name', 'total_distance_km', 'usage_count', 'average_rating']
    
    def get_permissions(self):
        return [permissions.IsAuthenticated()]
    
    def get_serializer_class(self):
        if self.action == 'retrieve':
            return VirtualSceneDetailSerializer
        return VirtualSceneListSerializer
    
    @action(detail=True, methods=['get'], url_path='progress-info')
    def get_progress_info(self, request, pk=None):
        """
        获取场景进度信息
        
        根据当前位置计算在场景中的进度
        """
        scene = self.get_object()
        
        position_str = request.query_params.get('position', '0,0,0')
        try:
            position = tuple(float(x) for x in position_str.split(','))
        except:
            position = (0.0, 0.0, 0.0)
        
        from webxr_fitness import VirtualScene as VirtualSceneEngine
        
        engine_scene = VirtualSceneEngine(
            scene_id=scene.scene_id,
            name=scene.name,
            description=scene.description,
        )
        
        path_points = scene.get_path_points()
        for point in path_points:
            pos = point.get('position', [0, 0, 0])
            engine_scene.add_path_point(
                position=tuple(pos),
                landmark_name=point.get('landmark_name'),
                elevation_meters=point.get('elevation_meters', 0),
                scenic_rating=point.get('scenic_rating', 5.0),
            )
        
        progress_info = engine_scene.get_progress_info(position)
        
        return Response(progress_info)
    
    @action(detail=False, methods=['get'], url_path='presets')
    def get_preset_scenes(self, request):
        """获取预设场景列表"""
        preset_list = []
        
        for scene_id in PRESET_SCENES.keys():
            scene = get_preset_scene(scene_id)
            if scene:
                preset_list.append({
                    'scene_id': scene.scene_id,
                    'name': scene.name,
                    'scene_type': scene.scene_type.value,
                    'total_distance_km': scene.total_distance_km,
                    'elevation_gain_meters': scene.elevation_gain_meters,
                    'description': scene.description,
                    'environment_settings': scene.environment_settings,
                    'landmarks': scene.landmarks,
                })
        
        return Response(preset_list)
    
    @action(detail=False, methods=['get'], url_path='jingyuetan')
    def get_jingyuetan_scene(self, request):
        """
        获取长春净月潭场景详情
        
        这是预设场景的示例，展示如何将脱敏运动数据转化为元宇宙中的数字分身动力源
        """
        scene = create_jingyuetan_scene()
        
        return Response({
            'scene_id': scene.scene_id,
            'name': scene.name,
            'scene_type': scene.scene_type.value,
            'description': scene.description,
            'total_distance_km': scene.total_distance_km,
            'elevation_gain_meters': scene.elevation_gain_meters,
            'environment_settings': scene.environment_settings,
            'landmarks': scene.landmarks,
            'path_points_count': len(scene.path_points),
            'sample_path_points': [
                {
                    'landmark_name': p.landmark_name,
                    'elevation_meters': p.elevation_meters,
                    'distance_from_start': p.distance_from_start,
                    'scenic_rating': p.scenic_rating,
                }
                for p in scene.path_points[:5]
            ],
            'usage_guide': (
                '使用方式：\n'
                '1. 前端在本地进行姿态检测（原始数据不离开设备）\n'
                '2. 提取脱敏的结构化数据（角度、评分）\n'
                '3. 调用 /api/webxr/motion/convert/ 转换为数字分身动作\n'
                '4. 在净月潭虚拟场景中进行沉浸式训练'
            ),
            'privacy_note': (
                '隐私保护保证：\n'
                '1. 原始帧图像和关键点坐标绝不离开用户设备\n'
                '2. 仅传输脱敏的结构化数据（角度数值、评分）\n'
                '3. 数据不包含任何可识别个人身份的生物特征\n'
                '4. 符合"阅后即焚"的隐私保护要求'
            )
        })


class ImmersiveTrainingSessionViewSet(viewsets.ModelViewSet):
    """沉浸式训练会话管理"""
    
    queryset = ImmersiveTrainingSession.objects.all().order_by('-created_at')
    serializer_class = ImmersiveTrainingSessionSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['member', 'virtual_scene', 'status', 'device_type']
    search_fields = ['session_code']
    ordering_fields = ['created_at', 'started_at', 'completed_at']
    
    def get_serializer_class(self):
        if self.action == 'create':
            return ImmersiveTrainingSessionCreateSerializer
        return ImmersiveTrainingSessionSerializer
    
    def get_permissions(self):
        return [permissions.IsAuthenticated()]
    
    def get_queryset(self):
        user = self.request.user
        if user.is_superuser:
            return ImmersiveTrainingSession.objects.all().order_by('-created_at')
        
        try:
            member = user.member_profile
            return ImmersiveTrainingSession.objects.filter(member=member).order_by('-created_at')
        except:
            return ImmersiveTrainingSession.objects.none()
    
    def perform_create(self, serializer):
        try:
            member = self.request.user.member_profile
            serializer.save(member=member, status='pending')
        except:
            pass
    
    @action(detail=True, methods=['post'], url_path='start')
    def start_session(self, request, pk=None):
        """开始沉浸式训练"""
        session = self.get_object()
        
        if session.status != 'pending':
            return Response(
                {'error': '只能开始待开始的会话'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session.status = 'active'
        session.started_at = timezone.now()
        session.save()
        
        return Response({
            'message': '沉浸式训练开始',
            'session_code': session.session_code,
            'privacy_guide': (
                '隐私保护指引：\n'
                '1. 请在本地设备进行姿态检测\n'
                '2. 仅将脱敏的角度数据、评分发送到服务器\n'
                '3. 原始帧图像和关键点坐标绝不上传'
            )
        })
    
    @action(detail=True, methods=['post'], url_path='pause')
    def pause_session(self, request, pk=None):
        """暂停训练"""
        session = self.get_object()
        
        if session.status != 'active':
            return Response(
                {'error': '只能暂停进行中的会话'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session.status = 'paused'
        session.save()
        
        return Response({
            'message': '训练已暂停',
            'session_code': session.session_code
        })
    
    @action(detail=True, methods=['post'], url_path='resume')
    def resume_session(self, request, pk=None):
        """恢复训练"""
        session = self.get_object()
        
        if session.status != 'paused':
            return Response(
                {'error': '只能恢复已暂停的会话'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session.status = 'active'
        session.save()
        
        return Response({
            'message': '训练已恢复',
            'session_code': session.session_code
        })
    
    @action(detail=True, methods=['post'], url_path='complete')
    def complete_session(self, request, pk=None):
        """完成训练"""
        session = self.get_object()
        
        if session.status not in ['active', 'paused']:
            return Response(
                {'error': '只能完成进行中或已暂停的会话'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session.status = 'completed'
        session.completed_at = timezone.now()
        
        if session.started_at:
            session.actual_duration_seconds = int(
                (session.completed_at - session.started_at).total_seconds()
            )
        
        session.save()
        
        return Response({
            'message': '沉浸式训练完成',
            'session_code': session.session_code,
            'duration_seconds': session.actual_duration_seconds,
            'distance_traveled': session.distance_traveled_meters,
            'calories_burned': session.calories_burned,
        })
    
    @action(detail=True, methods=['post'], url_path='update-progress')
    def update_progress(self, request, pk=None):
        """
        更新训练进度
        
        接收脱敏的运动数据，更新会话进度
        """
        session = self.get_object()
        
        if session.status not in ['active', 'paused']:
            return Response(
                {'error': '会话不活跃'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        distance_meters = request.data.get('distance_meters', 0)
        progress_percent = request.data.get('progress_percent')
        elevation_gained = request.data.get('elevation_gained_meters', 0)
        calories_burned = request.data.get('calories_burned', 0)
        average_speed = request.data.get('average_speed_kmh')
        landmarks_visited = request.data.get('landmarks_visited', [])
        
        if distance_meters:
            session.distance_traveled_meters += distance_meters
        
        if progress_percent is not None:
            session.progress_percent = progress_percent
        
        if elevation_gained:
            session.elevation_gained_meters += elevation_gained
        
        if calories_burned:
            session.calories_burned += calories_burned
        
        if average_speed:
            session.average_speed_kmh = average_speed
        
        if landmarks_visited:
            existing = session.landmarks_visited or []
            for landmark in landmarks_visited:
                if landmark not in existing:
                    existing.append(landmark)
            session.landmarks_visited = existing
        
        session.save()
        
        return Response({
            'message': '进度已更新',
            'current_distance': session.distance_traveled_meters,
            'current_progress': session.progress_percent,
            'total_calories': session.calories_burned,
        })


class MotionDataViewSet(viewsets.ViewSet):
    """
    运动数据转换接口
    
    将脱敏的姿态分析数据转换为数字分身运动数据
    """
    
    permission_classes = [permissions.IsAuthenticated]
    
    @action(detail=False, methods=['post'], url_path='convert')
    def convert_motion_data(self, request):
        """
        将脱敏的姿态分析数据转换为数字分身运动数据
        
        【隐私保护核心】
        - 只接收脱敏的结构化数据（角度、评分）
        - 不接收任何原始生物特征数据
        - 原始数据（帧图像、关键点坐标）在前端处理后即丢弃
        
        请求示例：
        {
            "angle_data": {
                "left_shoulder": 90.0,
                "right_shoulder": 90.0,
                "left_elbow": 160.0,
                "right_elbow": 160.0,
                ...
            },
            "symmetry_data": {
                "shoulder_symmetry": 95.5,
                "hip_symmetry": 98.0,
                "knee_symmetry": 96.5
            },
            "pose_score": 85,
            "exercise_type": "running",
            "previous_position": [0.0, 0.0, 0.0]
        }
        """
        serializer = MotionDataRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        
        motion_data = create_motion_data_from_pose_analysis(
            angle_data=data['angle_data'],
            symmetry_data=data.get('symmetry_data', {}),
            pose_score=data['pose_score'],
            exercise_type=data.get('exercise_type'),
            previous_position=tuple(data.get('previous_position', [0.0, 0.0, 0.0])),
        )
        
        return Response({
            'motion_data': motion_data,
            'privacy_note': (
                '此响应仅包含脱敏的数字分身运动数据。\n'
                '原始生物特征数据（帧图像、关键点坐标）从未被接收，因此无法被存储。\n'
                '数据完全符合"阅后即焚"的隐私保护要求。'
            )
        })
    
    @action(detail=False, methods=['get'], url_path='engine-info')
    def get_engine_info(self, request):
        """获取动力源引擎信息"""
        engine = AvatarPowerSourceEngine()
        
        return Response({
            'engine_name': '数字分身动力源引擎',
            'version': '1.0.0',
            'capabilities': {
                'pose_to_motion': '姿态数据 → 运动数据转换',
                'angle_to_animation': '关节角度 → 动画状态',
                'symmetry_to_quality': '对称性 → 运动质量评估',
            },
            'supported_avatar_states': [
                'idle', 'walking', 'running', 'jumping',
                'squatting', 'punching', 'kicking',
                'swimming', 'cycling', 'yoga_pose'
            ],
            'data_input_format': {
                'required': ['angle_data', 'pose_score'],
                'optional': ['symmetry_data', 'exercise_type', 'previous_position'],
            },
            'privacy_guarantee': (
                '✓ 仅使用脱敏的结构化数据（角度、评分）\n'
                '✓ 不接触任何原始生物特征数据\n'
                '✓ 原始数据（帧图像、关键点坐标）绝不离开用户设备\n'
                '✓ 符合"阅后即焚"的隐私保护要求'
            )
        })


class AvatarAchievementViewSet(viewsets.ReadOnlyModelViewSet):
    """数字分身成就管理（只读）"""
    
    queryset = AvatarAchievement.objects.filter(is_active=True).order_by('achievement_type', 'rarity')
    serializer_class = AvatarAchievementSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['achievement_type', 'rarity', 'virtual_scene']
    search_fields = ['name', 'achievement_id', 'description']
    ordering_fields = ['achievement_type', 'rarity', 'points_reward']
    
    def get_permissions(self):
        return [permissions.IsAuthenticated()]


class MemberAchievementViewSet(viewsets.ModelViewSet):
    """会员成就管理"""
    
    queryset = MemberAchievement.objects.all().order_by('-earned_at')
    serializer_class = MemberAchievementSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['member', 'achievement', 'is_new']
    ordering_fields = ['earned_at']
    
    def get_permissions(self):
        return [permissions.IsAuthenticated()]
    
    def get_queryset(self):
        user = self.request.user
        if user.is_superuser:
            return MemberAchievement.objects.all().order_by('-earned_at')
        
        try:
            member = user.member_profile
            return MemberAchievement.objects.filter(member=member).order_by('-earned_at')
        except:
            return MemberAchievement.objects.none()
    
    @action(detail=False, methods=['post'], url_path='mark-read')
    def mark_read(self, request):
        """标记成就为已读"""
        achievement_ids = request.data.get('achievement_ids', [])
        
        if not achievement_ids:
            return Response(
                {'error': '请提供成就ID列表'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            member = request.user.member_profile
            count = MemberAchievement.objects.filter(
                member=member,
                id__in=achievement_ids,
                is_new=True
            ).update(is_new=False)
            
            return Response({
                'message': f'已标记 {count} 个成就为已读'
            })
        except:
            return Response(
                {'error': '操作失败'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class XRDeviceViewSet(viewsets.ModelViewSet):
    """XR设备管理"""
    
    queryset = XRDevice.objects.all().order_by('-last_used_at')
    serializer_class = XRDeviceSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['member', 'device_category', 'is_registered', 'is_active']
    search_fields = ['device_name', 'device_model']
    ordering_fields = ['last_used_at', 'usage_count', 'created_at']
    
    def get_permissions(self):
        return [permissions.IsAuthenticated()]
    
    def get_queryset(self):
        user = self.request.user
        if user.is_superuser:
            return XRDevice.objects.all().order_by('-last_used_at')
        
        try:
            member = user.member_profile
            return XRDevice.objects.filter(member=member).order_by('-last_used_at')
        except:
            return XRDevice.objects.none()
    
    def perform_create(self, serializer):
        try:
            member = self.request.user.member_profile
            serializer.save(member=member)
        except:
            pass
