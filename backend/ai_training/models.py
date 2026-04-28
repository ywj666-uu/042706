from django.db import models
from django.conf import settings
from django.utils import timezone


class Exercise(models.Model):
    CATEGORY_CHOICES = [
        ('strength', '力量训练'),
        ('cardio', '有氧运动'),
        ('flexibility', '柔韧性'),
        ('core', '核心训练'),
        ('compound', '复合动作'),
        ('balance', '平衡训练'),
        ('coordination', '协调性'),
    ]

    DIFFICULTY_CHOICES = [
        ('beginner', '初级'),
        ('intermediate', '中级'),
        ('advanced', '高级'),
        ('professional', '专业'),
    ]

    name = models.CharField(max_length=100, verbose_name='动作名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='动作代码')
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='strength', verbose_name='分类')
    difficulty = models.CharField(max_length=20, choices=DIFFICULTY_CHOICES, default='beginner', verbose_name='难度等级')
    description = models.TextField(blank=True, null=True, verbose_name='动作描述')
    instructions = models.TextField(blank=True, null=True, verbose_name='动作要领')
    precautions = models.TextField(blank=True, null=True, verbose_name='注意事项')
    
    target_duration = models.IntegerField(default=60, verbose_name='目标时长(秒)')
    target_sets = models.IntegerField(default=3, verbose_name='目标组数')
    target_reps = models.IntegerField(default=12, verbose_name='目标次数/组')
    rest_between_sets = models.IntegerField(default=60, verbose_name='组间休息(秒)')
    
    calories_per_minute = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name='每分钟消耗卡路里')
    equipment_required = models.CharField(max_length=255, blank=True, null=True, verbose_name='所需器材')
    
    image = models.ImageField(upload_to='exercises/', blank=True, null=True, verbose_name='动作图片')
    video_url = models.URLField(blank=True, null=True, verbose_name='示范视频链接')
    
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'ai_exercises'
        verbose_name = '训练动作'
        verbose_name_plural = '训练动作'
        ordering = ['code', 'name']

    def __str__(self):
        return f'{self.name} ({self.code})'


class KeypointStandard(models.Model):
    KEYPOINT_CHOICES = [
        ('nose', '鼻子'),
        ('left_eye_inner', '左眼内侧'),
        ('left_eye', '左眼'),
        ('left_eye_outer', '左眼外侧'),
        ('right_eye_inner', '右眼内侧'),
        ('right_eye', '右眼'),
        ('right_eye_outer', '右眼外侧'),
        ('left_ear', '左耳'),
        ('right_ear', '右耳'),
        ('mouth_left', '嘴角左'),
        ('mouth_right', '嘴角右'),
        ('left_shoulder', '左肩'),
        ('right_shoulder', '右肩'),
        ('left_elbow', '左肘'),
        ('right_elbow', '右肘'),
        ('left_wrist', '左腕'),
        ('right_wrist', '右腕'),
        ('left_pinky', '左手小拇指'),
        ('right_pinky', '右手小拇指'),
        ('left_index', '左手食指'),
        ('right_index', '右手食指'),
        ('left_thumb', '左手大拇指'),
        ('right_thumb', '右手大拇指'),
        ('left_hip', '左髋'),
        ('right_hip', '右髋'),
        ('left_knee', '左膝'),
        ('right_knee', '右膝'),
        ('left_ankle', '左踝'),
        ('right_ankle', '右踝'),
        ('left_heel', '左脚跟'),
        ('right_heel', '右脚跟'),
        ('left_foot_index', '左脚尖'),
        ('right_foot_index', '右脚尖'),
    ]

    exercise = models.ForeignKey(Exercise, on_delete=models.CASCADE, related_name='keypoint_standards', verbose_name='关联动作')
    keypoint_name = models.CharField(max_length=50, choices=KEYPOINT_CHOICES, verbose_name='关键点名称')
    keypoint_code = models.CharField(max_length=50, verbose_name='关键点代码')
    
    min_angle = models.IntegerField(verbose_name='最小角度(度)')
    max_angle = models.IntegerField(verbose_name='最大角度(度)')
    tolerance = models.IntegerField(default=10, verbose_name='允许误差(度)')
    
    reference_side = models.CharField(max_length=10, choices=[('left', '左侧'), ('right', '右侧'), ('both', '双侧')], default='both', verbose_name='参考侧')
    symmetry_check = models.BooleanField(default=True, verbose_name='对称性检查')
    symmetry_tolerance = models.IntegerField(default=10, verbose_name='对称性误差(度)')
    
    weight = models.IntegerField(default=1, verbose_name='权重系数')
    is_critical = models.BooleanField(default=False, verbose_name='是否关键点')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'ai_keypoint_standards'
        verbose_name = '关键点标准'
        verbose_name_plural = '关键点标准'
        ordering = ['exercise', 'id']
        unique_together = ['exercise', 'keypoint_name', 'reference_side']

    def __str__(self):
        return f'{self.exercise.name} - {self.keypoint_name}'


