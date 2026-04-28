from django.db import models
from django.conf import settings
from django.utils import timezone


class ModelVersion(models.Model):
    MODEL_TYPE_CHOICES = [
        ('churn_prediction', '流失预测模型'),
        ('recommendation', '推荐模型'),
        ('behavior_analysis', '行为分析模型'),
        ('sales_forecast', '销售预测模型'),
    ]

    model_name = models.CharField(max_length=100, verbose_name='模型名称')
    model_type = models.CharField(max_length=50, choices=MODEL_TYPE_CHOICES, verbose_name='模型类型')
    version = models.CharField(max_length=50, verbose_name='版本号')
    description = models.TextField(blank=True, null=True, verbose_name='描述')
    algorithm = models.CharField(max_length=100, verbose_name='算法')
    parameters = models.JSONField(blank=True, null=True, verbose_name='模型参数')
    performance_metrics = models.JSONField(blank=True, null=True, verbose_name='性能指标')
    training_data_info = models.JSONField(blank=True, null=True, verbose_name='训练数据信息')
    model_file_path = models.CharField(max_length=255, blank=True, null=True, verbose_name='模型文件路径')
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    training_started_at = models.DateTimeField(blank=True, null=True, verbose_name='训练开始时间')
    training_completed_at = models.DateTimeField(blank=True, null=True, verbose_name='训练完成时间')
    trained_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='trained_models', verbose_name='训练人')
    notes = models.TextField(blank=True, null=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'model_versions'
        verbose_name = '模型版本'
        verbose_name_plural = '模型版本'
        ordering = ['-created_at']
        unique_together = ['model_name', 'version']

    def __str__(self):
        return f'{self.model_name} - v{self.version}'


class UserBehaviorLog(models.Model):
    BEHAVIOR_TYPE_CHOICES = [
        ('login', '登录'),
        ('logout', '登out'),
        ('view_course', '查看课程'),
        ('view_coach', '查看教练'),
        ('view_equipment', '查看器材'),
        ('book_course', '预约课程'),
        ('book_equipment', '预约器材'),
        ('cancel_booking', '取消预约'),
        ('purchase_membership', '购买会员'),
        ('renew_membership', '续费会员'),
        ('check_in', '签到'),
        ('review', '评价'),
        ('search', '搜索'),
        ('filter', '筛选'),
        ('other', '其他'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='behavior_logs', verbose_name='用户')
    member = models.ForeignKey('members.Member', on_delete=models.SET_NULL, blank=True, null=True, related_name='behavior_logs', verbose_name='会员')
    behavior_type = models.CharField(max_length=50, choices=BEHAVIOR_TYPE_CHOICES, verbose_name='行为类型')
    behavior_description = models.TextField(blank=True, null=True, verbose_name='行为描述')
    target_type = models.CharField(max_length=50, blank=True, null=True, verbose_name='目标类型')
    target_id = models.IntegerField(blank=True, null=True, verbose_name='目标ID')
    page_url = models.CharField(max_length=255, blank=True, null=True, verbose_name='页面URL')
    referrer_url = models.CharField(max_length=255, blank=True, null=True, verbose_name='来源URL')
    ip_address = models.CharField(max_length=50, blank=True, null=True, verbose_name='IP地址')
    user_agent = models.CharField(max_length=255, blank=True, null=True, verbose_name='用户代理')
    session_id = models.CharField(max_length=100, blank=True, null=True, verbose_name='会话ID')
    device_info = models.JSONField(blank=True, null=True, verbose_name='设备信息')
    additional_data = models.JSONField(blank=True, null=True, verbose_name='额外数据')
    duration_seconds = models.IntegerField(blank=True, null=True, verbose_name='停留时长(秒)')
    behavior_time = models.DateTimeField(default=timezone.now, verbose_name='行为时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'user_behavior_logs'
        verbose_name = '用户行为日志'
        verbose_name_plural = '用户行为日志'
        ordering = ['-behavior_time']
        indexes = [
            models.Index(fields=['user', 'behavior_type', 'behavior_time']),
            models.Index(fields=['behavior_time']),
        ]

    def __str__(self):
        return f'{self.behavior_type} - {self.behavior_time}'


class RecommendationHistory(models.Model):
    RECOMMENDATION_TYPE_CHOICES = [
        ('collaborative', '协同过滤推荐'),
        ('content_based', '基于内容推荐'),
        ('popularity', '热门推荐'),
        ('personalized', '个性化推荐'),
        ('hybrid', '混合推荐'),
    ]

    member = models.ForeignKey('members.Member', on_delete=models.CASCADE, related_name='recommendation_history', verbose_name='会员')
    recommendation_type = models.CharField(max_length=50, choices=RECOMMENDATION_TYPE_CHOICES, default='collaborative', verbose_name='推荐类型')
    model_version = models.ForeignKey(ModelVersion, on_delete=models.SET_NULL, blank=True, null=True, related_name='recommendations', verbose_name='使用模型版本')
    recommendation_time = models.DateTimeField(default=timezone.now, verbose_name='推荐时间')
    is_clicked = models.BooleanField(default=False, verbose_name='是否点击')
    is_booked = models.BooleanField(default=False, verbose_name='是否预约')
    click_time = models.DateTimeField(blank=True, null=True, verbose_name='点击时间')
    booking_time = models.DateTimeField(blank=True, null=True, verbose_name='预约时间')
    position = models.IntegerField(blank=True, null=True, verbose_name='推荐位置')
    score = models.DecimalField(max_digits=10, decimal_places=6, blank=True, null=True, verbose_name='推荐分数')
    reason = models.TextField(blank=True, null=True, verbose_name='推荐原因')
    context_data = models.JSONField(blank=True, null=True, verbose_name='上下文数据')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'recommendation_history'
        verbose_name = '推荐历史'
        verbose_name_plural = '推荐历史'
        ordering = ['-recommendation_time']

    def __str__(self):
        return f'{self.member.user.username} - {self.recommendation_type}'


class ChurnRiskMonitor(models.Model):
    RISK_LEVEL_CHOICES = [
        ('low', '低风险'),
        ('medium', '中风险'),
        ('high', '高风险'),
        ('critical', '极高风险'),
    ]

    member = models.ForeignKey('members.Member', on_delete=models.CASCADE, related_name='churn_risk_monitors', verbose_name='会员')
    risk_level = models.CharField(max_length=20, choices=RISK_LEVEL_CHOICES, default='low', verbose_name='风险等级')
    churn_probability = models.DecimalField(max_digits=5, decimal_places=4, verbose_name='流失概率')
    model_version = models.ForeignKey(ModelVersion, on_delete=models.SET_NULL, blank=True, null=True, related_name='churn_predictions', verbose_name='使用模型版本')
    risk_factors = models.JSONField(blank=True, null=True, verbose_name='风险因素')
    feature_importance = models.JSONField(blank=True, null=True, verbose_name='特征重要性')
    last_activity_date = models.DateField(blank=True, null=True, verbose_name='最后活动日期')
    days_since_last_activity = models.IntegerField(blank=True, null=True, verbose_name='距最后活动天数')
    average_visits_per_week = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, verbose_name='平均每周到访次数')
    membership_days_remaining = models.IntegerField(blank=True, null=True, verbose_name='会员剩余天数')
    total_spent_last_30_days = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, verbose_name='近30天消费金额')
    recommended_actions = models.TextField(blank=True, null=True, verbose_name='建议措施')
    action_taken = models.BooleanField(default=False, verbose_name='是否已采取措施')
    action_description = models.TextField(blank=True, null=True, verbose_name='措施描述')
    action_taken_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='actions_taken', verbose_name='措施执行人')
    action_taken_at = models.DateTimeField(blank=True, null=True, verbose_name='措施执行时间')
    is_reviewed = models.BooleanField(default=False, verbose_name='是否已审核')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='churn_reviews', verbose_name='审核人')
    reviewed_at = models.DateTimeField(blank=True, null=True, verbose_name='审核时间')
    monitoring_date = models.DateTimeField(auto_now_add=True, verbose_name='监测时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'churn_risk_monitors'
        verbose_name = '流失风险监测'
        verbose_name_plural = '流失风险监测'
        ordering = ['-monitoring_date']

    def __str__(self):
        return f'{self.member.user.username} - {self.risk_level}'


class DataSyncLog(models.Model):
    SYNC_TYPE_CHOICES = [
        ('member_data', '会员数据'),
        ('course_data', '课程数据'),
        ('finance_data', '财务数据'),
        ('behavior_data', '行为数据'),
        ('all_data', '全部数据'),
    ]

    sync_type = models.CharField(max_length=50, choices=SYNC_TYPE_CHOICES, verbose_name='同步类型')
    start_time = models.DateTimeField(auto_now_add=True, verbose_name='开始时间')
    end_time = models.DateTimeField(blank=True, null=True, verbose_name='结束时间')
    status = models.CharField(max_length=20, default='running', verbose_name='状态')
    records_processed = models.IntegerField(default=0, verbose_name='处理记录数')
    records_successful = models.IntegerField(default=0, verbose_name='成功记录数')
    records_failed = models.IntegerField(default=0, verbose_name='失败记录数')
    error_message = models.TextField(blank=True, null=True, verbose_name='错误信息')
    sync_details = models.JSONField(blank=True, null=True, verbose_name='同步详情')
    triggered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='data_syncs', verbose_name='触发人')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = 'data_sync_logs'
        verbose_name = '数据同步日志'
        verbose_name_plural = '数据同步日志'
        ordering = ['-start_time']

    def __str__(self):
        return f'{self.sync_type} - {self.start_time}'


