"""
联邦学习视图层

核心端点：
1. 客户端管理：注册、状态查询
2. 模型管理：下载全局模型
3. 更新提交：提交本地模型更新
4. 聚合管理：执行模型聚合
5. 统计查询：联邦学习统计

隐私保护保证：
- 只传输模型参数/梯度，不传输原始数据
- 模型参数加密存储
- 可选差分隐私保护
"""

import logging
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from django.utils import timezone
from django.db import transaction

from federated_learning.models import (
    GymClient, GlobalModel, ClientUpdate, TrainingRound, FederatedLearningStats
)
from federated_learning.serializers import (
    GymClientSerializer, GymClientCreateSerializer,
    GlobalModelSerializer, GlobalModelDetailSerializer,
    ClientUpdateSerializer, ClientUpdateCreateSerializer,
    TrainingRoundSerializer, FederatedLearningStatsSerializer,
    ModelDownloadSerializer, UpdateSubmissionResponseSerializer,
    AggregationResultSerializer
)
from federated_learning import (
    create_fl_server, ModelType, PrivacyLevel, AggregationAlgorithm
)
from accounts.permissions import HasAnyPermission

logger = logging.getLogger(__name__)


class GymClientViewSet(viewsets.ModelViewSet):
    """健身房联邦学习客户端管理"""
    
    queryset = GymClient.objects.all().order_by('-registered_at')
    serializer_class = GymClientSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['gym_id', 'privacy_level', 'is_active']
    search_fields = ['client_id', 'gym_id', 'gym_name']
    ordering_fields = ['registered_at', 'last_active_at', 'total_updates_contributed']
    
    def get_serializer_class(self):
        if self.action == 'create':
            return GymClientCreateSerializer
        return GymClientSerializer
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.IsAuthenticated]
        else:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['fl_client_manage']
        return [permission() for permission in permission_classes]
    
    def perform_create(self, serializer):
        instance = serializer.save()
        logger.info(f"新联邦学习客户端注册: {instance.client_id} (健身房: {instance.gym_id})")
    
    @action(detail=True, methods=['post'], url_path='heartbeat')
    def heartbeat(self, request, pk=None):
        """客户端心跳"""
        client = self.get_object()
        client.mark_active()
        
        return Response({
            'message': '心跳已接收',
            'client_id': client.client_id,
            'timestamp': timezone.now().isoformat()
        })
    
    @action(detail=True, methods=['get'], url_path='stats')
    def get_client_stats(self, request, pk=None):
        """获取客户端统计"""
        client = self.get_object()
        
        updates = ClientUpdate.objects.filter(client=client)
        
        stats = {
            'client_id': client.client_id,
            'gym_id': client.gym_id,
            'gym_name': client.gym_name,
            'privacy_level': client.privacy_level,
            'registered_at': client.registered_at,
            'last_active_at': client.last_active_at,
            'total_updates': updates.count(),
            'aggregated_updates': updates.filter(status='aggregated').count(),
            'total_samples_trained': client.total_samples_trained,
        }
        
        return Response(stats)