class FeedbackMessage(models.Model):
    FEEDBACK_TYPE_CHOICES = [
        ('positive', '正面反馈'),
        ('corrective', '纠正反馈'),
        ('warning', '警告反馈'),
        ('encouragement', '鼓励反馈'),
        ('info', '信息提示'),
    ]

    PRIORITY_CHOICES = [
        (1, '低'),
        (2, '中'),
        (3, '高'),
        (4, '紧急'),
    ]

    exercise = models.ForeignKey(Exercise, on_delete=models.CASCADE, related_name='feedback_messages', verbose_name='关联动作')
    feedback_type = models.CharField(max_length=20, choices=FEEDBACK_TYPE_CHOICES, default='corrective', verbose_name='反馈类型')
    priority = models.IntegerField(choices=PRIORITY_CHOICES, default=2, verbose_name='优先级')
    
    message = models.CharField(max_length=255, verbose_name='语音消息内容')
    message_zh = models.CharField(max_length=255, verbose_name='中文消息')
    short_message = models.CharField(max_length=100, blank=True, null=True, verbose_name='简短提示')
    
    trigger_condition = models.CharField(max_length=255, blank=True, null=True, verbose_name='触发条件描述')
    trigger_keypoint = models.CharField(max_length=50, blank=True, null=True, verbose_name='触发关键点')
    trigger_angle_min = models.IntegerField(blank=True, null=True, verbose_name='触发角度最小值')
    trigger_angle_max = models.IntegerField(blank=True, null=True, verbose_name='触发角度最大值')
    
    repeat_count = models.IntegerField(default=1, verbose_name='可重复次数')
    cooldown_seconds = models.IntegerField(default=5, verbose_name='冷却时间(秒)')
    
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'ai_feedback_messages'
        verbose_name = '反馈消息'
        verbose_name_plural = '反馈消息'
        ordering = ['exercise', '-priority']

    def __str__(self):
        return f'{self.exercise.name} - {self.feedback_type}: {self.short_message}'