class AnalysisReport(models.Model):
    REPORT_TYPE_CHOICES = [
        ('daily', '日报'),
        ('weekly', '周报'),
        ('monthly', '月报'),
        ('quarterly', '季报'),
        ('yearly', '年报'),
        ('custom', '自定义'),
    ]

    report_name = models.CharField(max_length=200, verbose_name='报告名称')
    report_type = models.CharField(max_length=20, choices=REPORT_TYPE_CHOICES, default='custom', verbose_name='报告类型')
    description = models.TextField(blank=True, null=True, verbose_name='描述')
    start_date = models.DateField(blank=True, null=True, verbose_name='开始日期')
    end_date = models.DateField(blank=True, null=True, verbose_name='结束日期')
    generated_at = models.DateTimeField(auto_now_add=True, verbose_name='生成时间')
    generated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='generated_reports', verbose_name='生成人')
    report_data = models.JSONField(blank=True, null=True, verbose_name='报告数据')
    pdf_file = models.FileField(upload_to='reports/', blank=True, null=True, verbose_name='PDF文件')
    excel_file = models.FileField(upload_to='reports/', blank=True, null=True, verbose_name='Excel文件')
    summary = models.TextField(blank=True, null=True, verbose_name='摘要')
    key_insights = models.TextField(blank=True, null=True, verbose_name='关键洞察')
    recommendations = models.TextField(blank=True, null=True, verbose_name='建议')
    is_archived = models.BooleanField(default=False, verbose_name='是否已归档')
    view_count = models.IntegerField(default=0, verbose_name='查看次数')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        db_table = 'analysis_reports'
        verbose_name = '分析报告'
        verbose_name_plural = '分析报告'
        ordering = ['-generated_at']

    def __str__(self):
        return f'{self.report_name} - {self.report_type}'
