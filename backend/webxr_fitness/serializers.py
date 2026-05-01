"""
WebXR 健身序列化器
"""

from rest_framework import serializers
from django.utils import timezone

from webxr_fitness.models import (
    AvatarProfile, VirtualScene, ImmersiveTrainingSession,
    AvatarAchievement, MemberAchievement, XRDevice
)


class AvatarProfileSerializer(serializers.ModelSerializer):
    """数字分身配置序列化器"""
    
    member_number = serializers.CharField(source='member.member_number', read_only=True)
    member_name = serializers.CharField(source='member.user.get_full_name', read_only=True)
    
    class Meta:
        model = AvatarProfile
        fields = [
            'id', 'member', 'member_number', 'member_name',
            'avatar_name', 'gender', 'body_type',
            'skin_color', 'hair_color', 'eye_color',
            'height_cm', 'outfit_style',
            'outfit_color_primary', 'outfit_color_secondary',
            'customizations', 'is_active',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class AvatarProfileCreateSerializer(serializers.ModelSerializer):
    """创建数字分身序列化器"""
    
    class Meta:
        model = AvatarProfile
        fields = [
            'avatar_name', 'gender', 'body_type',
            'skin_color', 'hair_color', 'eye_color',
            'height_cm', 'outfit_style',
            'outfit_color_primary', 'outfit_color_secondary',
            'customizations'
        ]


class VirtualSceneSerializer(serializers.ModelSerializer):
    """虚拟场景序列化器"""
    
    scene_type_display = serializers.CharField(source='get_scene_type_display', read_only=True)
    difficulty_display = serializers.CharField(source='get_difficulty_display', read_only=True)
    
    class Meta:
        model = VirtualScene
        fields = [
            'id', 'scene_id', 'name', 'name_en',
            'scene_type', 'scene_type_display',
            'difficulty', 'difficulty_display',
            'description', 'short_description', 'location',
            'total_distance_km', 'elevation_gain_meters',
            'elevation_loss_meters', 'estimated_duration_minutes',
            'thumbnail_url', 'preview_image_url',
            'is_preset', 'is_active', 'is_featured',
            'tags', 'usage_count', 'average_rating', 'rating_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class VirtualSceneDetailSerializer(serializers.ModelSerializer):
    """虚拟场景详情序列化器（包含完整路径数据）"""
    
    class Meta:
        model = VirtualScene
        fields = '__all__'
        read_only_fields = ['id', 'created_at', 'updated_at']


class VirtualSceneListSerializer(serializers.ModelSerializer):
    """虚拟场景列表序列化器（精简版）"""
    
    scene_type_display = serializers.CharField(source='get_scene_type_display', read_only=True)
    difficulty_display = serializers.CharField(source='get_difficulty_display', read_only=True)
    
    class Meta:
        model = VirtualScene
        fields = [
            'id', 'scene_id', 'name', 'scene_type', 'scene_type_display',
            'difficulty', 'difficulty_display',
            'short_description', 'location',
            'total_distance_km', 'elevation_gain_meters',
            'thumbnail_url', 'is_featured',
            'average_rating', 'rating_count', 'usage_count'
        ]


class ImmersiveTrainingSessionSerializer(serializers.ModelSerializer):
    """沉浸式训练会话序列化器"""
    
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    device_type_display = serializers.CharField(source='get_device_type_display', read_only=True)
    
    member_number = serializers.CharField(source='member.member_number', read_only=True)
    scene_name = serializers.CharField(source='virtual_scene.name', read_only=True)
    avatar_name = serializers.CharField(source='avatar_profile.avatar_name', read_only=True)
    
    class Meta:
        model = ImmersiveTrainingSession
        fields = [
            'id', 'member', 'member_number',
            'virtual_scene', 'scene_name',
            'avatar_profile', 'avatar_name',
            'status', 'status_display',
            'device_type', 'device_type_display',
            'session_code',
            'started_at', 'completed_at',
            'actual_duration_seconds', 'active_duration_seconds',
            'distance_traveled_meters', 'progress_percent',
            'elevation_gained_meters', 'elevation_lost_meters',
            'calories_burned', 'average_speed_kmh', 'max_speed_kmh',
            'average_pose_score', 'average_symmetry_score',
            'landmarks_visited', 'achievements_earned',
            'rating', 'feedback',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'session_code', 'created_at', 'updated_at']


class ImmersiveTrainingSessionCreateSerializer(serializers.ModelSerializer):
    """创建沉浸式训练会话序列化器"""
    
    class Meta:
        model = ImmersiveTrainingSession
        fields = [
            'virtual_scene', 'avatar_profile', 'device_type'
        ]


class AvatarAchievementSerializer(serializers.ModelSerializer):
    """数字分身成就序列化器"""
    
    achievement_type_display = serializers.CharField(source='get_achievement_type_display', read_only=True)
    rarity_display = serializers.CharField(source='get_rarity_display', read_only=True)
    
    class Meta:
        model = AvatarAchievement
        fields = [
            'id', 'achievement_id', 'name', 'description',
            'achievement_type', 'achievement_type_display',
            'rarity', 'rarity_display',
            'requirement_type', 'requirement_value', 'requirement_unit',
            'icon_url', 'banner_color',
            'points_reward', 'xp_reward',
            'virtual_scene', 'is_active',
            'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class MemberAchievementSerializer(serializers.ModelSerializer):
    """会员成就序列化器"""
    
    achievement_name = serializers.CharField(source='achievement.name', read_only=True)
    achievement_description = serializers.CharField(source='achievement.description', read_only=True)
    achievement_rarity = serializers.CharField(source='achievement.rarity', read_only=True)
    achievement_banner_color = serializers.CharField(source='achievement.banner_color', read_only=True)
    achievement_icon_url = serializers.URLField(source='achievement.icon_url', read_only=True)
    
    class Meta:
        model = MemberAchievement
        fields = [
            'id', 'member', 'achievement',
            'achievement_name', 'achievement_description',
            'achievement_rarity', 'achievement_banner_color', 'achievement_icon_url',
            'immersive_session', 'earned_at',
            'progress_value', 'is_new'
        ]
        read_only_fields = ['id', 'earned_at']


class XRDeviceSerializer(serializers.ModelSerializer):
    """XR设备序列化器"""
    
    device_category_display = serializers.CharField(source='get_device_category_display', read_only=True)
    
    class Meta:
        model = XRDevice
        fields = [
            'id', 'member', 'device_name', 'device_model',
            'device_category', 'device_category_display',
            'is_registered', 'is_active',
            'last_used_at', 'usage_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class MotionDataRequestSerializer(serializers.Serializer):
    """运动数据请求序列化器"""
    
    angle_data = serializers.JSONField(help_text='关节角度数据')
    symmetry_data = serializers.JSONField(required=False, help_text='对称性数据')
    pose_score = serializers.IntegerField(min_value=0, max_value=100, help_text='姿态评分')
    exercise_type = serializers.CharField(required=False, help_text='动作类型')
    previous_position = serializers.ListField(
        child=serializers.FloatField(),
        required=False,
        help_text='上一帧位置 [x, y, z]'
    )


class SceneProgressResponseSerializer(serializers.Serializer):
    """场景进度响应序列化器"""
    
    progress_percent = serializers.FloatField()
    current_landmark = serializers.CharField(allow_null=True)
    next_landmark = serializers.CharField(allow_null=True)
    distance_traveled_meters = serializers.FloatField()
    distance_remaining_meters = serializers.FloatField()
    current_elevation_meters = serializers.FloatField()
    total_distance_km = serializers.FloatField()
    elevation_gain_meters = serializers.FloatField()


class PresetSceneListSerializer(serializers.Serializer):
    """预设场景列表序列化器"""
    
    scene_id = serializers.CharField()
    name = serializers.CharField()
    scene_type = serializers.CharField()
    total_distance_km = serializers.FloatField()
    elevation_gain_meters = serializers.FloatField()
    description = serializers.CharField()