class UserConsent(models.Model):
    CONSENT_TYPE_CHOICES = [
        ('realtime_training', '实时训练（仅内存处理）'),
        ('performance_analysis', '运动表现分析'),
        ('medical_archive', '医疗级康复分析存档'),
        ('research', '研究用途'),
        ('marketing', '营销推广（需单独授权）'),
    ]

    DATA_RETENTION_CHOICES = [
        ('immediate', '实时处理后立即删除'),
        ('session_end', '会话结束后删除'),
        ('7_days', '7天后删除'),
        ('30_days', '30天后删除'),
        ('1_year', '1年后删除'),
        ('permanent', '永久存档（需特殊授权）'),
    ]

    member = models.ForeignKey('members.Member', on_delete=models.CASCADE, related_name='ai_consents', verbose_name='会员')
    consent_type = models.CharField(max_length=50, choices=CONSENT_TYPE_CHOICES, verbose_name='授权类型')
    data_retention_policy = models.CharField(max_length=20, choices=DATA_RETENTION_CHOICES, default='session_end', verbose_name='数据保留策略')
    
    consent_signed = models.BooleanField(default=False, verbose_name='是否已签署授权')
    consent_signed_at = models.DateTimeField(blank=True, null=True, verbose_name='授权签署时间')
    consent_expires_at = models.DateTimeField(blank=True, null=True, verbose_name='授权过期时间')
    
    signed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='consent_signed_by', verbose_name='见证人（教练/员工）')
    
    consent_document_reference = models.CharField(max_length=255, blank=True, null=True, verbose_name='授权文档引用（如PDF存储位置）')
    consent_document_hash = models.CharField(max_length=64, blank=True, null=True, verbose_name='授权文档哈希值（SHA256）')
    
    data_usage_purpose = models.TextField(blank=True, null=True, verbose_name='数据使用目的说明')
    additional_notes = models.TextField(blank=True, null=True, verbose_name='附加说明')
    
    is_active = models.BooleanField(default=True, verbose_name='授权是否有效')
    revoked_at = models.DateTimeField(blank=True, null=True, verbose_name='撤销时间')
    revoked_reason = models.TextField(blank=True, null=True, verbose_name='撤销原因')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'ai_user_consents'
        verbose_name = '用户授权记录'
        verbose_name_plural = '用户授权记录'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.member.member_number if self.member else "N/A"} - {self.get_consent_type_display()}'

    def revoke(self, reason='用户主动撤销'):
        self.is_active = False
        self.revoked_at = timezone.now()
        self.revoked_reason = reason
        self.save()

    def is_valid(self):
        if not self.consent_signed or not self.is_active:
            return False
        if self.revoked_at:
            return False
        if self.consent_expires_at and self.consent_expires_at < timezone.now():
            return False
        return True


class TrainingSession(models.Model):
    STATUS_CHOICES = [
        ('pending', '待开始'),
        ('in_progress', '进行中'),
        ('paused', '已暂停'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    session_code = models.CharField(max_length=30, unique=True, verbose_name='训练会话编号')
    
    member = models.ForeignKey('members.Member', on_delete=models.SET_NULL, blank=True, null=True, related_name='ai_training_sessions', verbose_name='会员')
    coach = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='ai_coached_sessions', verbose_name='教练')
    exercise = models.ForeignKey(Exercise, on_delete=models.PROTECT, related_name='training_sessions', verbose_name='训练动作')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    
    scheduled_start = models.DateTimeField(blank=True, null=True, verbose_name='计划开始时间')
    actual_start = models.DateTimeField(blank=True, null=True, verbose_name='实际开始时间')
    actual_end = models.DateTimeField(blank=True, null=True, verbose_name='实际结束时间')
    
    target_sets = models.IntegerField(default=3, verbose_name='目标组数')
    completed_sets = models.IntegerField(default=0, verbose_name='完成组数')
    target_reps_per_set = models.IntegerField(default=12, verbose_name='每组目标次数')
    
    actual_duration_seconds = models.IntegerField(blank=True, null=True, verbose_name='实际时长(秒)')
    estimated_calories = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True, verbose_name='估算消耗卡路里')
    
    overall_score = models.IntegerField(blank=True, null=True, verbose_name='整体评分(0-100)')
    posture_score = models.IntegerField(blank=True, null=True, verbose_name='姿态评分(0-100)')
    rhythm_score = models.IntegerField(blank=True, null=True, verbose_name='节奏评分(0-100)')
    stability_score = models.IntegerField(blank=True, null=True, verbose_name='稳定性评分(0-100)')
    symmetry_score = models.IntegerField(blank=True, null=True, verbose_name='对称性评分(0-100)')
    
    feedback_count = models.IntegerField(default=0, verbose_name='反馈次数')
    warning_count = models.IntegerField(default=0, verbose_name='警告次数')
    
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    coach_feedback = models.TextField(blank=True, null=True, verbose_name='教练评语')
    
    is_archived = models.BooleanField(default=False, verbose_name='是否归档')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'ai_training_sessions'
        verbose_name = '训练会话'
        verbose_name_plural = '训练会话'
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.session_code:
            today = timezone.now().strftime('%Y%m%d')
            count = TrainingSession.objects.filter(created_at__date=timezone.now().date()).count()
            self.session_code = f'TS{today}{count + 1:04d}'
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.session_code} - {self.exercise.name}'


