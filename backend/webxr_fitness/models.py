"""
WebXR 健身数据模型

存储：
1. 数字分身配置
2. 虚拟场景定义
3. 沉浸式训练记录
4. 成就系统
"""

from typing import List, Dict
from django.db import models
from django.conf import settings
from django.utils import timezone
import uuid
import json


class AvatarProfile(models.Model):
    """
    数字分身配置
    
    会员的虚拟角色配置
    """
    
    BODY_TYPE_CHOICES = [
        ('slim', '纤细'),
        ('average', '匀称'),
        ('athletic', '健壮'),
        ('muscular', '肌肉型'),
    ]
    
    GENDER_CHOICES = [
        ('male', '男性'),
        ('female', '女性'),
        ('neutral', '中性'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    member = models.OneToOneField(
        'members.Member', 
        on_delete=models.CASCADE, 
        related_name='avatar_profile',
        verbose_name='关联会员'
    )
    
    avatar_name = models.CharField(max_length=50, blank=True, null=True, verbose_name='分身名称')
    
    gender = models.CharField(max_length=20, choices=GENDER_CHOICES, default='neutral', verbose_name='性别')
    body_type = models.CharField(max_length=20, choices=BODY_TYPE_CHOICES, default='average', verbose_name='体型')
    
    skin_color = models.CharField(max_length=20, default='#E8BEAC', verbose_name='肤色（Hex）')
    hair_color = models.CharField(max_length=20, default='#2C1810', verbose_name='发色（Hex）')
    eye_color = models.CharField(max_length=20, default='#4A4A4A', verbose_name='瞳色（Hex）')
    
    height_cm = models.IntegerField(default=170, verbose_name='身高（厘米）')
    
    outfit_style = models.CharField(max_length=50, default='sporty', verbose_name='服装风格')
    outfit_color_primary = models.CharField(max_length=20, default='#2563EB', verbose_name='主色')
    outfit_color_secondary = models.CharField(max_length=20, default='#FFFFFF', verbose_name='辅色')
    
    customizations = models.JSONField(blank=True, null=True, verbose_name='自定义配置（JSON）')
    
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        db_table = 'webxr_avatar_profiles'
        verbose_name = '数字分身配置'
        verbose_name_plural = '数字分身配置'
    
    def __str__(self):
        return f'{self.member.member_number if self.member else "N/A"} - {self.avatar_name or "未命名"}'


class VirtualScene(models.Model):
    """
    虚拟场景定义
    
    定义沉浸式训练场景，如长春净月潭
    """
    
    SCENE_TYPE_CHOICES = [
        ('nature_trail', '自然步道'),
        ('city_run', '城市跑步'),
        ('mountain_climb', '登山'),
        ('beach_walk', '海滩漫步'),
        ('forest_trail', '森林小径'),
        ('desert_crossing', '沙漠穿越'),
        ('space_station', '太空站'),
        ('underwater', '水下世界'),
        ('custom', '自定义'),
    ]
    
    DIFFICULTY_CHOICES = [
        ('easy', '简单'),
        ('medium', '中等'),
        ('hard', '困难'),
        ('extreme', '极限'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    scene_id = models.CharField(max_length=100, unique=True, verbose_name='场景标识')
    name = models.CharField(max_length=100, verbose_name='场景名称')
    name_en = models.CharField(max_length=100, blank=True, null=True, verbose_name='英文名称')
    
    scene_type = models.CharField(max_length=50, choices=SCENE_TYPE_CHOICES, default='nature_trail', verbose_name='场景类型')
    difficulty = models.CharField(max_length=20, choices=DIFFICULTY_CHOICES, default='medium', verbose_name='难度等级')
    
    description = models.TextField(verbose_name='场景描述')
    short_description = models.CharField(max_length=200, blank=True, null=True, verbose_name='简短描述')
    
    location = models.CharField(max_length=100, blank=True, null=True, verbose_name='地理位置（如：长春净月潭）')
    
    total_distance_km = models.FloatField(default=5.0, verbose_name='总距离（公里）')
    elevation_gain_meters = models.IntegerField(default=0, verbose_name='累计爬升（米）')
    elevation_loss_meters = models.IntegerField(default=0, verbose_name='累计下降（米）')
    
    estimated_duration_minutes = models.IntegerField(default=30, verbose_name='预计时长（分钟）')
    
    path_data = models.JSONField(verbose_name='路径数据（JSON）')
    environment_settings = models.JSONField(blank=True, null=True, verbose_name='环境设置（JSON）')
    landmarks = models.JSONField(blank=True, null=True, verbose_name='地标点（JSON）')
    
    thumbnail_url = models.URLField(blank=True, null=True, verbose_name='缩略图URL')
    preview_image_url = models.URLField(blank=True, null=True, verbose_name='预览图URL')
    
    is_preset = models.BooleanField(default=False, verbose_name='是否预设场景')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    is_featured = models.BooleanField(default=False, verbose_name='是否推荐')
    
    tags = models.JSONField(blank=True, null=True, verbose_name='标签（JSON数组）')
    
    usage_count = models.IntegerField(default=0, verbose_name='使用次数')
    average_rating = models.FloatField(default=0.0, verbose_name='平均评分')
    rating_count = models.IntegerField(default=0, verbose_name='评分次数')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        db_table = 'webxr_virtual_scenes'
        verbose_name = '虚拟场景'
        verbose_name_plural = '虚拟场景'
        ordering = ['-is_featured', '-usage_count']
    
    def __str__(self):
        return f'{self.name} ({self.scene_id})'
    
    def get_path_points(self) -> List[Dict]:
        """获取路径点列表"""
        if isinstance(self.path_data, str):
            try:
                return json.loads(self.path_data)
            except:
                return []
        return self.path_data or []


class ImmersiveTrainingSession(models.Model):
    """
    沉浸式训练会话记录
    
    记录会员在虚拟场景中的训练情况
    """
    
    STATUS_CHOICES = [
        ('pending', '待开始'),
        ('active', '进行中'),
        ('paused', '已暂停'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]
    
    DEVICE_TYPE_CHOICES = [
        ('vr_headset', 'VR头显'),
        ('ar_mobile', 'AR手机'),
        ('desktop_3d', '桌面3D'),
        ('mobile_3d', '移动3D'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    member = models.ForeignKey(
        'members.Member', 
        on_delete=models.CASCADE, 
        related_name='immersive_sessions',
        verbose_name='会员'
    )
    
    virtual_scene = models.ForeignKey(
        VirtualScene, 
        on_delete=models.SET_NULL, 
        blank=True, null=True,
        related_name='training_sessions',
        verbose_name='虚拟场景'
    )
    
    avatar_profile = models.ForeignKey(
        AvatarProfile, 
        on_delete=models.SET_NULL, 
        blank=True, null=True,
        related_name='training_sessions',
        verbose_name='数字分身'
    )
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    device_type = models.CharField(max_length=30, choices=DEVICE_TYPE_CHOICES, default='desktop_3d', verbose_name='设备类型')
    
    session_code = models.CharField(max_length=30, unique=True, verbose_name='会话编号')
    
    started_at = models.DateTimeField(blank=True, null=True, verbose_name='开始时间')
    completed_at = models.DateTimeField(blank=True, null=True, verbose_name='完成时间')
    
    actual_duration_seconds = models.IntegerField(blank=True, null=True, verbose_name='实际时长（秒）')
    active_duration_seconds = models.IntegerField(blank=True, null=True, verbose_name='活跃时长（秒）')
    
    distance_traveled_meters = models.FloatField(default=0.0, verbose_name='行进距离（米）')
    progress_percent = models.FloatField(default=0.0, verbose_name='完成进度（%）')
    
    elevation_gained_meters = models.FloatField(default=0.0, verbose_name='累计爬升（米）')
    elevation_lost_meters = models.FloatField(default=0.0, verbose_name='累计下降（米）')
    
    calories_burned = models.FloatField(default=0.0, verbose_name='消耗卡路里')
    average_speed_kmh = models.FloatField(default=0.0, verbose_name='平均速度（km/h）')
    max_speed_kmh = models.FloatField(default=0.0, verbose_name='最高速度（km/h）')
    
    average_pose_score = models.IntegerField(blank=True, null=True, verbose_name='平均姿态评分')
    average_symmetry_score = models.FloatField(blank=True, null=True, verbose_name='平均对称性评分')
    
    landmarks_visited = models.JSONField(blank=True, null=True, verbose_name='已访问地标（JSON）')
    achievements_earned = models.JSONField(blank=True, null=True, verbose_name='获得成就（JSON）')
    
    motion_snapshots = models.JSONField(blank=True, null=True, verbose_name='运动快照（JSON，仅脱敏数据）')
    
    rating = models.IntegerField(blank=True, null=True, verbose_name='评分（1-5）')
    feedback = models.TextField(blank=True, null=True, verbose_name='反馈')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        db_table = 'webxr_immersive_sessions'
        verbose_name = '沉浸式训练会话'
        verbose_name_plural = '沉浸式训练会话'
        ordering = ['-created_at']
    
    def __str__(self):
        return f'{self.session_code} - {self.member.member_number if self.member else "N/A"}'
    
    def save(self, *args, **kwargs):
        if not self.session_code:
            today = timezone.now().strftime('%Y%m%d')
            count = ImmersiveTrainingSession.objects.filter(
                created_at__date=timezone.now().date()
            ).count()
            self.session_code = f'XR{today}{count + 1:04d}'
        super().save(*args, **kwargs)


class AvatarAchievement(models.Model):
    """
    数字分身成就系统
    
    会员在虚拟场景中可获得的成就
    """
    
    ACHIEVEMENT_TYPE_CHOICES = [
        ('distance', '距离成就'),
        ('speed', '速度成就'),
        ('consistency', '坚持成就'),
        ('exploration', '探索成就'),
        ('performance', '表现成就'),
        ('special', '特殊成就'),
    ]
    
    RARITY_CHOICES = [
        ('common', '普通'),
        ('uncommon', '稀有'),
        ('rare', '珍贵'),
        ('epic', '史诗'),
        ('legendary', '传说'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    achievement_id = models.CharField(max_length=100, unique=True, verbose_name='成就标识')
    name = models.CharField(max_length=100, verbose_name='成就名称')
    description = models.TextField(verbose_name='成就描述')
    
    achievement_type = models.CharField(max_length=30, choices=ACHIEVEMENT_TYPE_CHOICES, verbose_name='成就类型')
    rarity = models.CharField(max_length=20, choices=RARITY_CHOICES, default='common', verbose_name='稀有度')
    
    requirement_type = models.CharField(max_length=50, verbose_name='要求类型')
    requirement_value = models.FloatField(verbose_name='要求数值')
    requirement_unit = models.CharField(max_length=20, blank=True, null=True, verbose_name='单位')
    
    icon_url = models.URLField(blank=True, null=True, verbose_name='图标URL')
    banner_color = models.CharField(max_length=20, default='#F59E0B', verbose_name='横幅颜色')
    
    points_reward = models.IntegerField(default=10, verbose_name='奖励积分')
    xp_reward = models.IntegerField(default=50, verbose_name='经验值奖励')
    
    virtual_scene = models.ForeignKey(
        VirtualScene, 
        on_delete=models.SET_NULL, 
        blank=True, null=True,
        related_name='achievements',
        verbose_name='关联场景（可选）'
    )
    
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        db_table = 'webxr_avatar_achievements'
        verbose_name = '数字分身成就'
        verbose_name_plural = '数字分身成就'
        ordering = ['achievement_type', 'rarity']
    
    def __str__(self):
        return f'{self.name} ({self.get_rarity_display()})'


class MemberAchievement(models.Model):
    """
    会员获得的成就
    """
    
    member = models.ForeignKey(
        'members.Member', 
        on_delete=models.CASCADE, 
        related_name='earned_achievements',
        verbose_name='会员'
    )
    
    achievement = models.ForeignKey(
        AvatarAchievement, 
        on_delete=models.CASCADE, 
        related_name='member_achievements',
        verbose_name='成就'
    )
    
    immersive_session = models.ForeignKey(
        ImmersiveTrainingSession, 
        on_delete=models.SET_NULL, 
        blank=True, null=True,
        related_name='achievements',
        verbose_name='获得时的训练会话'
    )
    
    earned_at = models.DateTimeField(auto_now_add=True, verbose_name='获得时间')
    progress_value = models.FloatField(default=0.0, verbose_name='进度值')
    
    is_new = models.BooleanField(default=True, verbose_name='是否新获得（未查看）')
    
    class Meta:
        db_table = 'webxr_member_achievements'
        verbose_name = '会员成就'
        verbose_name_plural = '会员成就'
        unique_together = ['member', 'achievement']
        ordering = ['-earned_at']
    
    def __str__(self):
        return f'{self.member.member_number} - {self.achievement.name}'


class XRDevice(models.Model):
    """
    XR设备管理
    
    记录会员使用的VR/AR设备
    """
    
    DEVICE_CATEGORY_CHOICES = [
        ('vr', '虚拟现实（VR）'),
        ('ar', '增强现实（AR）'),
        ('mr', '混合现实（MR）'),
    ]
    
    member = models.ForeignKey(
        'members.Member', 
        on_delete=models.CASCADE, 
        related_name='xr_devices',
        verbose_name='会员'
    )
    
    device_name = models.CharField(max_length=100, verbose_name='设备名称')
    device_model = models.CharField(max_length=100, blank=True, null=True, verbose_name='设备型号')
    device_category = models.CharField(max_length=20, choices=DEVICE_CATEGORY_CHOICES, default='vr', verbose_name='设备类别')
    
    is_registered = models.BooleanField(default=True, verbose_name='是否已注册')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    
    last_used_at = models.DateTimeField(blank=True, null=True, verbose_name='最后使用时间')
    usage_count = models.IntegerField(default=0, verbose_name='使用次数')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        db_table = 'webxr_devices'
        verbose_name = 'XR设备'
        verbose_name_plural = 'XR设备'
        ordering = ['-last_used_at']
    
    def __str__(self):
        return f'{self.device_name} ({self.get_device_category_display()})'
