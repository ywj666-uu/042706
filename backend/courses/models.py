from django.db import models
from django.conf import settings
from django.utils import timezone


class CourseCategory(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name='分类名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='分类代码')
    description = models.TextField(blank=True, null=True, verbose_name='描述')
    icon = models.CharField(max_length=50, blank=True, null=True, verbose_name='图标')
    color = models.CharField(max_length=7, default='#000000', verbose_name='颜色')
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, blank=True, null=True, related_name='children', verbose_name='父分类')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'course_categories'
        verbose_name = '课程分类'
        verbose_name_plural = '课程分类'
        ordering = ['sort_order', 'name']

    def __str__(self):
        return self.name


class Course(models.Model):
    DIFFICULTY_LEVEL_CHOICES = [
        ('beginner', '初级'),
        ('intermediate', '中级'),
        ('advanced', '高级'),
    ]

    COURSE_TYPE_CHOICES = [
        ('group', '团体课'),
        ('private', '私教课'),
        ('open', '公开课'),
    ]

    name = models.CharField(max_length=100, verbose_name='课程名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='课程代码')
    category = models.ForeignKey(CourseCategory, on_delete=models.PROTECT, related_name='courses', verbose_name='课程分类')
    course_type = models.CharField(max_length=20, choices=COURSE_TYPE_CHOICES, default='group', verbose_name='课程类型')
    description = models.TextField(blank=True, null=True, verbose_name='课程描述')
    difficulty_level = models.CharField(max_length=20, choices=DIFFICULTY_LEVEL_CHOICES, default='intermediate', verbose_name='难度等级')
    duration_minutes = models.IntegerField(default=60, verbose_name='课程时长(分钟)')
    max_participants = models.IntegerField(default=20, verbose_name='最大人数')
    min_participants = models.IntegerField(default=1, verbose_name='最少人数')
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='课程价格')
    points_required = models.IntegerField(default=0, verbose_name='所需积分')
    cover_image = models.ImageField(upload_to='course_covers/', blank=True, null=True, verbose_name='封面图片')
    video_url = models.URLField(blank=True, null=True, verbose_name='视频链接')
    equipment_needed = models.TextField(blank=True, null=True, verbose_name='所需器材')
    prerequisites = models.TextField(blank=True, null=True, verbose_name='课前准备')
    benefits = models.TextField(blank=True, null=True, verbose_name='课程益处')
    calories_burned = models.IntegerField(blank=True, null=True, verbose_name='预计消耗卡路里')
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=0, verbose_name='平均评分')
    total_reviews = models.IntegerField(default=0, verbose_name='评价总数')
    total_sessions = models.IntegerField(default=0, verbose_name='开课次数')
    is_featured = models.BooleanField(default=False, verbose_name='是否推荐课程')
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    tags = models.CharField(max_length=255, blank=True, null=True, verbose_name='标签')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'courses'
        verbose_name = '课程'
        verbose_name_plural = '课程'
        ordering = ['sort_order', '-created_at']

    def __str__(self):
        return self.name


class CourseSchedule(models.Model):
    STATUS_CHOICES = [
        ('scheduled', '已排课'),
        ('in_progress', '进行中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='schedules', verbose_name='课程')
    coach = models.ForeignKey('coaches.Coach', on_delete=models.SET_NULL, blank=True, null=True, related_name='course_schedules', verbose_name='授课教练')
    date = models.DateField(verbose_name='日期')
    start_time = models.TimeField(verbose_name='开始时间')
    end_time = models.TimeField(verbose_name='结束时间')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='scheduled', verbose_name='状态')
    max_participants = models.IntegerField(default=20, verbose_name='最大人数')
    current_participants = models.IntegerField(default=0, verbose_name='当前报名人数')
    location = models.CharField(max_length=100, blank=True, null=True, verbose_name='上课地点')
    room = models.CharField(max_length=50, blank=True, null=True, verbose_name='教室')
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='课程价格')
    points_required = models.IntegerField(default=0, verbose_name='所需积分')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'course_schedules'
        verbose_name = '课程排课'
        verbose_name_plural = '课程排课'
        ordering = ['date', 'start_time']

    def __str__(self):
        return f'{self.course.name} - {self.date} {self.start_time}'