class PoseAnalysis(models.Model):
    STATUS_CHOICES = [
        ('pending', '待分析'),
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('failed', '分析失败'),
    ]

    training_session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name='pose_analyses', verbose_name='训练会话')
    frame_number = models.IntegerField(verbose_name='帧序号')
    timestamp = models.DateTimeField(auto_now_add=True, verbose_name='时间戳')
    relative_time_seconds = models.DecimalField(max_digits=8, decimal_places=3, verbose_name='相对时间(秒)')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='分析状态')
    
    pose_score = models.IntegerField(blank=True, null=True, verbose_name='姿态评分(0-100)')
    confidence_score = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, verbose_name='置信度')
    
    has_issues = models.BooleanField(default=False, verbose_name='是否存在问题')
    
    left_shoulder_angle = models.IntegerField(blank=True, null=True, verbose_name='左肩角度(度)')
    right_shoulder_angle = models.IntegerField(blank=True, null=True, verbose_name='右肩角度(度)')
    left_elbow_angle = models.IntegerField(blank=True, null=True, verbose_name='左肘角度(度)')
    right_elbow_angle = models.IntegerField(blank=True, null=True, verbose_name='右肘角度(度)')
    left_hip_angle = models.IntegerField(blank=True, null=True, verbose_name='左髋角度(度)')
    right_hip_angle = models.IntegerField(blank=True, null=True, verbose_name='右髋角度(度)')
    left_knee_angle = models.IntegerField(blank=True, null=True, verbose_name='左膝角度(度)')
    right_knee_angle = models.IntegerField(blank=True, null=True, verbose_name='右膝角度(度)')
    left_ankle_angle = models.IntegerField(blank=True, null=True, verbose_name='左踝角度(度)')
    right_ankle_angle = models.IntegerField(blank=True, null=True, verbose_name='右踝角度(度)')
    
    torso_bend_angle = models.IntegerField(blank=True, null=True, verbose_name='躯干弯曲角度(度)')
    head_tilt_angle = models.IntegerField(blank=True, null=True, verbose_name='头部倾斜角度(度)')
    
    shoulder_symmetry = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, verbose_name='肩部对称性(%)')
    hip_symmetry = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, verbose_name='髋部对称性(%)')
    knee_symmetry = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, verbose_name='膝部对称性(%)')
    
    processed_at = models.DateTimeField(blank=True, null=True, verbose_name='处理时间')
    processing_duration_ms = models.IntegerField(blank=True, null=True, verbose_name='处理耗时(毫秒)')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'ai_pose_analyses'
        verbose_name = '姿态分析记录'
        verbose_name_plural = '姿态分析记录'
        ordering = ['training_session', 'frame_number']
        unique_together = ['training_session', 'frame_number']

    def __str__(self):
        return f'{self.training_session.session_code} - Frame {self.frame_number}'


class FeedbackLog(models.Model):
    FEEDBACK_TYPE_CHOICES = [
        ('positive', '正面反馈'),
        ('corrective', '纠正反馈'),
        ('warning', '警告反馈'),
        ('encouragement', '鼓励反馈'),
        ('info', '信息提示'),
    ]

    training_session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name='feedback_logs', verbose_name='训练会话')
    pose_analysis = models.ForeignKey(PoseAnalysis, on_delete=models.SET_NULL, blank=True, null=True, related_name='feedbacks', verbose_name='关联姿态分析')
    feedback_message = models.ForeignKey(FeedbackMessage, on_delete=models.SET_NULL, blank=True, null=True, related_name='usage_logs', verbose_name='关联反馈消息')
    
    feedback_type = models.CharField(max_length=20, choices=FEEDBACK_TYPE_CHOICES, default='corrective', verbose_name='反馈类型')
    
    message = models.CharField(max_length=255, verbose_name='消息内容')
    short_message = models.CharField(max_length=100, blank=True, null=True, verbose_name='简短提示')
    
    trigger_keypoint = models.CharField(max_length=50, blank=True, null=True, verbose_name='触发关键点')
    current_angle = models.IntegerField(blank=True, null=True, verbose_name='当前角度')
    target_angle_range = models.CharField(max_length=30, blank=True, null=True, verbose_name='目标角度范围')
    
    was_played = models.BooleanField(default=True, verbose_name='是否已播放')
    play_timestamp = models.DateTimeField(blank=True, null=True, verbose_name='播放时间')
    
    user_dismissed = models.BooleanField(default=False, verbose_name='用户是否确认')
    dismissed_at = models.DateTimeField(blank=True, null=True, verbose_name='确认时间')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'ai_feedback_logs'
        verbose_name = '反馈日志'
        verbose_name_plural = '反馈日志'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.training_session.session_code} - {self.short_message}'


