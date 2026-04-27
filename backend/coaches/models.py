from django.db import models
from django.conf import settings
from django.utils import timezone


class CoachSpecialty(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name='专长名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='专长代码')
    description = models.TextField(blank=True, null=True, verbose_name='描述')
    icon = models.CharField(max_length=50, blank=True, null=True, verbose_name='图标')
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'coach_specialties'
        verbose_name = '教练专长'
        verbose_name_plural = '教练专长'
        ordering = ['name']

    def __str__(self):
        return self.name


class Coach(models.Model):
    STATUS_CHOICES = [
        ('active', '在职'),
        ('on_leave', '休假'),
        ('inactive', '离职'),
    ]

    CERTIFICATION_LEVEL_CHOICES = [
        ('beginner', '初级'),
        ('intermediate', '中级'),
        ('advanced', '高级'),
        ('master', '大师级'),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='coach_profile', verbose_name='关联用户')
    coach_number = models.CharField(max_length=20, unique=True, verbose_name='教练编号')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name='状态')
    specialties = models.ManyToManyField(CoachSpecialty, related_name='coaches', verbose_name='专长', blank=True)
    certification_level = models.CharField(max_length=20, choices=CERTIFICATION_LEVEL_CHOICES, default='intermediate', verbose_name='认证等级')
    certification_number = models.CharField(max_length=100, blank=True, null=True, verbose_name='证书编号')
    introduction = models.TextField(blank=True, null=True, verbose_name='个人简介')
    experience_years = models.IntegerField(default=0, verbose_name='从业年限')
    hourly_rate = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='私教课时费')
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=0, verbose_name='平均评分')
    total_reviews = models.IntegerField(default=0, verbose_name='评价总数')
    total_sessions = models.IntegerField(default=0, verbose_name='完成课时总数')
    join_date = models.DateField(default=timezone.now, verbose_name='入职日期')
    leave_date = models.DateField(blank=True, null=True, verbose_name='离职日期')
    emergency_contact = models.CharField(max_length=50, blank=True, null=True, verbose_name='紧急联系人')
    emergency_phone = models.CharField(max_length=20, blank=True, null=True, verbose_name='紧急联系电话')
    bank_name = models.CharField(max_length=100, blank=True, null=True, verbose_name='开户银行')
    bank_account = models.CharField(max_length=50, blank=True, null=True, verbose_name='银行账号')
    is_featured = models.BooleanField(default=False, verbose_name='是否推荐教练')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'coaches'
        verbose_name = '教练'
        verbose_name_plural = '教练'
        ordering = ['sort_order', '-created_at']

    def __str__(self):
        return f'{self.user.username} ({self.coach_number})'


class CoachSchedule(models.Model):
    STATUS_CHOICES = [
        ('available', '可预约'),
        ('booked', '已预约'),
        ('unavailable', '不可用'),
        ('cancelled', '已取消'),
    ]

    coach = models.ForeignKey(Coach, on_delete=models.CASCADE, related_name='schedules', verbose_name='教练')
    date = models.DateField(verbose_name='日期')
    start_time = models.TimeField(verbose_name='开始时间')
    end_time = models.TimeField(verbose_name='结束时间')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available', verbose_name='状态')
    max_capacity = models.IntegerField(default=1, verbose_name='最大容量')
    current_capacity = models.IntegerField(default=0, verbose_name='当前预约人数')
    location = models.CharField(max_length=100, blank=True, null=True, verbose_name='上课地点')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'coach_schedules'
        verbose_name = '教练排课'
        verbose_name_plural = '教练排课'
        ordering = ['date', 'start_time']

    def __str__(self):
        return f'{self.coach.user.username} - {self.date} {self.start_time}'


class CoachReview(models.Model):
    RATING_CHOICES = [
        (1, '1星'),
        (2, '2星'),
        (3, '3星'),
        (4, '4星'),
        (5, '5星'),
    ]

    coach = models.ForeignKey(Coach, on_delete=models.CASCADE, related_name='reviews', verbose_name='教练')
    member = models.ForeignKey('members.Member', on_delete=models.CASCADE, related_name='coach_reviews', verbose_name='评价会员')
    rating = models.IntegerField(choices=RATING_CHOICES, default=5, verbose_name='评分')
    content = models.TextField(blank=True, null=True, verbose_name='评价内容')
    is_anonymous = models.BooleanField(default=False, verbose_name='是否匿名')
    is_approved = models.BooleanField(default=True, verbose_name='是否已审核')
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='approved_reviews', verbose_name='审核人')
    approved_at = models.DateTimeField(blank=True, null=True, verbose_name='审核时间')
    reply_content = models.TextField(blank=True, null=True, verbose_name='回复内容')
    reply_at = models.DateTimeField(blank=True, null=True, verbose_name='回复时间')
    reply_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='replied_reviews', verbose_name='回复人')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'coach_reviews'
        verbose_name = '教练评价'
        verbose_name_plural = '教练评价'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.member.user.username} 评价 {self.coach.user.username} - {self.rating}星'


class CoachCertification(models.Model):
    coach = models.ForeignKey(Coach, on_delete=models.CASCADE, related_name='certifications', verbose_name='教练')
    name = models.CharField(max_length=100, verbose_name='证书名称')
    issuer = models.CharField(max_length=100, verbose_name='颁发机构')
    certification_number = models.CharField(max_length=100, verbose_name='证书编号')
    issue_date = models.DateField(verbose_name='颁发日期')
    expiry_date = models.DateField(blank=True, null=True, verbose_name='到期日期')
    certificate_file = models.FileField(upload_to='certificates/', blank=True, null=True, verbose_name='证书文件')
    is_active = models.BooleanField(default=True, verbose_name='是否有效')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'coach_certifications'
        verbose_name = '教练证书'
        verbose_name_plural = '教练证书'
        ordering = ['-issue_date']

    def __str__(self):
        return f'{self.coach.user.username} - {self.name}'
