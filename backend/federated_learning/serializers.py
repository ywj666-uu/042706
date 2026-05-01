"""
联邦学习序列化器
"""

from rest_framework import serializers
from django.utils import timezone

from federated_learning.models import (
    GymClient, GlobalModel, ClientUpdate, TrainingRound, FederatedLearningStats
)


class GymClientSerializer(serializers.ModelSerializer):
    """健身房客户端序列化器"""
    
    class Meta:
        model = GymClient
        fields = [
            'id', 'client_id', 'gym_id', 'gym_name',
            'privacy_level', 'local_epochs', 'batch_size',
            'is_active', 'registered_at', 'last_active_at',
            'total_updates_contributed', 'total_samples_trained',
            'client_info'
        ]
        read_only_fields = ['id', 'registered_at', 'last_active_at']


class GymClientCreateSerializer(serializers.ModelSerializer):
    """创建客户端序列化器"""
    
    class Meta:
        model = GymClient
        fields = [
            'gym_id', 'gym_name', 'privacy_level',
            'local_epochs', 'batch_size', 'client_info'
        ]
    
    def create(self, validated_data):
        import uuid
        validated_data['client_id'] = f"client_{uuid.uuid4().hex[:12]}"
        return super().create(validated_data)


class GlobalModelSerializer(serializers.ModelSerializer):
    """全局模型序列化器"""
    
    model_type_display = serializers.CharField(source='get_model_type_display', read_only=True)
    aggregation_algorithm_display = serializers.CharField(
        source='get_aggregation_algorithm_display', 
        read_only=True
    )
    
    class Meta:
        model = GlobalModel
        fields = [
            'id', 'model_type', 'model_type_display',
            'version', 'parameters_hash',
            'aggregation_algorithm', 'aggregation_algorithm_display',
            'training_round', 'clients_participated', 'total_samples',
            'is_active', 'created_at', 'description'
        ]
        read_only_fields = ['id', 'created_at']


class GlobalModelDetailSerializer(serializers.ModelSerializer):
    """全局模型详情序列化器（包含参数）"""
    
    class Meta:
        model = GlobalModel
        fields = '__all__'
        read_only_fields = ['id', 'created_at']


class ClientUpdateSerializer(serializers.ModelSerializer):
    """客户端更新序列化器"""
    
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    client_gym_name = serializers.CharField(source='client.gym_name', read_only=True)
    
    class Meta:
        model = ClientUpdate
        fields = [
            'id', 'client', 'client_gym_name',
            'global_model', 'status', 'status_display',
            'model_version', 'parameters_hash',
            'sample_count', 'epochs_trained',
            'privacy_budget_used',
            'submitted_at', 'aggregated_at',
            'rejection_reason'
        ]
        read_only_fields = ['id', 'submitted_at', 'aggregated_at']


class ClientUpdateCreateSerializer(serializers.Serializer):
    """创建客户端更新序列化器"""
    
    client_id = serializers.CharField(max_length=64)
    model_version = serializers.CharField(max_length=30)
    parameters = serializers.JSONField()
    sample_count = serializers.IntegerField(default=0)
    epochs_trained = serializers.IntegerField(default=0)
    privacy_budget_used = serializers.FloatField(default=0.0)
    
    def validate_client_id(self, value):
        from federated_learning.models import GymClient
        try:
            GymClient.objects.get(client_id=value, is_active=True)
        except GymClient.DoesNotExist:
            raise serializers.ValidationError("客户端不存在或未激活")
        return value


class TrainingRoundSerializer(serializers.ModelSerializer):
    """训练轮次序列化器"""
    
    model_type_display = serializers.CharField(source='get_model_type_display', read_only=True)
    
    class Meta:
        model = TrainingRound
        fields = [
            'id', 'round_number', 'model_type', 'model_type_display',
            'started_at', 'completed_at',
            'min_clients_required', 'max_clients_allowed',
            'old_model_version', 'new_model_version',
            'total_samples', 'is_completed',
            'round_details'
        ]
        read_only_fields = ['id', 'started_at', 'completed_at']


class FederatedLearningStatsSerializer(serializers.ModelSerializer):
    """联邦学习统计序列化器"""
    
    class Meta:
        model = FederatedLearningStats
        fields = '__all__'


class ModelDownloadSerializer(serializers.Serializer):
    """模型下载响应序列化器"""
    
    model_type = serializers.CharField()
    version = serializers.CharField()
    parameters = serializers.JSONField()
    parameters_hash = serializers.CharField()
    training_round = serializers.IntegerField()


class UpdateSubmissionResponseSerializer(serializers.Serializer):
    """更新提交响应序列化器"""
    
    success = serializers.BooleanField()
    update_id = serializers.IntegerField(required=False)
    message = serializers.CharField()
    queued_for_aggregation = serializers.BooleanField(default=False)


class AggregationResultSerializer(serializers.Serializer):
    """聚合结果序列化器"""
    
    round_number = serializers.IntegerField()
    success = serializers.BooleanField()
    new_version = serializers.CharField(required=False)
    clients_participated = serializers.IntegerField(default=0)
    total_samples = serializers.IntegerField(default=0)
    message = serializers.CharField()