class RealtimeSession(models.Model):
    STATUS_CHOICES = [
        ('connecting', '连接中'),
        ('connected', '已连接'),
        ('streaming', '视频流中'),
        ('analyzing', '分析中'),
        ('disconnected', '已断开'),
        ('error', '错误'),
    ]

    session_code = models.CharField(max_length=30, unique=True, verbose_name='实时会话编号')
    training_session = models.OneToOneField(TrainingSession, on_delete=models.SET_NULL, blank=True, null=True, related_name='realtime_session', verbose_name='关联训练会话')
    
    member = models.ForeignKey('members.Member', on_delete=models.SET_NULL, blank=True, null=True, related_name='realtime_sessions', verbose_name='会员')
    coach = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='supervised_realtime_sessions', verbose_name='监督教练')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='connecting', verbose_name='状态')
    
    device_id = models.CharField(max_length=100, blank=True, null=True, verbose_name='设备ID')
    camera_type = models.CharField(max_length=30, blank=True, null=True, verbose_name='摄像头类型')
    resolution = models.CharField(max_length=30, blank=True, null=True, verbose_name='分辨率')
    fps = models.IntegerField(blank=True, null=True, verbose_name='帧率')
    
    voice_enabled = models.BooleanField(default=True, verbose_name='是否启用语音')
    voice_volume = models.IntegerField(default=80, verbose_name='语音音量(0-100)')
    feedback_frequency = models.CharField(max_length=20, default='normal', verbose_name='反馈频率')
    
    started_at = models.DateTimeField(blank=True, null=True, verbose_name='开始时间')
    ended_at = models.DateTimeField(blank=True, null=True, verbose_name='结束时间')
    total_duration_seconds = models.IntegerField(blank=True, null=True, verbose_name='总时长(秒)')
    
    frames_received = models.IntegerField(default=0, verbose_name='接收帧数')
    frames_analyzed = models.IntegerField(default=0, verbose_name='分析帧数')
    frames_dropped = models.IntegerField(default=0, verbose_name='丢弃帧数')
    
    error_message = models.TextField(blank=True, null=True, verbose_name='错误信息')
    last_heartbeat = models.DateTimeField(blank=True, null=True, verbose_name='最后心跳时间')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'ai_realtime_sessions'
        verbose_name = '实时训练会话'
        verbose_name_plural = '实时训练会话'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.session_code} - {self.get_status_display()}'


