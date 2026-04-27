from django.db import models
from django.conf import settings
from django.utils import timezone


class EquipmentCategory(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name='分类名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='分类代码')
    description = models.TextField(blank=True, null=True, verbose_name='描述')
    icon = models.CharField(max_length=50, blank=True, null=True, verbose_name='图标')
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, blank=True, null=True, related_name='children', verbose_name='父分类')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'equipment_categories'
        verbose_name = '器材分类'
        verbose_name_plural = '器材分类'
        ordering = ['sort_order', 'name']

    def __str__(self):
        return self.name


class Equipment(models.Model):
    STATUS_CHOICES = [
        ('available', '可用'),
        ('in_use', '使用中'),
        ('maintenance', '维护中'),
        ('repair', '维修中'),
        ('retired', '已报废'),
        ('lost', '已丢失'),
    ]

    CONDITION_CHOICES = [
        ('excellent', '优秀'),
        ('good', '良好'),
        ('fair', '一般'),
        ('poor', '较差'),
    ]

    name = models.CharField(max_length=100, verbose_name='器材名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='器材编号')
    category = models.ForeignKey(EquipmentCategory, on_delete=models.PROTECT, related_name='equipment_items', verbose_name='器材分类')
    brand = models.CharField(max_length=100, blank=True, null=True, verbose_name='品牌')
    model = models.CharField(max_length=100, blank=True, null=True, verbose_name='型号')
    serial_number = models.CharField(max_length=100, blank=True, null=True, verbose_name='序列号')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available', verbose_name='状态')
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES, default='good', verbose_name='使用状况')
    purchase_date = models.DateField(blank=True, null=True, verbose_name='购买日期')
    purchase_price = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True, verbose_name='购买价格')
    supplier = models.CharField(max_length=100, blank=True, null=True, verbose_name='供应商')
    warranty_expiry = models.DateField(blank=True, null=True, verbose_name='保修到期日期')
    location = models.CharField(max_length=100, blank=True, null=True, verbose_name='存放位置')
    rack_number = models.CharField(max_length=50, blank=True, null=True, verbose_name='货架编号')
    quantity = models.IntegerField(default=1, verbose_name='数量')
    available_quantity = models.IntegerField(default=1, verbose_name='可用数量')
    min_quantity = models.IntegerField(default=0, verbose_name='最低库存')
    unit = models.CharField(max_length=20, default='台', verbose_name='单位')
    weight = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, verbose_name='重量(kg)')
    dimensions = models.CharField(max_length=100, blank=True, null=True, verbose_name='尺寸')
    power_requirement = models.CharField(max_length=100, blank=True, null=True, verbose_name='电源要求')
    description = models.TextField(blank=True, null=True, verbose_name='描述')
    specifications = models.TextField(blank=True, null=True, verbose_name='规格参数')
    maintenance_interval_days = models.IntegerField(default=90, verbose_name='维护间隔(天)')
    last_maintenance_date = models.DateField(blank=True, null=True, verbose_name='上次维护日期')
    next_maintenance_date = models.DateField(blank=True, null=True, verbose_name='下次维护日期')
    image = models.ImageField(upload_to='equipment/', blank=True, null=True, verbose_name='器材图片')
    is_bookable = models.BooleanField(default=True, verbose_name='是否可预约')
    booking_duration_minutes = models.IntegerField(default=60, verbose_name='预约时长(分钟)')
    max_booking_hours = models.IntegerField(default=4, verbose_name='最大预约时长(小时)')
    advance_booking_days = models.IntegerField(default=7, verbose_name='提前预约天数')
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'equipment'
        verbose_name = '器材'
        verbose_name_plural = '器材'
        ordering = ['code', '-created_at']

    def __str__(self):
        return f'{self.name} ({self.code})'


