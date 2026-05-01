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

鲁棒性增强（针对长春复杂网络环境）：
- 超时控制机制
- 严格的参数校验
- 异常捕获与容错
- 部分客户端失败时继续聚合
"""

import logging
import json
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
    create_fl_server, ModelType, PrivacyLevel, AggregationAlgorithm,
    FedAvgAggregator, ModelParameters
)
from federated_learning.robust_aggregator import (
    RobustAggregator, create_robust_aggregator,
    validate_parameters, ValidationErrorCode
)
from accounts.permissions import HasAnyPermission

logger = logging.getLogger(__name__)

AGGREGATION_TIMEOUT_SECONDS = 300
MAX_PARAM_SIZE_BYTES = 50 * 1024 * 1024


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
        
        【鲁棒性增强】
        - 严格的参数格式校验
        - 数据大小限制
        - 数值范围检查
        - 完整的错误日志
        """
        client_id = request.data.get('client_id')
        model_version = request.data.get('model_version')
        parameters = request.data.get('parameters')
        sample_count = request.data.get('sample_count', 0)
        epochs_trained = request.data.get('epochs_trained', 0)
        privacy_budget_used = request.data.get('privacy_budget_used', 0.0)
        
        validation_errors = []
        
        if not client_id:
            validation_errors.append({
                'code': ValidationErrorCode.MISSING_FIELD.value,
                'message': '缺少 client_id 字段',
                'field': 'client_id'
            })
        
        if not model_version:
            validation_errors.append({
                'code': ValidationErrorCode.MISSING_FIELD.value,
                'message': '缺少 model_version 字段',
                'field': 'model_version'
            })
        
        if parameters is None:
            validation_errors.append({
                'code': ValidationErrorCode.MISSING_FIELD.value,
                'message': '缺少 parameters 字段',
                'field': 'parameters'
            })
        
        if validation_errors:
            logger.warning(
                f"模型更新提交失败 - 缺少必填字段: "
                f"{[e['field'] for e in validation_errors]}"
            )
            return Response(
                {
                    'success': False,
                    'errors': validation_errors,
                    'message': '请求参数不完整'
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            client = GymClient.objects.get(
                client_id=client_id,
                is_active=True
            )
        except GymClient.DoesNotExist:
            logger.warning(f"客户端不存在或未激活: {client_id}")
            return Response(
                {
                    'success': False,
                    'error': '客户端不存在或未激活',
                    'client_id': client_id
                },
                status=status.HTTP_404_NOT_FOUND
            )
        
        if parameters is not None:
            try:
                param_size = len(json.dumps(parameters).encode('utf-8'))
                if param_size > MAX_PARAM_SIZE_BYTES:
                    logger.warning(
                        f"客户端 {client_id} 提交的参数过大: "
                        f"{param_size} 字节 > 限制 {MAX_PARAM_SIZE_BYTES} 字节"
                    )
                    return Response(
                        {
                            'success': False,
                            'error': '参数数据过大',
                            'size_bytes': param_size,
                            'max_allowed_bytes': MAX_PARAM_SIZE_BYTES,
                            'recommendation': (
                                '请检查模型参数是否包含不必要的数据。'
                                '联邦学习只需要传递模型权重，不应该包含任何训练数据。'
                            )
                        },
                        status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
                    )
            except Exception as e:
                logger.warning(f"参数大小检查异常: {e}")
        
        if parameters is not None:
            validation_result = validate_parameters(
                parameters,
                sample_count=sample_count,
                epochs_trained=epochs_trained,
                strict_mode=True
            )
            
            if not validation_result.is_valid:
                logger.error(
                    f"客户端 {client_id} 参数校验失败: "
                    f"{validation_result.error_count} 个错误"
                )
                
                for error in validation_result.errors:
                    logger.error(f"  - {error['code']}: {error['message']}")
                
                return Response(
                    {
                        'success': False,
                        'error': '参数校验失败',
                        'validation_errors': validation_result.errors,
                        'validation_warnings': validation_result.warnings,
                        'recommendation': (
                            '请检查模型参数格式。常见问题：'
                            '1. 包含 NaN 或 Infinity 值'
                            '2. 参数结构不完整'
                            '3. 数值超出合理范围'
                        )
                    },
                    status=status.HTTP_422_UNPROCESSABLE_ENTITY
                )
            
            if validation_result.warnings:
                logger.info(
                    f"客户端 {client_id} 参数有 {validation_result.warning_count} 个警告"
                )
        
        try:
            with transaction.atomic():
                update = ClientUpdate(
                    client=client,
                    model_version=model_version,
                    sample_count=sample_count,
                    epochs_trained=epochs_trained,
                    privacy_budget_used=privacy_budget_used,
                    status='pending',
                )
                update.set_parameters(parameters)
                update.save()
                
                client.total_updates_contributed += 1
                client.total_samples_trained += update.sample_count
                client.mark_active()
                
                pending_updates = ClientUpdate.objects.filter(status='pending').count()
                
                logger.info(
                    f"客户端 {client.client_id} 提交模型更新成功. "
                    f"样本数: {update.sample_count}, "
                    f"训练轮数: {update.epochs_trained}, "
                    f"当前待聚合更新数: {pending_updates}"
                )
                
                response_data = {
                    'success': True,
                    'update_id': update.id,
                    'message': '模型更新已接收',
                    'pending_updates': pending_updates,
                    'queued_for_aggregation': pending_updates >= 2,
                }
                
                if validation_result and validation_result.warnings:
                    response_data['validation_warnings'] = validation_result.warnings
                
                return Response(response_data)
                
        except Exception as e:
            logger.error(f"提交模型更新失败: {e}", exc_info=True)
            return Response(
                {
                    'success': False,
                    'error': '服务器内部错误',
                    'error_detail': str(e) if settings.DEBUG else None
                },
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
        
        【鲁棒性增强（针对长春复杂网络环境）】
        1. 超时控制机制：自动剔除未在规定时间内提交的客户端
        2. 参数校验：聚合前过滤格式错误或数据异常的更新
        3. 异常容错：部分客户端异常不影响整体聚合
        4. 部分聚合：允许使用有效客户端完成聚合
        """
        model_type = request.data.get('model_type', 'pose_estimation')
        min_clients = request.data.get('min_clients', 2)
        max_clients = request.data.get('max_clients', 10)
        timeout_seconds = request.data.get('timeout_seconds', AGGREGATION_TIMEOUT_SECONDS)
        allow_partial_aggregation = request.data.get('allow_partial_aggregation', True)
        
        pending_updates = ClientUpdate.objects.filter(
            status='pending'
        ).select_related('client').order_by('submitted_at')
        
        total_pending = pending_updates.count()
        
        logger.info(
            f"开始模型聚合: "
            f"model_type={model_type}, "
            f"min_clients={min_clients}, "
            f"max_clients={max_clients}, "
            f"timeout={timeout_seconds}s, "
            f"total_pending={total_pending}"
        )
        
        if total_pending < min_clients:
            return Response({
                'success': False,
                'message': f'待聚合更新不足: 需要 {min_clients}，实际 {total_pending}',
                'pending_count': total_pending,
                'min_required': min_clients,
            })
        
        try:
            latest_model = GlobalModel.objects.filter(
                model_type=model_type,
                is_active=True
            ).latest('training_round')
        except GlobalModel.DoesNotExist:
            logger.error(f"未找到类型为 {model_type} 的活跃模型")
            return Response(
                {'error': f'未找到类型为 {model_type} 的活跃模型'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        robust_aggregator = create_robust_aggregator(
            min_clients=min_clients,
            max_clients=max_clients,
            timeout_seconds=timeout_seconds,
            strict_validation=True,
            allow_partial_aggregation=allow_partial_aggregation,
        )
        
        robust_aggregator.start_aggregation_round()
        
        client_updates_list = []
        expected_client_ids = []
        
        for update in pending_updates:
            client_id = update.client.client_id if update.client else f'unknown_{update.id}'
            expected_client_ids.append(client_id)
            
            try:
                parameters = update.get_parameters()
            except Exception as e:
                logger.error(f"无法解析客户端 {client_id} 的参数: {e}")
                parameters = {}
            
            client_updates_list.append({
                'client_id': client_id,
                'update_id': update.id,
                'parameters': parameters,
                'sample_count': update.sample_count,
                'epochs_trained': update.epochs_trained,
                'submitted_at': update.submitted_at.isoformat() if update.submitted_at else None,
                'model_version': update.model_version,
            })
        
        def actual_aggregation_func(valid_updates):
            """实际的聚合函数"""
            if not valid_updates:
                return None
            
            client_parameters = []
            valid_update_objects = []
            
            for update_data in valid_updates:
                update_obj = None
                for pending in pending_updates:
                    if pending.id == update_data.get('update_id'):
                        update_obj = pending
                        break
                
                if update_obj is None:
                    continue
                
                try:
                    params = ModelParameters(
                        model_type=ModelType(model_type),
                        version=update_data.get('model_version', 'unknown'),
                        parameters=update_data['parameters'],
                        sample_count=update_data.get('sample_count', 0),
                        client_id=update_data.get('client_id'),
                    )
                    client_parameters.append(params)
                    valid_update_objects.append(update_obj)
                except Exception as e:
                    logger.warning(f"创建 ModelParameters 失败: {e}")
                    continue
            
            if not client_parameters:
                return None
            
            aggregator = FedAvgAggregator(
                min_clients=len(client_parameters),
                privacy_level=PrivacyLevel.HIGH
            )
            
            try:
                aggregated = aggregator.aggregate(client_parameters)
                return {
                    'aggregated_model': aggregated,
                    'valid_updates': valid_update_objects,
                    'client_count': len(client_parameters),
                }
            except Exception as e:
                logger.error(f"FedAvg 聚合失败: {e}")
                raise
        
        aggregation_result = robust_aggregator.perform_safe_aggregation(
            all_client_updates=client_updates_list,
            expected_client_ids=expected_client_ids,
            aggregator_func=actual_aggregation_func,
        )
        
        round_status = robust_aggregator.timeout_manager.get_round_status()
        exclusion_stats = robust_aggregator.get_exclusion_stats()
        
        if not aggregation_result['success']:
            logger.warning(f"聚合失败: {aggregation_result['message']}")
            
            return Response({
                'success': False,
                'message': aggregation_result['message'],
                'round_status': round_status,
                'stats': aggregation_result['stats'],
                'exclusion_details': aggregation_result['exclusion_details'],
                'exclusion_stats': exclusion_stats,
            })
        
        aggregated_data = aggregation_result['aggregated_result']
        
        if aggregated_data is None:
            return Response({
                'success': False,
                'message': '聚合结果为空',
                'round_status': round_status,
                'stats': aggregation_result['stats'],
            })
        
        valid_updates = aggregated_data['valid_updates']
        aggregated_model = aggregated_data['aggregated_model']
        
        new_round_number = latest_model.training_round + 1
        parts = latest_model.version.split('.')
        if len(parts) >= 3:
            new_version = f"{parts[0]}.{parts[1]}.{int(parts[2]) + 1}"
        else:
            new_version = f"{latest_model.version}.{new_round_number}"
        
        try:
            with transaction.atomic():
                latest_model.is_active = False
                latest_model.save()
                
                new_model = GlobalModel(
                    model_type=model_type,
                    version=new_version,
                    training_round=new_round_number,
                    clients_participated=len(valid_updates),
                    total_samples=sum(u.sample_count for u in valid_updates),
                    is_active=True,
                    description=f'聚合轮次 {new_round_number} - FedAvg (鲁棒性聚合)',
                )
                new_model.set_parameters(aggregated_model.parameters)
                new_model.save()
                
                training_round = TrainingRound(
                    round_number=new_round_number,
                    model_type=model_type,
                    min_clients_required=min_clients,
                    max_clients_allowed=max_clients,
                    old_model_version=latest_model.version,
                    new_model_version=new_version,
                    total_samples=sum(u.sample_count for u in valid_updates),
                    is_completed=True,
                    completed_at=timezone.now(),
                    round_details={
                        'timeout_seconds': timeout_seconds,
                        'allow_partial_aggregation': allow_partial_aggregation,
                        'round_status': round_status,
                        'exclusion_stats': exclusion_stats,
                        'original_pending_count': total_pending,
                        'valid_count': len(valid_updates),
                    }
                )
                training_round.save()
                
                for update in valid_updates:
                    update.status = 'aggregated'
                    update.aggregated_at = timezone.now()
                    update.global_model = new_model
                    update.save()
                
                training_round.client_updates.set(valid_updates)
                
                excluded_count = total_pending - len(valid_updates)
                if excluded_count > 0:
                    logger.info(
                        f"聚合完成，排除了 {excluded_count} 个异常/超时客户端. "
                        f"原因统计: {exclusion_stats.get('common_reasons', {})}"
                    )
                
                logger.info(
                    f"鲁棒性聚合完成: "
                    f"轮次 {new_round_number}, "
                    f"版本 {new_version}, "
                    f"有效客户端 {len(valid_updates)}, "
                    f"总样本数 {sum(u.sample_count for u in valid_updates)}"
                )
                
                return Response({
                    'success': True,
                    'round_number': new_round_number,
                    'old_version': latest_model.version,
                    'new_version': new_version,
                    'clients_participated': len(valid_updates),
                    'total_samples': sum(u.sample_count for u in valid_updates),
                    'message': f'聚合完成，新版本: {new_version}',
                    'robustness_info': {
                        'original_pending_count': total_pending,
                        'valid_count': len(valid_updates),
                        'excluded_count': excluded_count,
                        'round_status': round_status,
                        'exclusion_stats': exclusion_stats,
                        'exclusion_details': aggregation_result['exclusion_details'],
                    },
                })
                
        except Exception as e:
            logger.error(f"保存聚合结果失败: {e}", exc_info=True)
            return Response(
                {
                    'success': False,
                    'error': '保存聚合结果失败',
                    'error_detail': str(e) if settings.DEBUG else None,
                    'round_status': round_status,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['post'], url_path='reject-invalid-updates')
    def reject_invalid_updates(self, request):
        """
        手动拒绝无效的客户端更新
        
        用于管理员手动清理格式错误或异常的更新
        """
        model_type = request.data.get('model_type', 'pose_estimation')
        update_ids = request.data.get('update_ids', [])
        reason = request.data.get('reason', '手动拒绝')
        
        if not update_ids:
            return Response(
                {'error': '请提供 update_ids 列表'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        updates = ClientUpdate.objects.filter(
            id__in=update_ids,
            status='pending'
        )
        
        rejected_count = 0
        for update in updates:
            update.status = 'rejected'
            update.rejection_reason = reason
            update.save()
            rejected_count += 1
        
        logger.warning(
            f"手动拒绝了 {rejected_count} 个客户端更新. "
            f"原因: {reason}"
        )
        
        return Response({
            'success': True,
            'message': f'已拒绝 {rejected_count} 个更新',
            'rejected_count': rejected_count,
            'reason': reason,
        })
    
    @action(detail=False, methods=['get'], url_path='aggregation-status')
    def get_aggregation_status(self, request):
        """
        获取聚合状态信息
        
        用于监控当前待聚合更新的状态
        """
        model_type = request.query_params.get('model_type', 'pose_estimation')
        
        pending_updates = ClientUpdate.objects.filter(
            status='pending'
        ).select_related('client')
        
        total_pending = pending_updates.count()
        
        recent_updates = []
        for update in pending_updates[:20]:
            recent_updates.append({
                'update_id': update.id,
                'client_id': update.client.client_id if update.client else None,
                'gym_name': update.client.gym_name if update.client else None,
                'sample_count': update.sample_count,
                'epochs_trained': update.epochs_trained,
                'model_version': update.model_version,
                'submitted_at': update.submitted_at.isoformat() if update.submitted_at else None,
            })
        
        try:
            latest_model = GlobalModel.objects.filter(
                model_type=model_type,
                is_active=True
            ).latest('training_round')
            
            current_version = latest_model.version
            current_round = latest_model.training_round
        except GlobalModel.DoesNotExist:
            current_version = None
            current_round = None
        
        return Response({
            'model_type': model_type,
            'current_version': current_version,
            'current_round': current_round,
            'pending_updates': {
                'count': total_pending,
                'recent': recent_updates,
            },
            'recommended_action': (
                '可以执行聚合' if total_pending >= 2 else 
                f'等待更多客户端更新 (当前: {total_pending}, 需要: 2)'
            ),
            'robustness_config': {
                'default_timeout_seconds': AGGREGATION_TIMEOUT_SECONDS,
                'max_param_size_bytes': MAX_PARAM_SIZE_BYTES,
                'allow_partial_aggregation': True,
            },
        })
