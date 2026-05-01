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

高级自适应功能：
- 自适应超时算法（根据网络波动动态调整）
- 优化的慢客户端检测（结合历史数据）
- 可配置校验规则（多场景预设）
- 高级降级策略（优先聚合快速客户端）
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
from federated_learning.adaptive_network import (
    get_network_assessor,
    get_performance_tracker,
    get_timeout_calculator,
    get_configurable_validator,
    get_degradation_strategy,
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
        
        【高级自适应】
        - 可配置校验规则（支持多场景预设）
        - 客户端性能追踪（用于后续优化）
        - 网络质量评估
        """
        start_time = timezone.now()
        
        client_id = request.data.get('client_id')
        model_version = request.data.get('model_version')
        parameters = request.data.get('parameters')
        sample_count = request.data.get('sample_count', 0)
        epochs_trained = request.data.get('epochs_trained', 0)
        privacy_budget_used = request.data.get('privacy_budget_used', 0.0)
        
        validation_preset = request.query_params.get('validation_preset', 'production_strict')
        recent_latencies = request.data.get('recent_latencies', [])
        
        performance_tracker = get_performance_tracker()
        network_assessor = get_network_assessor()
        configurable_validator = get_configurable_validator()
        
        try:
            configurable_validator.apply_preset(validation_preset)
        except Exception as e:
            logger.warning(f"应用校验预设失败: {validation_preset}, 错误: {e}")
        
        network_quality = network_assessor.assess_current_quality(
            recent_latencies=recent_latencies
        )
        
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
            
            end_time = timezone.now()
            response_time_ms = int((end_time - start_time).total_seconds() * 1000)
            performance_tracker.record_client_performance(
                client_id=client_id or 'unknown',
                response_time_ms=response_time_ms,
                success=False,
                network_quality=network_quality.get('quality'),
            )
            
            return Response(
                {
                    'success': False,
                    'errors': validation_errors,
                    'message': '请求参数不完整',
                    'network_quality': network_quality,
                    'validation_preset': validation_preset,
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
            
            end_time = timezone.now()
            response_time_ms = int((end_time - start_time).total_seconds() * 1000)
            performance_tracker.record_client_performance(
                client_id=client_id,
                response_time_ms=response_time_ms,
                success=False,
                network_quality=network_quality.get('quality'),
            )
            
            return Response(
                {
                    'success': False,
                    'error': '客户端不存在或未激活',
                    'client_id': client_id,
                    'network_quality': network_quality,
                },
                status=status.HTTP_404_NOT_FOUND
            )
        
        try:
            param_size = len(json.dumps(parameters).encode('utf-8'))
            
            current_rules = configurable_validator.get_current_rules()
            max_bytes = current_rules.get('parameter_size', {}).get('max_bytes', MAX_PARAM_SIZE_BYTES)
            
            if param_size > max_bytes:
                logger.warning(
                    f"客户端 {client_id} 提交的参数过大: "
                    f"{param_size} 字节 > 限制 {max_bytes} 字节"
                )
                
                end_time = timezone.now()
                response_time_ms = int((end_time - start_time).total_seconds() * 1000)
                performance_tracker.record_client_performance(
                    client_id=client_id,
                    response_time_ms=response_time_ms,
                    success=False,
                    update_size_bytes=param_size,
                    network_quality=network_quality.get('quality'),
                )
                
                return Response(
                    {
                        'success': False,
                        'error': '参数数据过大',
                        'size_bytes': param_size,
                        'max_allowed_bytes': max_bytes,
                        'validation_preset': validation_preset,
                        'recommendation': (
                            '请检查模型参数是否包含不必要的数据。'
                            '联邦学习只需要传递模型权重，不应该包含任何训练数据。'
                        )
                    },
                    status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
                )
        except Exception as e:
            logger.warning(f"参数大小检查异常: {e}")
            param_size = 0
        
        if parameters is not None:
            is_valid, validation_errors, validation_warnings = configurable_validator.validate(
                parameters,
                sample_count=sample_count,
                epochs_trained=epochs_trained,
            )
            
            if not is_valid:
                logger.error(
                    f"客户端 {client_id} 参数校验失败: "
                    f"{len(validation_errors)} 个错误"
                )
                
                for error in validation_errors:
                    logger.error(f"  - {error.get('code')}: {error.get('message')}")
                
                end_time = timezone.now()
                response_time_ms = int((end_time - start_time).total_seconds() * 1000)
                performance_tracker.record_client_performance(
                    client_id=client_id,
                    response_time_ms=response_time_ms,
                    success=False,
                    update_size_bytes=param_size,
                    network_quality=network_quality.get('quality'),
                )
                
                return Response(
                    {
                        'success': False,
                        'error': '参数校验失败',
                        'validation_errors': validation_errors,
                        'validation_warnings': validation_warnings,
                        'validation_preset': validation_preset,
                        'current_rules_summary': {
                            'parameter_size_max': current_rules.get('parameter_size', {}).get('max_bytes'),
                            'sample_count_min': current_rules.get('sample_count', {}).get('min'),
                            'sample_count_max': current_rules.get('sample_count', {}).get('max'),
                            'check_nan': current_rules.get('numeric_values', {}).get('check_nan'),
                            'check_infinity': current_rules.get('numeric_values', {}).get('check_infinity'),
                        },
                        'recommendation': (
                            '请检查模型参数格式。常见问题：'
                            '1. 包含 NaN 或 Infinity 值'
                            '2. 参数结构不完整'
                            '3. 数值超出合理范围'
                            '4. 可使用不同的 validation_preset 调整校验严格程度'
                        )
                    },
                    status=status.HTTP_422_UNPROCESSABLE_ENTITY
                )
            
            if validation_warnings:
                logger.info(
                    f"客户端 {client_id} 参数有 {len(validation_warnings)} 个警告"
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
                
                end_time = timezone.now()
                response_time_ms = int((end_time - start_time).total_seconds() * 1000)
                
                performance_tracker.record_client_performance(
                    client_id=client_id,
                    response_time_ms=response_time_ms,
                    success=True,
                    update_size_bytes=param_size,
                    network_quality=network_quality.get('quality'),
                )
                
                client_stats = performance_tracker.get_client_stats(client_id)
                
                is_slow_client, slow_client_details = performance_tracker.is_slow_client(
                    client_id=client_id,
                    current_response_time_ms=response_time_ms,
                )
                
                logger.info(
                    f"客户端 {client.client_id} 提交模型更新成功. "
                    f"样本数: {update.sample_count}, "
                    f"训练轮数: {update.epochs_trained}, "
                    f"响应时间: {response_time_ms}ms, "
                    f"当前待聚合更新数: {pending_updates}, "
                    f"是否为慢客户端: {is_slow_client}"
                )
                
                response_data = {
                    'success': True,
                    'update_id': update.id,
                    'message': '模型更新已接收',
                    'pending_updates': pending_updates,
                    'queued_for_aggregation': pending_updates >= 2,
                    'network_quality': network_quality,
                    'validation_preset': validation_preset,
                    'client_performance': {
                        'response_time_ms': response_time_ms,
                        'is_slow_client': is_slow_client,
                        'slow_client_details': slow_client_details if is_slow_client else None,
                        'historical_stats': {
                            'avg_response_time_ms': client_stats.get('avg_response_time_ms') if client_stats else None,
                            'success_rate': client_stats.get('success_rate') if client_stats else None,
                            'total_requests': client_stats.get('total_requests') if client_stats else None,
                        } if client_stats else None,
                    },
                }
                
                if validation_warnings:
                    response_data['validation_warnings'] = validation_warnings
                
                return Response(response_data)
                
        except Exception as e:
            logger.error(f"提交模型更新失败: {e}", exc_info=True)
            
            end_time = timezone.now()
            response_time_ms = int((end_time - start_time).total_seconds() * 1000)
            performance_tracker.record_client_performance(
                client_id=client_id,
                response_time_ms=response_time_ms,
                success=False,
                network_quality=network_quality.get('quality'),
            )
            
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
        
        【高级自适应增强】
        1. 自适应超时：根据网络质量动态调整超时阈值
        2. 多阶段降级策略：优先聚合快速客户端
        3. 客户端性能评估：基于历史数据综合判断
        4. 智能客户端选择：支持多种选择策略
        """
        aggregation_start = timezone.now()
        
        model_type = request.data.get('model_type', 'pose_estimation')
        min_clients = request.data.get('min_clients', 2)
        max_clients = request.data.get('max_clients', 10)
        base_timeout_seconds = request.data.get('timeout_seconds', AGGREGATION_TIMEOUT_SECONDS)
        allow_partial_aggregation = request.data.get('allow_partial_aggregation', True)
        
        selection_strategy = request.data.get('selection_strategy', 'balanced')
        recent_latencies = request.data.get('recent_latencies', [])
        
        network_assessor = get_network_assessor()
        timeout_calculator = get_timeout_calculator()
        performance_tracker = get_performance_tracker()
        degradation_strategy = get_degradation_strategy()
        
        network_quality = network_assessor.assess_current_quality(
            recent_latencies=recent_latencies
        )
        
        adaptive_timeout = timeout_calculator.calculate_adaptive_timeout(
            base_timeout_ms=base_timeout_seconds * 1000,
            network_quality=network_quality.get('quality'),
        )
        
        actual_timeout_seconds = adaptive_timeout['timeout_ms'] / 1000
        
        logger.info(
            f"【自适应聚合】网络质量评估: {network_quality.get('quality')}, "
            f"基准超时: {base_timeout_seconds}s, "
            f"自适应超时: {actual_timeout_seconds:.2f}s, "
            f"调整因子: {adaptive_timeout['total_factor']:.2f}"
        )
        
        pending_updates = ClientUpdate.objects.filter(
            status='pending'
        ).select_related('client').order_by('submitted_at')
        
        total_pending = pending_updates.count()
        
        logger.info(
            f"开始模型聚合: "
            f"model_type={model_type}, "
            f"min_clients={min_clients}, "
            f"max_clients={max_clients}, "
            f"timeout={actual_timeout_seconds:.2f}s, "
            f"total_pending={total_pending}"
        )
        
        if total_pending < min_clients:
            degradation_status = degradation_strategy.get_aggregation_status(
                available_count=total_pending,
                ideal_count=min_clients,
            )
            
            return Response({
                'success': False,
                'message': f'待聚合更新不足: 需要 {min_clients}，实际 {total_pending}',
                'pending_count': total_pending,
                'min_required': min_clients,
                'network_quality': network_quality,
                'adaptive_timeout_info': {
                    'base_timeout_seconds': base_timeout_seconds,
                    'actual_timeout_seconds': actual_timeout_seconds,
                    'total_factor': adaptive_timeout['total_factor'],
                },
                'degradation_status': degradation_status,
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
        
        client_updates_list = []
        
        for update in pending_updates:
            client_id = update.client.client_id if update.client else f'unknown_{update.id}'
            
            client_stats = performance_tracker.get_client_stats(client_id)
            
            avg_response_time = None
            success_rate = None
            if client_stats:
                avg_response_time = client_stats.get('avg_response_time_ms')
                success_rate = client_stats.get('success_rate')
            
            is_slow, slow_details = performance_tracker.is_slow_client(
                client_id=client_id,
                current_response_time_ms=avg_response_time,
            )
            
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
                'avg_response_time_ms': avg_response_time,
                'success_rate': success_rate,
                'is_slow_client': is_slow,
                'slow_client_details': slow_details,
            })
        
        fast_count = sum(1 for u in client_updates_list if not u['is_slow_client'])
        slow_count = sum(1 for u in client_updates_list if u['is_slow_client'])
        
        logger.info(
            f"客户端性能分析: 快速客户端 {fast_count}, 慢客户端 {slow_count}"
        )
        
        if fast_count >= min_clients:
            logger.info(f"快速客户端数量足够，将优先聚合快速客户端")
        
        selected_updates = degradation_strategy.select_optimal_clients(
            pending_updates=client_updates_list,
            strategy=selection_strategy,
        )
        
        logger.info(
            f"选择策略 '{selection_strategy}' 执行: "
            f"原始 {len(client_updates_list)} 个, "
            f"选择 {len(selected_updates)} 个"
        )
        
        degradation_status = degradation_strategy.get_aggregation_status(
            available_count=len(client_updates_list),
            ideal_count=min_clients,
            fast_count=fast_count,
        )
        
        logger.info(
            f"聚合状态: 阶段={degradation_status['current_phase']}, "
            f"是否就绪={degradation_status['can_aggregate']}"
        )
        
        robust_aggregator = create_robust_aggregator(
            min_clients=min(fast_count, min_clients) if fast_count >= min_clients else min_clients,
            max_clients=max_clients,
            timeout_seconds=actual_timeout_seconds,
            strict_validation=True,
            allow_partial_aggregation=allow_partial_aggregation,
        )
        
        robust_aggregator.start_aggregation_round()
        
        expected_client_ids = [u['client_id'] for u in selected_updates]
        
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
            all_client_updates=selected_updates,
            expected_client_ids=expected_client_ids,
            aggregator_func=actual_aggregation_func,
        )
        
        round_status = robust_aggregator.timeout_manager.get_round_status()
        exclusion_stats = robust_aggregator.get_exclusion_stats()
        
        if not aggregation_result['success']:
            logger.warning(f"聚合失败: {aggregation_result['message']}")
            
            aggregation_end = timezone.now()
            total_duration_ms = int((aggregation_end - aggregation_start).total_seconds() * 1000)
            
            return Response({
                'success': False,
                'message': aggregation_result['message'],
                'round_status': round_status,
                'stats': aggregation_result['stats'],
                'exclusion_details': aggregation_result['exclusion_details'],
                'exclusion_stats': exclusion_stats,
                'network_quality': network_quality,
                'adaptive_timeout_info': {
                    'base_timeout_seconds': base_timeout_seconds,
                    'actual_timeout_seconds': actual_timeout_seconds,
                    'total_factor': adaptive_timeout['total_factor'],
                },
                'degradation_status': degradation_status,
                'client_selection_info': {
                    'selection_strategy': selection_strategy,
                    'original_count': len(client_updates_list),
                    'selected_count': len(selected_updates),
                    'fast_client_count': fast_count,
                    'slow_client_count': slow_count,
                },
                'aggregation_duration_ms': total_duration_ms,
            })
        
        aggregated_data = aggregation_result['aggregated_result']
        
        if aggregated_data is None:
            return Response({
                'success': False,
                'message': '聚合结果为空',
                'round_status': round_status,
                'stats': aggregation_result['stats'],
                'network_quality': network_quality,
                'degradation_status': degradation_status,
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
                    description=f'聚合轮次 {new_round_number} - FedAvg (自适应鲁棒性聚合)',
                )
                new_model.set_parameters(aggregated_model.parameters)
                new_model.save()
                
                aggregation_end = timezone.now()
                total_duration_ms = int((aggregation_end - aggregation_start).total_seconds() * 1000)
                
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
                        'base_timeout_seconds': base_timeout_seconds,
                        'actual_timeout_seconds': actual_timeout_seconds,
                        'adaptive_factor': adaptive_timeout['total_factor'],
                        'allow_partial_aggregation': allow_partial_aggregation,
                        'selection_strategy': selection_strategy,
                        'round_status': round_status,
                        'exclusion_stats': exclusion_stats,
                        'original_pending_count': total_pending,
                        'selected_count': len(selected_updates),
                        'valid_count': len(valid_updates),
                        'fast_client_count': fast_count,
                        'slow_client_count': slow_count,
                        'network_quality': network_quality.get('quality'),
                        'degradation_phase': degradation_status.get('current_phase'),
                        'aggregation_duration_ms': total_duration_ms,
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
                    f"【自适应聚合完成】: "
                    f"轮次 {new_round_number}, "
                    f"版本 {new_version}, "
                    f"有效客户端 {len(valid_updates)}, "
                    f"总样本数 {sum(u.sample_count for u in valid_updates)}, "
                    f"耗时 {total_duration_ms}ms, "
                    f"网络质量 {network_quality.get('quality')}, "
                    f"降级阶段 {degradation_status.get('current_phase')}"
                )
                
                return Response({
                    'success': True,
                    'round_number': new_round_number,
                    'old_version': latest_model.version,
                    'new_version': new_version,
                    'clients_participated': len(valid_updates),
                    'total_samples': sum(u.sample_count for u in valid_updates),
                    'message': f'聚合完成，新版本: {new_version}',
                    'aggregation_duration_ms': total_duration_ms,
                    'network_quality': network_quality,
                    'adaptive_timeout_info': {
                        'base_timeout_seconds': base_timeout_seconds,
                        'actual_timeout_seconds': actual_timeout_seconds,
                        'total_factor': adaptive_timeout['total_factor'],
                    },
                    'degradation_status': degradation_status,
                    'client_selection_info': {
                        'selection_strategy': selection_strategy,
                        'original_count': total_pending,
                        'selected_count': len(selected_updates),
                        'valid_count': len(valid_updates),
                        'fast_client_count': fast_count,
                        'slow_client_count': slow_count,
                        'excluded_count': excluded_count,
                    },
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
    
    @action(detail=False, methods=['get'], url_path='network-quality')
    def get_network_quality(self, request):
        """
        获取当前网络质量评估
        
        【自适应网络优化】
        返回包括时间因素、季节因素、地域因素的综合网络质量评估
        用于动态调整超时阈值和聚合策略
        """
        recent_latencies = request.query_params.get('recent_latencies', None)
        location = request.query_params.get('location', None)
        
        if recent_latencies:
            try:
                recent_latencies = [float(x) for x in recent_latencies.split(',')]
            except ValueError:
                recent_latencies = []
        
        network_assessor = get_network_assessor()
        
        network_quality = network_assessor.assess_current_quality(
            recent_latencies=recent_latencies,
            location=location,
        )
        
        current_time = timezone.now()
        current_period = network_assessor._get_time_period(current_time)
        current_season = network_assessor._get_season(current_time)
        
        timeout_calculator = get_timeout_calculator()
        sample_timeout = timeout_calculator.calculate_adaptive_timeout(
            base_timeout_ms=30000,
            network_quality=network_quality.get('quality'),
        )
        
        return Response({
            'success': True,
            'current_time_utc': current_time.isoformat(),
            'network_quality': network_quality,
            'time_analysis': {
                'current_period': current_period,
                'period_factor': network_assessor.TIME_PERIODS.get(current_period, {}).get('factor', 1.0),
                'description': (
                    '早高峰 (6:00-9:00) 网络压力较大' if current_period == 'morning_peak' else
                    '晚高峰 (18:00-22:00) 网络压力较大' if current_period == 'evening_peak' else
                    '非高峰时段，网络状况良好'
                ),
            },
            'season_analysis': {
                'current_season': current_season,
                'season_factor': network_assessor.SEASON_FACTORS.get(current_season, {}).get('factor', 1.0),
                'is_winter': current_season == 'winter',
                'winter_optimization_applied': current_season == 'winter',
                'description': (
                    '长春冬季优化已应用 (设备性能下降 30%)' if current_season == 'winter' else
                    '非冬季，设备性能正常'
                ),
            },
            'adaptive_timeout_example': {
                'base_timeout_ms': 30000,
                'adaptive_timeout_ms': sample_timeout['timeout_ms'],
                'total_factor': sample_timeout['total_factor'],
                'breakdown': sample_timeout.get('factor_breakdown', {}),
            },
            'recommendations': {
                'timeout_adjustment': (
                    '建议增加超时时间' if network_quality['quality'] in ['poor', 'critical'] else
                    '可适当缩短超时时间' if network_quality['quality'] in ['excellent', 'good'] else
                    '使用默认超时时间'
                ),
                'aggregation_strategy': (
                    '建议使用快速客户端优先策略' if network_quality['quality'] in ['poor', 'critical'] else
                    '可使用平衡策略'
                ),
                'validation_strictness': (
                    '建议使用宽松校验 (changchun_winter 或 research)' 
                    if current_season == 'winter' or network_quality['quality'] in ['poor', 'critical'] else
                    '可使用严格校验 (production_strict)'
                ),
            },
        })
    
    @action(detail=False, methods=['get'], url_path='client-performance-ranking')
    def get_client_performance_ranking(self, request):
        """
        获取客户端性能排名
        
        【慢客户端检测优化】
        基于历史数据的综合性能评估，用于智能选择聚合客户端
        """
        performance_tracker = get_performance_tracker()
        
        top_fast = request.query_params.get('top_fast', 10)
        top_slow = request.query_params.get('top_slow', 10)
        client_id = request.query_params.get('client_id', None)
        
        try:
            top_fast = int(top_fast)
            top_slow = int(top_slow)
        except ValueError:
            top_fast = 10
            top_slow = 10
        
        fast_clients = performance_tracker.get_fastest_clients(top_n=top_fast)
        slow_clients = performance_tracker.get_slowest_clients(top_n=top_slow)
        
        overall_stats = performance_tracker.get_overall_stats()
        
        specific_client_stats = None
        is_slow_client_result = None
        
        if client_id:
            specific_client_stats = performance_tracker.get_client_stats(client_id)
            if specific_client_stats:
                is_slow_client_result, slow_details = performance_tracker.is_slow_client(
                    client_id=client_id,
                    current_response_time_ms=specific_client_stats.get('avg_response_time_ms'),
                )
                specific_client_stats['is_slow_client'] = is_slow_client_result
                if is_slow_client_result:
                    specific_client_stats['slow_client_details'] = slow_details
        
        return Response({
            'success': True,
            'summary': {
                'total_clients_tracked': overall_stats.get('total_clients', 0),
                'total_requests': overall_stats.get('total_requests', 0),
                'overall_avg_response_time_ms': overall_stats.get('avg_response_time_ms'),
                'overall_success_rate': overall_stats.get('success_rate'),
                'slow_client_threshold_ms': 2000,
            },
            'fast_clients_ranking': [
                {
                    'rank': i + 1,
                    'client_id': fc.get('client_id'),
                    'avg_response_time_ms': fc.get('avg_response_time_ms'),
                    'success_rate': fc.get('success_rate'),
                    'total_requests': fc.get('total_requests'),
                    'performance_score': round(
                        (fc.get('success_rate', 1.0) * 100) / 
                        (max(fc.get('avg_response_time_ms', 100), 1) / 100),
                        2
                    ) if fc.get('avg_response_time_ms', 0) > 0 else 0,
                }
                for i, fc in enumerate(fast_clients)
            ],
            'slow_clients_ranking': [
                {
                    'rank': i + 1,
                    'client_id': sc.get('client_id'),
                    'avg_response_time_ms': sc.get('avg_response_time_ms'),
                    'success_rate': sc.get('success_rate'),
                    'total_requests': sc.get('total_requests'),
                    'is_slow_client': True,
                    'slow_client_details': {
                        'reason': (
                            '响应时间过慢' if sc.get('avg_response_time_ms', 0) > 5000 else
                            '成功率过低' if sc.get('success_rate', 1.0) < 0.5 else
                            '综合表现较差'
                        )
                    }
                }
                for i, sc in enumerate(slow_clients)
            ],
            'specific_client': specific_client_stats,
            'recommendations': {
                'aggregation_priority': (
                    '优先选择快速客户端进行聚合，以减少整体聚合时间'
                    if len(fast_clients) > 0 else
                    '快速客户端不足，可能需要等待或放宽条件'
                ),
                'slow_client_action': (
                    '建议监控慢客户端，考虑增加超时时间或排除极端慢客户端'
                    if len(slow_clients) > 0 else
                    '慢客户端数量正常'
                ),
            },
        })
    
    @action(detail=False, methods=['get'], url_path='validation-presets')
    def get_validation_presets(self, request):
        """
        获取所有可用的参数校验预设
        
        【增强参数校验灵活性】
        提供多种预设场景，包括长春冬季优化预设
        """
        configurable_validator = get_configurable_validator()
        
        presets = configurable_validator.list_presets()
        current_rules = configurable_validator.get_current_rules()
        current_preset_name = configurable_validator.current_preset_name
        
        return Response({
            'success': True,
            'current_preset': current_preset_name,
            'available_presets': presets,
            'preset_details': {
                preset_name: {
                    'name': preset_name,
                    'description': self._get_preset_description(preset_name),
                    'use_cases': self._get_preset_use_cases(preset_name),
                }
                for preset_name in presets
            },
            'current_rules_summary': {
                'parameter_size': {
                    'max_bytes': current_rules.get('parameter_size', {}).get('max_bytes'),
                    'max_size_mb': round(
                        current_rules.get('parameter_size', {}).get('max_bytes', 0) / (1024 * 1024), 2
                    ),
                },
                'sample_count': {
                    'min': current_rules.get('sample_count', {}).get('min'),
                    'max': current_rules.get('sample_count', {}).get('max'),
                },
                'numeric_values': {
                    'check_nan': current_rules.get('numeric_values', {}).get('check_nan'),
                    'check_infinity': current_rules.get('numeric_values', {}).get('check_infinity'),
                    'max_abs_value': current_rules.get('numeric_values', {}).get('max_abs_value'),
                },
                'structure': {
                    'require_expected_keys': current_rules.get('structure', {}).get('require_expected_keys'),
                    'allow_custom_structure': current_rules.get('structure', {}).get('allow_custom_structure'),
                },
            },
            'recommendations': {
                'production': '使用 production_strict 确保数据质量',
                'development': '使用 development 加快调试速度',
                'research': '使用 research 支持实验性数据',
                'changchun_winter': '使用 changchun_winter 适应冬季设备性能下降',
                'network_poor': '考虑使用更宽松的预设在网络状况差时',
            },
        })
    
    @action(detail=False, methods=['post'], url_path='apply-validation-preset')
    def apply_validation_preset(self, request):
        """
        应用指定的参数校验预设
        
        【增强参数校验灵活性】
        允许动态切换校验规则，适应不同场景
        """
        preset_name = request.data.get('preset_name')
        
        if not preset_name:
            return Response(
                {'success': False, 'error': '请提供 preset_name'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        configurable_validator = get_configurable_validator()
        
        try:
            configurable_validator.apply_preset(preset_name)
        except Exception as e:
            return Response(
                {
                    'success': False,
                    'error': f'应用预设失败: {str(e)}',
                    'available_presets': configurable_validator.list_presets(),
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        
        current_rules = configurable_validator.get_current_rules()
        
        return Response({
            'success': True,
            'message': f'已成功应用预设: {preset_name}',
            'applied_preset': preset_name,
            'current_rules_summary': {
                'parameter_size_max_bytes': current_rules.get('parameter_size', {}).get('max_bytes'),
                'sample_count_min': current_rules.get('sample_count', {}).get('min'),
                'sample_count_max': current_rules.get('sample_count', {}).get('max'),
                'check_nan': current_rules.get('numeric_values', {}).get('check_nan'),
                'check_infinity': current_rules.get('numeric_values', {}).get('check_infinity'),
            },
        })
    
    @action(detail=False, methods=['get'], url_path='degradation-status')
    def get_degradation_status(self, request):
        """
        获取降级策略状态
        
        【改进聚合器降级策略】
        返回多阶段降级策略的当前状态，用于监控聚合进度
        """
        degradation_strategy = get_degradation_strategy()
        
        available_count = request.query_params.get('available_count', 0)
        ideal_count = request.query_params.get('ideal_count', 5)
        fast_count = request.query_params.get('fast_count', None)
        
        try:
            available_count = int(available_count)
            ideal_count = int(ideal_count)
            if fast_count is not None:
                fast_count = int(fast_count)
        except ValueError:
            return Response(
                {'success': False, 'error': '参数必须为整数'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        degradation_status = degradation_strategy.get_aggregation_status(
            available_count=available_count,
            ideal_count=ideal_count,
            fast_count=fast_count,
        )
        
        pending_updates = ClientUpdate.objects.filter(status='pending').count()
        
        return Response({
            'success': True,
            'simulated_status': degradation_status,
            'actual_pending_updates': pending_updates,
            'phase_descriptions': {
                'initial': '初始阶段：等待理想数量的客户端',
                'fast_clients': '快速客户端优先：已有足够快速客户端，可优先聚合',
                'waiting': '等待阶段：继续等待更多客户端',
                'degradation': '降级阶段：客户端数量不足，考虑部分聚合',
                'final': '最终阶段：必须聚合，使用所有可用客户端',
            },
            'selection_strategies': {
                'fast': '快速优先：仅选择响应时间最短的客户端',
                'diverse': '多样化：确保选择不同表现的客户端',
                'balanced': '平衡：综合考虑速度和多样性',
                'all_valid': '全部有效：使用所有有效客户端',
            },
            'recommendations': {
                'current_phase_action': self._get_phase_action(degradation_status.get('current_phase')),
                'min_required_for_aggregation': degradation_status.get('min_required'),
                'should_aggregate_now': degradation_status.get('can_aggregate'),
                'suggested_timeout_factor': (
                    2.0 if degradation_status.get('current_phase') in ['degradation', 'final'] else
                    1.5 if degradation_status.get('current_phase') == 'waiting' else
                    1.0
                ),
            },
        })
    
    @action(detail=False, methods=['get'], url_path='aggregation-readiness')
    def get_aggregation_readiness(self, request):
        """
        获取聚合就绪状态（综合版）
        
        【高级自适应增强】
        综合网络质量、客户端性能、降级状态的完整就绪评估
        """
        model_type = request.query_params.get('model_type', 'pose_estimation')
        
        network_assessor = get_network_assessor()
        timeout_calculator = get_timeout_calculator()
        performance_tracker = get_performance_tracker()
        degradation_strategy = get_degradation_strategy()
        
        pending_updates = ClientUpdate.objects.filter(
            status='pending'
        ).select_related('client')
        
        total_pending = pending_updates.count()
        
        network_quality = network_assessor.assess_current_quality()
        
        adaptive_timeout = timeout_calculator.calculate_adaptive_timeout(
            base_timeout_ms=30000,
            network_quality=network_quality.get('quality'),
        )
        
        overall_stats = performance_tracker.get_overall_stats()
        fast_clients = performance_tracker.get_fastest_clients(top_n=20)
        
        degradation_status = degradation_strategy.get_aggregation_status(
            available_count=total_pending,
            ideal_count=5,
            fast_count=len(fast_clients),
        )
        
        current_time = timezone.now()
        current_period = network_assessor._get_time_period(current_time)
        current_season = network_assessor._get_season(current_time)
        
        is_peak_hour = current_period in ['morning_peak', 'evening_peak']
        is_winter = current_season == 'winter'
        
        readiness_score = self._calculate_readiness_score(
            total_pending=total_pending,
            network_quality=network_quality.get('quality'),
            fast_client_count=len(fast_clients),
            is_peak_hour=is_peak_hour,
            is_winter=is_winter,
        )
        
        return Response({
            'success': True,
            'readiness_overview': {
                'score': readiness_score,
                'level': (
                    'EXCELLENT' if readiness_score >= 90 else
                    'GOOD' if readiness_score >= 70 else
                    'FAIR' if readiness_score >= 50 else
                    'POOR' if readiness_score >= 30 else
                    'CRITICAL'
                ),
                'recommendation': (
                    '可以立即执行聚合' if readiness_score >= 70 else
                    '建议等待更多客户端或改善网络条件' if readiness_score >= 40 else
                    '不建议执行聚合，条件较差'
                ),
            },
            'current_state': {
                'pending_updates_count': total_pending,
                'network_quality': network_quality,
                'time_period': {
                    'current': current_period,
                    'is_peak_hour': is_peak_hour,
                    'factor': network_assessor.TIME_PERIODS.get(current_period, {}).get('factor', 1.0),
                },
                'season': {
                    'current': current_season,
                    'is_winter': is_winter,
                    'factor': network_assessor.SEASON_FACTORS.get(current_season, {}).get('factor', 1.0),
                },
            },
            'client_performance': {
                'total_tracked': overall_stats.get('total_clients', 0),
                'fast_clients_available': len(fast_clients),
                'avg_response_time_ms': overall_stats.get('avg_response_time_ms'),
                'success_rate': overall_stats.get('success_rate'),
            },
            'adaptive_config': {
                'recommended_timeout_ms': adaptive_timeout['timeout_ms'],
                'timeout_factor': adaptive_timeout['total_factor'],
                'factor_breakdown': adaptive_timeout.get('factor_breakdown', {}),
                'recommended_selection_strategy': (
                    'fast' if network_quality['quality'] in ['poor', 'critical'] or len(fast_clients) >= 5 else
                    'balanced'
                ),
                'recommended_validation_preset': (
                    'changchun_winter' if is_winter else
                    'research' if network_quality['quality'] in ['poor', 'critical'] else
                    'production_strict'
                ),
            },
            'degradation_status': degradation_status,
            'action_plan': self._generate_action_plan(
                total_pending=total_pending,
                network_quality=network_quality.get('quality'),
                fast_clients_count=len(fast_clients),
                is_peak_hour=is_peak_hour,
                is_winter=is_winter,
                can_aggregate=degradation_status.get('can_aggregate'),
            ),
        })
    
    def _get_preset_description(self, preset_name):
        descriptions = {
            'development': '开发环境预设 - 最宽松的校验规则，适合快速迭代和调试',
            'production_strict': '生产环境严格预设 - 最严格的校验规则，确保生产数据质量',
            'research': '研究环境预设 - 灵活的校验规则，支持实验性数据格式',
            'changchun_winter': '长春冬季优化预设 - 考虑设备性能下降，适当放宽部分限制',
        }
        return descriptions.get(preset_name, '自定义预设')
    
    def _get_preset_use_cases(self, preset_name):
        use_cases = {
            'development': ['本地开发', '快速调试', '单元测试'],
            'production_strict': ['正式生产环境', '高数据质量要求', '关键业务场景'],
            'research': ['学术研究', '实验性模型', '新算法测试'],
            'changchun_winter': ['长春冬季运营', '设备性能下降时期', '低温环境'],
        }
        return use_cases.get(preset_name, [])
    
    def _get_phase_action(self, phase):
        actions = {
            'initial': '继续等待更多客户端提交更新',
            'fast_clients': '可以优先使用快速客户端执行聚合',
            'waiting': '继续等待，考虑适当延长等待时间',
            'degradation': '考虑降低最小客户端要求或使用部分聚合',
            'final': '必须执行聚合，使用所有可用客户端',
        }
        return actions.get(phase, '未知阶段')
    
    def _calculate_readiness_score(
        self,
        total_pending,
        network_quality,
        fast_client_count,
        is_peak_hour,
        is_winter,
    ):
        score = 50
        
        if total_pending >= 10:
            score += 25
        elif total_pending >= 5:
            score += 15
        elif total_pending >= 2:
            score += 5
        else:
            score -= 20
        
        if network_quality == 'excellent':
            score += 20
        elif network_quality == 'good':
            score += 10
        elif network_quality == 'fair':
            score += 0
        elif network_quality == 'poor':
            score -= 15
        elif network_quality == 'critical':
            score -= 25
        
        if fast_client_count >= 5:
            score += 15
        elif fast_client_count >= 2:
            score += 5
        elif fast_client_count == 0:
            score -= 10
        
        if is_peak_hour:
            score -= 10
        
        if is_winter:
            score -= 5
        
        return max(0, min(100, score))
    
    def _generate_action_plan(
        self,
        total_pending,
        network_quality,
        fast_clients_count,
        is_peak_hour,
        is_winter,
        can_aggregate,
    ):
        steps = []
        
        if total_pending < 2:
            steps.append({
                'priority': 'high',
                'action': '等待更多客户端',
                'description': f'当前只有 {total_pending} 个待聚合更新，需要至少 2 个',
            })
        elif not can_aggregate:
            steps.append({
                'priority': 'medium',
                'action': '考虑降低聚合要求',
                'description': '客户端数量接近但未达到理想值，可考虑部分聚合',
            })
        
        if network_quality in ['poor', 'critical']:
            steps.append({
                'priority': 'high' if network_quality == 'critical' else 'medium',
                'action': '调整网络相关参数',
                'description': f'网络质量为 {network_quality}，建议：1) 增加超时时间 2) 使用快速客户端优先策略 3) 考虑更宽松的校验规则',
            })
        
        if fast_clients_count < 2 and total_pending >= 2:
            steps.append({
                'priority': 'medium',
                'action': '监控慢客户端',
                'description': f'快速客户端较少 ({fast_clients_count} 个)，可能导致聚合时间延长',
            })
        
        if is_peak_hour:
            steps.append({
                'priority': 'low',
                'action': '考虑非高峰时段',
                'description': '当前处于网络高峰时段，网络延迟可能较高',
            })
        
        if is_winter:
            steps.append({
                'priority': 'low',
                'action': '应用冬季优化',
                'description': '长春冬季，设备性能可能下降，建议使用 changchun_winter 校验预设',
            })
        
        if can_aggregate and total_pending >= 2:
            steps.append({
                'priority': 'high',
                'action': '可以执行聚合',
                'description': f'条件已满足，有 {total_pending} 个待聚合更新',
            })
        
        return steps
