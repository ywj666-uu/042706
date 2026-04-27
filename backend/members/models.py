from django.db import models
from django.conf import settings
from django.utils import timezone


class MembershipType(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name='会员类型名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='会员类型代码')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='价格')
    duration_days = models.IntegerField(verbose_name='有效天数')
    max_visits = models.IntegerField(blank=True, null=True, verbose_name='最大次数（次卡专用）')
    description = models.TextField(blank=True, null=True, verbose_name='描述')
    benefits = models.TextField(blank=True, null=True, verbose_name='会员权益')
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'membership_types'
        verbose_name = '会员类型'
        verbose_name_plural = '会员类型'
        ordering = ['price']

    def __str__(self):
        return self.name


class Member(models.Model):
    STATUS_CHOICES = [
        ('active', '活跃'),
        ('inactive', '非活跃'),
        ('expired', '已过期'),
        ('cancelled', '已注销'),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='member_profile', verbose_name='关联用户')
    member_number = models.CharField(max_length=20, unique=True, verbose_name='会员号')
    membership_type = models.ForeignKey(MembershipType, on_delete=models.PROTECT, related_name='members', verbose_name='会员类型')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name='状态')
    join_date = models.DateField(default=timezone.now, verbose_name='入会日期')
    expiry_date = models.DateField(verbose_name='到期日期')
    remaining_visits = models.IntegerField(blank=True, null=True, verbose_name='剩余次数（次卡专用）')
    total_visits = models.IntegerField(default=0, verbose_name='总到访次数')
    total_spent = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='累计消费金额')
    last_visit_date = models.DateTimeField(blank=True, null=True, verbose_name='最后到访时间')
    is_vip = models.BooleanField(default=False, verbose_name='是否VIP会员')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'members'
        verbose_name = '会员'
        verbose_name_plural = '会员'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.username} ({self.member_number})'


class MemberHealthProfile(models.Model):
    FITNESS_LEVEL_CHOICES = [
        ('beginner', '初级'),
        ('intermediate', '中级'),
        ('advanced', '高级'),
        ('professional', '专业'),
    ]

    member = models.OneToOneField(Member, on_delete=models.CASCADE, related_name='health_profile', verbose_name='关联会员')
    height = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, verbose_name='身高(cm)')
    weight = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, verbose_name='体重(kg)')
    body_fat = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, verbose_name='体脂率(%)')
    muscle_mass = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, verbose_name='肌肉量(kg)')
    bmi = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, verbose_name='BMI指数')
    resting_heart_rate = models.IntegerField(blank=True, null=True, verbose_name='静息心率')
    blood_pressure_systolic = models.IntegerField(blank=True, null=True, verbose_name='收缩压')
    blood_pressure_diastolic = models.IntegerField(blank=True, null=True, verbose_name='舒张压')
    fitness_goal = models.TextField(blank=True, null=True, verbose_name='健身目标')
    fitness_level = models.CharField(max_length=20, choices=FITNESS_LEVEL_CHOICES, default='beginner', verbose_name='健身水平')
    medical_conditions = models.TextField(blank=True, null=True, verbose_name='健康状况/病史')
    allergies = models.TextField(blank=True, null=True, verbose_name='过敏史')
    injuries = models.TextField(blank=True, null=True, verbose_name='伤病史')
    preferred_workout_times = models.CharField(max_length=100, blank=True, null=True, verbose_name='偏好锻炼时间')
    preferred_workout_types = models.CharField(max_length=255, blank=True, null=True, verbose_name='偏好锻炼类型')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'member_health_profiles'
        verbose_name = '会员健康档案'
        verbose_name_plural = '会员健康档案'

    def __str__(self):
        return f'{self.member.user.username} 的健康档案'


class MemberTag(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name='标签名称')
    color = models.CharField(max_length=7, default='#000000', verbose_name='标签颜色')
    description = models.TextField(blank=True, null=True, verbose_name='标签描述')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'member_tags'
        verbose_name = '会员标签'
        verbose_name_plural = '会员标签'
        ordering = ['name']

    def __str__(self):
        return self.name


class MemberTagRelation(models.Model):
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='tag_relations', verbose_name='会员')
    tag = models.ForeignKey(MemberTag, on_delete=models.CASCADE, related_name='member_relations', verbose_name='标签')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'member_tag_relations'
        verbose_name = '会员标签关联'
        verbose_name_plural = '会员标签关联'
        unique_together = ['member', 'tag']

    def __str__(self):
        return f'{self.member.user.username} - {self.tag.name}'


class MemberChurnPrediction(models.Model):
    CHURN_RISK_CHOICES = [
        ('low', '低风险'),
        ('medium', '中风险'),
        ('high', '高风险'),
        ('critical', '极高风险'),
    ]

    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='churn_predictions', verbose_name='会员')
    prediction_date = models.DateTimeField(auto_now_add=True, verbose_name='预测日期')
    churn_probability = models.DecimalField(max_digits=5, decimal_places=4, verbose_name='流失概率')
    churn_risk = models.CharField(max_length=20, choices=CHURN_RISK_CHOICES, default='low', verbose_name='流失风险等级')
    risk_factors = models.TextField(blank=True, null=True, verbose_name='风险因素')
    recommended_actions = models.TextField(blank=True, null=True, verbose_name='推荐措施')
    model_version = models.CharField(max_length=50, blank=True, null=True, verbose_name='模型版本')
    is_reviewed = models.BooleanField(default=False, verbose_name='是否已审核')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='churn_prediction_reviews', verbose_name='审核人')
    reviewed_at = models.DateTimeField(blank=True, null=True, verbose_name='审核时间')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')

    class Meta:
        db_table = 'member_churn_predictions'
        verbose_name = '会员流失预测'
        verbose_name_plural = '会员流失预测'
        ordering = ['-prediction_date']

    def __str__(self):
        return f'{self.member.user.username} - {self.prediction_date.date()}'


class VisitRecord(models.Model):
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='visit_records', verbose_name='会员')
    check_in_time = models.DateTimeField(auto_now_add=True, verbose_name='签到时间')
    check_out_time = models.DateTimeField(blank=True, null=True, verbose_name='签退时间')
    duration_minutes = models.IntegerField(blank=True, null=True, verbose_name='停留时长(分钟)')
    check_in_method = models.CharField(max_length=50, default='system', verbose_name='签到方式')
    checked_in_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='checked_in_records', verbose_name='签到操作员')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'visit_records'
        verbose_name = '到访记录'
        verbose_name_plural = '到访记录'
        ordering = ['-check_in_time']

    def __str__(self):
        return f'{self.member.user.username} - {self.check_in_time.date()}'