class EquipmentMaintenanceRecord(models.Model):
    MAINTENANCE_TYPE_CHOICES = [
        ('routine', '日常保养'),
        ('preventive', '预防性维护'),
        ('corrective', '故障维修'),
        ('inspection', '安全检查'),
        ('calibration', '校准'),
    ]

    STATUS_CHOICES = [
        ('scheduled', '已排期'),
        ('in_progress', '进行中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='maintenance_records', verbose_name='器材')
    maintenance_type = models.CharField(max_length=20, choices=MAINTENANCE_TYPE_CHOICES, default='routine', verbose_name='维护类型')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='scheduled', verbose_name='状态')
    scheduled_date = models.DateField(verbose_name='计划日期')
    actual_date = models.DateField(blank=True, null=True, verbose_name='实际日期')
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='maintenance_performed', verbose_name='执行人员')
    technician = models.CharField(max_length=100, blank=True, null=True, verbose_name='技术人员')
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='维护费用')
    description = models.TextField(blank=True, null=True, verbose_name='维护描述')
    tasks_performed = models.TextField(blank=True, null=True, verbose_name='执行任务')
    parts_replaced = models.TextField(blank=True, null=True, verbose_name='更换零件')
    issues_found = models.TextField(blank=True, null=True, verbose_name='发现问题')
    recommendations = models.TextField(blank=True, null=True, verbose_name='建议')
    condition_after = models.CharField(max_length=20, choices=Equipment.CONDITION_CHOICES, blank=True, null=True, verbose_name='维护后状态')
    next_maintenance_date = models.DateField(blank=True, null=True, verbose_name='下次维护日期')
    attachment = models.FileField(upload_to='maintenance_attachments/', blank=True, null=True, verbose_name='附件')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'equipment_maintenance_records'
        verbose_name = '器材维护记录'
        verbose_name_plural = '器材维护记录'
        ordering = ['-scheduled_date', '-created_at']

    def __str__(self):
        return f'{self.equipment.name} - {self.get_maintenance_type_display()}'


class EquipmentBooking(models.Model):
    STATUS_CHOICES = [
        ('pending', '待确认'),
        ('confirmed', '已确认'),
        ('in_progress', '使用中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
        ('no_show', '未使用'),
    ]

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='bookings', verbose_name='器材')
    member = models.ForeignKey('members.Member', on_delete=models.CASCADE, related_name='equipment_bookings', verbose_name='会员')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    booking_date = models.DateField(verbose_name='预约日期')
    start_time = models.TimeField(verbose_name='开始时间')
    end_time = models.TimeField(verbose_name='结束时间')
    duration_minutes = models.IntegerField(verbose_name='预约时长(分钟)')
    quantity = models.IntegerField(default=1, verbose_name='预约数量')
    check_in_time = models.DateTimeField(blank=True, null=True, verbose_name='领取时间')
    check_out_time = models.DateTimeField(blank=True, null=True, verbose_name='归还时间')
    checked_in_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='equipment_checkins', verbose_name='领取登记人')
    checked_out_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='equipment_checkouts', verbose_name='归还登记人')
    condition_before = models.CharField(max_length=20, choices=Equipment.CONDITION_CHOICES, blank=True, null=True, verbose_name='领取前状态')
    condition_after = models.CharField(max_length=20, choices=Equipment.CONDITION_CHOICES, blank=True, null=True, verbose_name='归还后状态')
    damage_report = models.TextField(blank=True, null=True, verbose_name='损坏报告')
    damage_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='损坏赔偿金额')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    cancel_reason = models.TextField(blank=True, null=True, verbose_name='取消原因')
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='cancelled_equipment_bookings', verbose_name='取消人')
    cancelled_at = models.DateTimeField(blank=True, null=True, verbose_name='取消时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'equipment_bookings'
        verbose_name = '器材预约'
        verbose_name_plural = '器材预约'
        ordering = ['-booking_date', '-start_time']

    def __str__(self):
        return f'{self.member.user.username} - {self.equipment.name}'


class EquipmentUsageLog(models.Model):
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='usage_logs', verbose_name='器材')
    member = models.ForeignKey('members.Member', on_delete=models.SET_NULL, blank=True, null=True, related_name='equipment_usage_logs', verbose_name='使用会员')
    booking = models.ForeignKey(EquipmentBooking, on_delete=models.SET_NULL, blank=True, null=True, related_name='usage_logs', verbose_name='关联预约')
    check_in_time = models.DateTimeField(verbose_name='领取时间')
    check_out_time = models.DateTimeField(blank=True, null=True, verbose_name='归还时间')
    duration_minutes = models.IntegerField(blank=True, null=True, verbose_name='使用时长(分钟)')
    checked_in_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='usage_checkins', verbose_name='领取登记人')
    checked_out_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='usage_checkouts', verbose_name='归还登记人')
    condition_before = models.CharField(max_length=20, choices=Equipment.CONDITION_CHOICES, blank=True, null=True, verbose_name='领取前状态')
    condition_after = models.CharField(max_length=20, choices=Equipment.CONDITION_CHOICES, blank=True, null=True, verbose_name='归还后状态')
    usage_purpose = models.CharField(max_length=100, blank=True, null=True, verbose_name='使用用途')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'equipment_usage_logs'
        verbose_name = '器材使用记录'
        verbose_name_plural = '器材使用记录'
        ordering = ['-check_in_time']

    def __str__(self):
        return f'{self.equipment.name} - {self.check_in_time.date()}'
