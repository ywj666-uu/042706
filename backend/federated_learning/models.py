"""
联邦学习模型层 - 用于持久化联邦学习相关数据

核心原则：
1. 不存储任何原始生物特征数据
2. 仅存储模型元数据、版本信息、训练统计
3. 模型参数加密存储
"""

from django.db import models
from django.conf import settings
from django.utils import timezone
import uuid
import json


class GymClient(models.Model):
    """
    健身房联邦学习客户端
    
    记录注册的健身房客户端信息
    """
    
    PRIVACY_LEVEL_CHOICES = [
        ('low', '低'),
        ('medium', '中'),
        ('high', '高'),
        ('maximum', '最高'),
    ]
    
    client_id = models.CharField(max_length=64, unique=True, verbose_name='客户端ID')
    gym_id = models.CharField(max_length=64, verbose_name='健身房ID')
    gym_name = models.CharField(max_length=100, blank=True, null=True, verbose_name='健身房名称')
    
    privacy_level = models.CharField(max_length=20, choices=PRIVACY_LEVEL_CHOICES, default='high', verbose_name='隐私保护级别')
    local_epochs = models.IntegerField(default=5, verbose_name='本地训练轮数')
    batch_size = models.IntegerField(default=32, verbose_name='批次大小')
    
    is_active = models.BooleanField(default=True, verbose_name='是否活跃')
    
    registered_at = models.DateTimeField(auto_now_add=True, verbose_name='注册时间')
    last_active_at = models.DateTimeField(blank=True, null=True, verbose_name='最后活跃时间')
    
    total_updates_contributed = models.IntegerField(default=0, verbose_name='贡献更新次数')
    total_samples_trained = models.IntegerField(default=0, verbose_name='训练样本总数')
    
    client_info = models.JSONField(blank=True, null=True, verbose_name='客户端额外信息（JSON）')
    
    class Meta:
        db_table = 'fl_gym_clients'
        verbose_name = '联邦学习客户端'
        verbose_name_plural = '联邦学习客户端'
        ordering = ['-registered_at']
    
    def __str__(self):
        return f'{self.gym_name or self.gym_id} - {self.client_id}'
    
    def mark_active(self):
        self.last_active_at = timezone.now()
        self.save()


class GlobalModel(models.Model):
    """
    全局模型版本管理
    
    存储全局模型的元数据和参数
    """
    
    MODEL_TYPE_CHOICES = [
        ('pose_estimation', '姿态检测'),
        ('exercise_classification', '动作分类'),
        ('posture_correction', '姿态纠错'),
        ('calorie_estimation', '卡路里估算'),
    ]
    
    AGGREGATION_ALGORITHM_CHOICES = [
        ('fedavg', 'FedAvg'),
        ('fedprox', 'FedProx'),
        ('fedadam', 'FedAdam'),
        ('secure_agg', '安全聚合'),
    ]
    
    model_type = models.CharField(max_length=50, choices=MODEL_TYPE_CHOICES, verbose_name='模型类型')
    version = models.CharField(max_length=30, verbose_name='版本号')
    
    parameters_encrypted = models.TextField(verbose_name='加密的模型参数（Base64）')
    parameters_hash = models.CharField(max_length=64, verbose_name='参数SHA256哈希')
    
    aggregation_algorithm = models.CharField(max_length=20, choices=AGGREGATION_ALGORITHM_CHOICES, default='fedavg', verbose_name='聚合算法')
    
    training_round = models.IntegerField(default=0, verbose_name='训练轮次')
    clients_participated = models.IntegerField(default=0, verbose_name='参与客户端数')
    total_samples = models.IntegerField(default=0, verbose_name='总样本数')
    
    is_active = models.BooleanField(default=True, verbose_name='是否当前活跃版本')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    description = models.TextField(blank=True, null=True, verbose_name='描述')
    
    class Meta:
        db_table = 'fl_global_models'
        verbose_name = '全局模型'
        verbose_name_plural = '全局模型'
        ordering = ['-training_round', '-created_at']
        unique_together = ['model_type', 'version']
    
    def __str__(self):
        return f'{self.get_model_type_display()} - v{self.version} (轮次 {self.training_round})'
    
    def get_parameters(self) -> dict:
        """获取解密后的模型参数"""
        import base64
        try:
            decoded = base64.b64decode(self.parameters_encrypted)
            return json.loads(decoded.decode('utf-8'))
        except:
            return {}
    
    def set_parameters(self, params: dict):
        """设置并加密模型参数"""
        import base64
        import hashlib
        
        json_str = json.dumps(params, ensure_ascii=False)
        self.parameters_encrypted = base64.b64encode(json_str.encode('utf-8')).decode('ascii')
        self.parameters_hash = hashlib.sha256(json_str.encode()).hexdigest()