class ArchivedBiometricData(models.Model):
    ARCHIVE_STATUS_CHOICES = [
        ('pending_encryption', '待加密'),
        ('encrypting', '加密中'),
        ('archived', '已归档'),
        ('pending_deletion', '待删除'),
        ('deleted', '已删除'),
    ]

    STORAGE_TYPE_CHOICES = [
        ('local_encrypted', '本地加密存储'),
        ('cloud_encrypted', '云端加密存储'),
        ('cold_storage', '冷存储'),
    ]

    session_code = models.CharField(max_length=30, verbose_name='会话编号')
    training_session = models.ForeignKey(TrainingSession, on_delete=models.SET_NULL, blank=True, null=True, related_name='archived_data', verbose_name='关联训练会话')
    member = models.ForeignKey('members.Member', on_delete=models.SET_NULL, blank=True, null=True, related_name='archived_biometric_data', verbose_name='会员')
    
    consent = models.ForeignKey(UserConsent, on_delete=models.PROTECT, related_name='archived_data', verbose_name='关联授权记录')
    
    archive_status = models.CharField(max_length=30, choices=ARCHIVE_STATUS_CHOICES, default='pending_encryption', verbose_name='归档状态')
    storage_type = models.CharField(max_length=30, choices=STORAGE_TYPE_CHOICES, default='local_encrypted', verbose_name='存储类型')
    
    storage_location = models.CharField(max_length=500, verbose_name='存储位置（加密引用，非直接路径）')
    encryption_key_reference = models.CharField(max_length=255, blank=True, null=True, verbose_name='加密密钥引用（密钥管理系统中的标识）')
    
    data_hash_sha256 = models.CharField(max_length=64, verbose_name='数据哈希值（SHA256）')
    data_size_bytes = models.BigIntegerField(verbose_name='数据大小(字节)')
    frame_count = models.IntegerField(default=0, verbose_name='帧数量')
    
    archive_started_at = models.DateTimeField(auto_now_add=True, verbose_name='归档开始时间')
    archive_completed_at = models.DateTimeField(blank=True, null=True, verbose_name='归档完成时间')
    scheduled_deletion_at = models.DateTimeField(blank=True, null=True, verbose_name='计划删除时间')
    actual_deletion_at = models.DateTimeField(blank=True, null=True, verbose_name='实际删除时间')
    
    access_count = models.IntegerField(default=0, verbose_name='访问次数')
    last_accessed_at = models.DateTimeField(blank=True, null=True, verbose_name='最后访问时间')
    last_accessed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='accessed_archives', verbose_name='最后访问人')
    
    archive_notes = models.TextField(blank=True, null=True, verbose_name='归档备注')
    deletion_reason = models.TextField(blank=True, null=True, verbose_name='删除原因')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'ai_archived_biometric_data'
        verbose_name = '生物特征数据归档记录'
        verbose_name_plural = '生物特征数据归档记录'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.session_code} - {self.get_archive_status_display()}'

    def mark_deleted(self, reason='数据保留期限到期'):
        self.archive_status = 'deleted'
        self.actual_deletion_at = timezone.now()
        self.deletion_reason = reason
        self.save()


class DataPurgeLog(models.Model):
    PURGE_TYPE_CHOICES = [
        ('session_end', '会话结束自动清理'),
        ('scheduled', '定时任务清理'),
        ('manual', '手动触发清理'),
        ('user_request', '用户请求删除'),
        ('retention_expiry', '保留期限到期'),
    ]

    PURGE_STATUS_CHOICES = [
        ('pending', '待处理'),
        ('in_progress', '处理中'),
        ('completed', '已完成'),
        ('failed', '失败'),
        ('partially_failed', '部分失败'),
    ]

    purge_type = models.CharField(max_length=30, choices=PURGE_TYPE_CHOICES, verbose_name='清理类型')
    purge_status = models.CharField(max_length=30, choices=PURGE_STATUS_CHOICES, default='pending', verbose_name='清理状态')
    
    member = models.ForeignKey('members.Member', on_delete=models.SET_NULL, blank=True, null=True, related_name='data_purge_logs', verbose_name='会员（可选）')
    session_code = models.CharField(max_length=30, blank=True, null=True, verbose_name='会话编号（可选）')
    
    data_description = models.TextField(verbose_name='清理数据描述')
    records_count = models.IntegerField(default=0, verbose_name='清理记录数量')
    data_size_bytes = models.BigIntegerField(default=0, verbose_name='清理数据大小(字节)')
    
    purge_started_at = models.DateTimeField(auto_now_add=True, verbose_name='清理开始时间')
    purge_completed_at = models.DateTimeField(blank=True, null=True, verbose_name='清理完成时间')
    
    triggered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='triggered_purges', verbose_name='触发人（管理员/员工）')
    
    purge_details = models.JSONField(blank=True, null=True, verbose_name='清理详情（JSON）')
    error_message = models.TextField(blank=True, null=True, verbose_name='错误信息')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'ai_data_purge_logs'
        verbose_name = '数据清理日志'
        verbose_name_plural = '数据清理日志'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_purge_type_display()} - {self.get_purge_status_display()} - {self.created_at}'