class GlobalModelViewSet(viewsets.ReadOnlyModelViewSet):
    """全局模型管理（只读，管理员可通过其他方式操作）"""
    
    queryset = GlobalModel.objects.all().order_by('-training_round', '-created_at')
    serializer_class = GlobalModelSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['model_type', 'is_active']
    search_fields = ['version', 'description']
    ordering_fields = ['training_round', 'created_at', 'clients_participated']
    
    def get_permissions(self):
        return [permissions.IsAuthenticated()]
    
    def get_serializer_class(self):
        if self.action == 'retrieve' and self.request.query_params.get('include_params', '').lower() == 'true':
            return GlobalModelDetailSerializer
        return GlobalModelSerializer
    
    @action(detail=False, methods=['get'], url_path='latest')
    def get_latest_model(self, request):
        """获取最新的全局模型"""
        model_type = request.query_params.get('model_type', 'pose_estimation')
        
        try:
            latest_model = GlobalModel.objects.filter(
                model_type=model_type,
                is_active=True
            ).latest('training_round')
        except GlobalModel.DoesNotExist:
            return Response(
                {'error': f'未找到类型为 {model_type} 的活跃模型'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        return Response({
            'model_type': latest_model.model_type,
            'version': latest_model.version,
            'training_round': latest_model.training_round,
            'parameters': latest_model.get_parameters(),
            'parameters_hash': latest_model.parameters_hash,
            'created_at': latest_model.created_at.isoformat(),
        })
    
    @action(detail=False, methods=['get'], url_path='download')
    def download_model(self, request):
        """
        下载全局模型（供客户端使用）
        
        【隐私保护】
        - 仅返回模型参数，不包含任何训练数据
        - 参数已加密存储
        """
        model_type = request.query_params.get('model_type', 'pose_estimation')
        
        try:
            latest_model = GlobalModel.objects.filter(
                model_type=model_type,
                is_active=True
            ).latest('training_round')
        except GlobalModel.DoesNotExist:
            return Response(
                {'error': f'未找到类型为 {model_type} 的活跃模型'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        response_data = {
            'model_type': latest_model.model_type,
            'version': latest_model.version,
            'parameters': latest_model.get_parameters(),
            'parameters_hash': latest_model.parameters_hash,
            'training_round': latest_model.training_round,
            'clients_participated': latest_model.clients_participated,
            'total_samples': latest_model.total_samples,
        }
        
        return Response(response_data)


class ClientUpdateViewSet(viewsets.ModelViewSet):
    """客户端模型更新管理"""
    
    queryset = ClientUpdate.objects.all().order_by('-submitted_at')
    serializer_class = ClientUpdateSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['client', 'status', 'model_version']
    ordering_fields = ['submitted_at', 'sample_count', 'epochs_trained']
    
    def get_permissions(self):
        if self.action == 'create':
            permission_classes = [permissions.IsAuthenticated]
        else:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['fl_update_manage']
        return [permission() for permission in permission_classes]
    
    @action(detail=False, methods=['post'], url_path='submit')
    def submit_update(self, request):
        """
        提交模型更新
        
        【隐私保护核心】
        1. 仅接收模型参数/梯度，不接收任何原始训练数据
        2. 校验客户端身份
        3. 存储加密的参数
        4. 触发聚合检查
        """
        serializer = ClientUpdateCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        validated_data = serializer.validated_data
        
        try:
            client = GymClient.objects.get(
                client_id=validated_data['client_id'],
                is_active=True
            )
        except GymClient.DoesNotExist:
            return Response(
                {'error': '客户端不存在或未激活'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        try:
            with transaction.atomic():
                update = ClientUpdate(
                    client=client,
                    model_version=validated_data['model_version'],
                    sample_count=validated_data.get('sample_count', 0),
                    epochs_trained=validated_data.get('epochs_trained', 0),
                    privacy_budget_used=validated_data.get('privacy_budget_used', 0.0),
                    status='pending',
                )
                update.set_parameters(validated_data['parameters'])
                update.save()
                
                client.total_updates_contributed += 1
                client.total_samples_trained += update.sample_count
                client.mark_active()
                
                pending_updates = ClientUpdate.objects.filter(status='pending').count()
                
                logger.info(
                    f"客户端 {client.client_id} 提交模型更新成功. "
                    f"样本数: {update.sample_count}, "
                    f"当前待聚合更新数: {pending_updates}"
                )
                
                return Response({
                    'success': True,
                    'update_id': update.id,
                    'message': '模型更新已接收',
                    'pending_updates': pending_updates,
                    'queued_for_aggregation': pending_updates >= 2,
                })
                
        except Exception as e:
            logger.error(f"提交模型更新失败: {e}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class TrainingRoundViewSet(viewsets.ReadOnlyModelViewSet):
    """训练轮次管理（只读）"""
    
    queryset = TrainingRound.objects.all().order_by('-round_number')
    serializer_class = TrainingRoundSerializer
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['model_type', 'is_completed']
    ordering_fields = ['round_number', 'started_at', 'completed_at']
    
    def get_permissions(self):
        return [permissions.IsAuthenticated()]


class FederatedLearningStatsViewSet(viewsets.ReadOnlyModelViewSet):
    """联邦学习统计"""
    
    queryset = FederatedLearningStats.objects.all().order_by('-stats_date')
    serializer_class = FederatedLearningStatsSerializer
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    ordering_fields = ['stats_date']
    
    def get_permissions(self):
        permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
        self.permission_codes = ['fl_stats_view']
        return [permission() for permission in permission_classes]
    
    @action(detail=False, methods=['get'], url_path='summary')
    def get_summary(self, request):
        """获取联邦学习统计摘要"""
        total_clients = GymClient.objects.count()
        active_clients = GymClient.objects.filter(is_active=True).count()
        
        total_models = GlobalModel.objects.count()
        active_models = GlobalModel.objects.filter(is_active=True).count()
        
        total_updates = ClientUpdate.objects.count()
        aggregated_updates = ClientUpdate.objects.filter(status='aggregated').count()
        pending_updates = ClientUpdate.objects.filter(status='pending').count()
        
        total_rounds = TrainingRound.objects.filter(is_completed=True).count()
        
        return Response({
            'clients': {
                'total': total_clients,
                'active': active_clients,
            },
            'models': {
                'total': total_models,
                'active': active_models,
            },
            'updates': {
                'total': total_updates,
                'aggregated': aggregated_updates,
                'pending': pending_updates,
            },
            'training_rounds': {
                'completed': total_rounds,
            },
            'privacy_note': (
                '联邦学习框架确保：\n'
                '1. 原始生物特征数据（帧图像、关键点坐标）绝不离开用户设备/本地健身房\n'
                '2. 仅传输模型参数/梯度，不传输任何原始训练数据\n'
                '3. 模型参数加密存储\n'
                '4. 可选差分隐私保护'
            )
        })


class FederatedLearningAdminViewSet(viewsets.ViewSet):
    """联邦学习管理视图（管理员专用）"""
    
    permission_classes = [permissions.IsAdminUser]
    
    @action(detail=False, methods=['post'], url_path='initialize-model')
    def initialize_model(self, request):
        """初始化全局模型"""
        model_type = request.data.get('model_type', 'pose_estimation')
        initial_version = request.data.get('version', '1.0.0')
        initial_parameters = request.data.get('parameters', {})
        
        if not initial_parameters:
            initial_parameters = {
                'layers': [],
                'weights': [],
                'biases': [],
            }
        
        try:
            model_type_enum = ModelType(model_type)
        except ValueError:
            return Response(
                {'error': f'无效的模型类型: {model_type}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        existing = GlobalModel.objects.filter(model_type=model_type, is_active=True).first()
        if existing:
            existing.is_active = False
            existing.save()
        
        new_model = GlobalModel(
            model_type=model_type,
            version=initial_version,
            training_round=0,
            is_active=True,
            description=f'初始化模型 - {model_type_enum.value}',
        )
        new_model.set_parameters(initial_parameters)
        new_model.save()
        
        return Response({
            'success': True,
            'message': f'模型 {model_type} 初始化成功',
            'model_id': new_model.id,
            'version': new_model.version,
        })
    
    @action(detail=False, methods=['post'], url_path='perform-aggregation')
    def perform_aggregation(self, request):
        """
        执行模型聚合
        
        使用 FedAvg 算法聚合待处理的客户端更新
        """
        model_type = request.data.get('model_type', 'pose_estimation')
        min_clients = request.data.get('min_clients', 2)
        max_clients = request.data.get('max_clients', 10)
        
        pending_updates = ClientUpdate.objects.filter(
            status='pending'
        ).select_related('client')
        
        if pending_updates.count() < min_clients:
            return Response({
                'success': False,
                'message': f'待聚合更新不足: 需要 {min_clients}，实际 {pending_updates.count()}',
                'pending_count': pending_updates.count(),
            })
        
        try:
            latest_model = GlobalModel.objects.filter(
                model_type=model_type,
                is_active=True
            ).latest('training_round')
        except GlobalModel.DoesNotExist:
            return Response(
                {'error': f'未找到类型为 {model_type} 的活跃模型'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        selected_updates = list(pending_updates[:max_clients])
        
        try:
            from federated_learning import FedAvgAggregator, PrivacyLevel, ModelParameters
            
            client_parameters = []
            for update in selected_updates:
                params = ModelParameters(
                    model_type=ModelType(model_type),
                    version=update.model_version,
                    parameters=update.get_parameters(),
                    sample_count=update.sample_count,
                    client_id=update.client.client_id if update.client else None,
                )
                client_parameters.append(params)
            
            aggregator = FedAvgAggregator(
                min_clients=min_clients,
                privacy_level=PrivacyLevel.HIGH
            )
            
            aggregated = aggregator.aggregate(client_parameters)
            
            new_round_number = latest_model.training_round + 1
            parts = latest_model.version.split('.')
            if len(parts) >= 3:
                new_version = f"{parts[0]}.{parts[1]}.{int(parts[2]) + 1}"
            else:
                new_version = f"{latest_model.version}.{new_round_number}"
            
            with transaction.atomic():
                latest_model.is_active = False
                latest_model.save()
                
                new_model = GlobalModel(
                    model_type=model_type,
                    version=new_version,
                    training_round=new_round_number,
                    clients_participated=len(selected_updates),
                    total_samples=sum(u.sample_count for u in selected_updates),
                    is_active=True,
                    description=f'聚合轮次 {new_round_number} - FedAvg',
                )
                new_model.set_parameters(aggregated.parameters)
                new_model.save()
                
                training_round = TrainingRound(
                    round_number=new_round_number,
                    model_type=model_type,
                    min_clients_required=min_clients,
                    max_clients_allowed=max_clients,
                    old_model_version=latest_model.version,
                    new_model_version=new_version,
                    total_samples=sum(u.sample_count for u in selected_updates),
                    is_completed=True,
                    completed_at=timezone.now(),
                )
                training_round.save()
                
                for update in selected_updates:
                    update.status = 'aggregated'
                    update.aggregated_at = timezone.now()
                    update.global_model = new_model
                    update.save()
                
                training_round.client_updates.set(selected_updates)
            
            return Response({
                'success': True,
                'round_number': new_round_number,
                'old_version': latest_model.version,
                'new_version': new_version,
                'clients_participated': len(selected_updates),
                'total_samples': sum(u.sample_count for u in selected_updates),
                'message': f'聚合完成，新版本: {new_version}',
            })
            
        except Exception as e:
            logger.error(f"模型聚合失败: {e}")
            return Response(
                {'error': f'聚合失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