class CourseBooking(models.Model):
    STATUS_CHOICES = [
        ('pending', '待确认'),
        ('confirmed', '已确认'),
        ('cancelled', '已取消'),
        ('completed', '已完成'),
        ('no_show', '未出席'),
    ]

    schedule = models.ForeignKey(CourseSchedule, on_delete=models.CASCADE, related_name='bookings', verbose_name='课程排课')
    member = models.ForeignKey('members.Member', on_delete=models.CASCADE, related_name='course_bookings', verbose_name='会员')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    booking_time = models.DateTimeField(auto_now_add=True, verbose_name='预约时间')
    check_in_time = models.DateTimeField(blank=True, null=True, verbose_name='签到时间')
    check_out_time = models.DateTimeField(blank=True, null=True, verbose_name='签退时间')
    price_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='支付金额')
    points_used = models.IntegerField(default=0, verbose_name='使用积分')
    payment_method = models.CharField(max_length=50, blank=True, null=True, verbose_name='支付方式')
    transaction_id = models.CharField(max_length=100, blank=True, null=True, verbose_name='交易单号')
    cancel_reason = models.TextField(blank=True, null=True, verbose_name='取消原因')
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='cancelled_course_bookings', verbose_name='取消人')
    cancelled_at = models.DateTimeField(blank=True, null=True, verbose_name='取消时间')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'course_bookings'
        verbose_name = '课程预约'
        verbose_name_plural = '课程预约'
        ordering = ['-booking_time']
        unique_together = ['schedule', 'member']

    def __str__(self):
        return f'{self.member.user.username} - {self.schedule.course.name}'


class CourseReview(models.Model):
    RATING_CHOICES = [
        (1, '1星'),
        (2, '2星'),
        (3, '3星'),
        (4, '4星'),
        (5, '5星'),
    ]

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='reviews', verbose_name='课程')
    schedule = models.ForeignKey(CourseSchedule, on_delete=models.SET_NULL, blank=True, null=True, related_name='reviews', verbose_name='课程排课')
    member = models.ForeignKey('members.Member', on_delete=models.CASCADE, related_name='course_reviews', verbose_name='评价会员')
    rating = models.IntegerField(choices=RATING_CHOICES, default=5, verbose_name='评分')
    content = models.TextField(blank=True, null=True, verbose_name='评价内容')
    is_anonymous = models.BooleanField(default=False, verbose_name='是否匿名')
    is_approved = models.BooleanField(default=True, verbose_name='是否已审核')
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='approved_course_reviews', verbose_name='审核人')
    approved_at = models.DateTimeField(blank=True, null=True, verbose_name='审核时间')
    reply_content = models.TextField(blank=True, null=True, verbose_name='回复内容')
    reply_at = models.DateTimeField(blank=True, null=True, verbose_name='回复时间')
    reply_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='replied_course_reviews', verbose_name='回复人')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'course_reviews'
        verbose_name = '课程评价'
        verbose_name_plural = '课程评价'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.member.user.username} 评价 {self.course.name} - {self.rating}星'


class CourseRecommendation(models.Model):
    member = models.ForeignKey('members.Member', on_delete=models.CASCADE, related_name='course_recommendations', verbose_name='会员')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='recommendations', verbose_name='推荐课程')
    recommendation_score = models.DecimalField(max_digits=5, decimal_places=4, default=0, verbose_name='推荐评分')
    recommendation_reason = models.TextField(blank=True, null=True, verbose_name='推荐理由')
    recommendation_type = models.CharField(max_length=50, default='collaborative', verbose_name='推荐类型')
    is_viewed = models.BooleanField(default=False, verbose_name='是否已查看')
    is_booked = models.BooleanField(default=False, verbose_name='是否已预约')
    viewed_at = models.DateTimeField(blank=True, null=True, verbose_name='查看时间')
    model_version = models.CharField(max_length=50, blank=True, null=True, verbose_name='模型版本')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'course_recommendations'
        verbose_name = '课程推荐'
        verbose_name_plural = '课程推荐'
        ordering = ['-recommendation_score', '-created_at']

    def __str__(self):
        return f'{self.member.user.username} - {self.course.name}'