class ClientUpdate(models.Model):
    """
    客户端模型更新记录
    
    记录客户端提交的模型更新
    """
    
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('aggregated', '已聚合'),
        ('rejected', '已拒绝'),
    ]
    
    client = models.ForeignKey(GymClient, on_delete=models.CASCADE, related_name='updates', verbose_name='客户端')
    global_model = models.ForeignKey(GlobalModel, on_delete=models.SET_NULL, blank=True, null=True, related_name='client_updates', verbose_name='关联全局模型')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    
    model_version = models.CharField(max_length=30, verbose_name='模型版本')
    parameters_encrypted = models.TextField(verbose_name='加密的参数更新（Base64）')
    parameters_hash = models.CharField(max_length=64, verbose_name='参数哈希')
    
    sample_count = models.IntegerField(default=0, verbose_name='训练样本数')
    epochs_trained = models.IntegerField(default=0, verbose_name='训练轮数')
    
    privacy_budget_used = models.FloatField(default=0.0, verbose_name='已使用隐私预算')
    
    submitted_at = models.DateTimeField(auto_now_add=True, verbose_name='提交时间')
    aggregated_at = models.DateTimeField(blank=True, null=True, verbose_name='聚合时间')
    
    rejection_reason = models.TextField(blank=True, null=True, verbose_name='拒绝原因')
    
    class Meta:
        db_table = 'fl_client_updates'
        verbose_name = '客户端更新'
        verbose_name_plural = '客户端更新'
        ordering = ['-submitted_at']
    
    def __str__(self):
        return f'{self.client.client_id} - {self.submitted_at}'
    
    def get_parameters(self) -> dict:
        """获取解密后的参数"""
        import base64
        try:
            decoded = base64.b64decode(self.parameters_encrypted)
            return json.loads(decoded.decode('utf-8'))
        except:
            return {}
    
    def set_parameters(self, params: dict):
        """设置并加密参数"""
        import base64
        import hashlib
        
        json_str = json.dumps(params, ensure_ascii=False)
        self.parameters_encrypted = base64.b64encode(json_str.encode('utf-8')).decode('ascii')
        self.parameters_hash = hashlib.sha256(json_str.encode()).hexdigest()


class TrainingRound(models.Model):
    """
    训练轮次记录
    
    记录每一轮联邦学习训练的详细信息
    """
    
    round_number = models.IntegerField(verbose_name='轮次编号')
    model_type = models.CharField(max_length=50, verbose_name='模型类型')
    
    started_at = models.DateTimeField(auto_now_add=True, verbose_name='开始时间')
    completed_at = models.DateTimeField(blank=True, null=True, verbose_name='完成时间')
    
    min_clients_required = models.IntegerField(default=2, verbose_name='最小客户端数')
    max_clients_allowed = models.IntegerField(default=10, verbose_name='最大客户端数')
    
    clients_participated = models.ManyToManyField(GymClient, related_name='participated_rounds', verbose_name='参与客户端')
    client_updates = models.ManyToManyField(ClientUpdate, related_name='training_rounds', verbose_name='客户端更新')
    
    old_model_version = models.CharField(max_length=30, verbose_name='旧版本号')
    new_model_version = models.CharField(max_length=30, verbose_name='新版本号')
    
    total_samples = models.IntegerField(default=0, verbose_name='总样本数')
    
    is_completed = models.BooleanField(default=False, verbose_name='是否完成')
    
    round_details = models.JSONField(blank=True, null=True, verbose_name='轮次详情（JSON）')
    
    class Meta:
        db_table = 'fl_training_rounds'
        verbose_name = '训练轮次'
        verbose_name_plural = '训练轮次'
        ordering = ['-round_number']
        unique_together = ['model_type', 'round_number']
    
    def __str__(self):
        return f'轮次 {self.round_number} - {self.model_type}'


class FederatedLearningStats(models.Model):
    """
    联邦学习统计数据
    
    用于监控和报表
    """
    
    stats_date = models.DateField(unique=True, verbose_name='统计日期')
    
    total_clients = models.IntegerField(default=0, verbose_name='总客户端数')
    active_clients = models.IntegerField(default=0, verbose_name='活跃客户端数')
    
    total_updates = models.IntegerField(default=0, verbose_name='总更新数')
    updates_today = models.IntegerField(default=0, verbose_name='今日更新数')
    
    total_rounds = models.IntegerField(default=0, verbose_name='总训练轮次')
    rounds_today = models.IntegerField(default=0, verbose_name='今日轮次')
    
    total_samples = models.BigIntegerField(default=0, verbose_name='总训练样本数')
    samples_today = models.IntegerField(default=0, verbose_name='今日样本数')
    
    model_metrics = models.JSONField(blank=True, null=True, verbose_name='模型指标（JSON）')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        db_table = 'fl_stats'
        verbose_name = '联邦学习统计'
        verbose_name_plural = '联邦学习统计'
        ordering = ['-stats_date']
    
    def __str__(self):
        return f'{self.stats_date} - 联邦学习统计'
