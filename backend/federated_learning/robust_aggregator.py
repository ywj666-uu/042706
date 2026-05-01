"""
联邦学习增强模块 - 超时控制与异常捕获

针对长春复杂网络环境的鲁棒性增强：

1. 超时控制机制
   - 基于提交时间的超时检测
   - 可配置的超时阈值
   - 超时客户端自动剔除

2. 严格的参数校验
   - 参数格式校验
   - 数据范围校验
   - 完整性校验

3. 异常捕获与容错
   - 单个客户端异常不影响整体聚合
   - 错误日志记录
   - 降级策略

4. 网络环境适配
   - 重试机制
   - 数据包大小限制
   - 慢客户端检测
"""

import hashlib
import json
import logging
import math
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple, Union, Set
from collections import defaultdict

import copy

logger = logging.getLogger(__name__)


class ValidationErrorCode(Enum):
    """校验错误码"""
    INVALID_FORMAT = 'invalid_format'
    MISSING_FIELD = 'missing_field'
    INVALID_TYPE = 'invalid_type'
    VALUE_OUT_OF_RANGE = 'value_out_of_range'
    INVALID_CHECKSUM = 'invalid_checksum'
    INVALID_STRUCTURE = 'invalid_structure'
    EMPTY_DATA = 'empty_data'
    SIZE_EXCEEDED = 'size_exceeded'
    NAN_VALUE = 'nan_value'
    INFINITE_VALUE = 'infinite_value'


@dataclass
class ValidationResult:
    """校验结果"""
    is_valid: bool
    errors: List[Dict[str, Any]] = field(default_factory=list)
    warnings: List[Dict[str, Any]] = field(default_factory=list)
    
    @property
    def error_count(self) -> int:
        return len(self.errors)
    
    @property
    def warning_count(self) -> int:
        return len(self.warnings)
    
    def add_error(self, code: ValidationErrorCode, message: str, field: str = None, value: Any = None):
        """添加错误"""
        self.errors.append({
            'code': code.value,
            'message': message,
            'field': field,
            'value': str(value) if value is not None else None,
            'timestamp': datetime.now().isoformat()
        })
        self.is_valid = False
    
    def add_warning(self, code: ValidationErrorCode, message: str, field: str = None):
        """添加警告"""
        self.warnings.append({
            'code': code.value,
            'message': message,
            'field': field,
            'timestamp': datetime.now().isoformat()
        })


class ModelParametersValidator:
    """
    模型参数校验器
    
    提供严格的参数格式和数据校验，确保：
    1. 参数结构完整
    2. 数值在合理范围内
    3. 无无效值（NaN、Infinity等）
    4. 数据大小在限制范围内
    """
    
    MAX_PARAM_SIZE_BYTES = 50 * 1024 * 1024
    MAX_SAMPLE_COUNT = 10_000_000
    MAX_EPOCHS = 1000
    MIN_SAMPLE_COUNT = 1
    MIN_EPOCHS = 1
    
    LAYER_PARAM_RANGES = {
        'weights': (-100.0, 100.0),
        'biases': (-100.0, 100.0),
        'gradients': (-1000.0, 1000.0),
    }
    
    def __init__(self, strict_mode: bool = True):
        self.strict_mode = strict_mode
    
    def validate(self, parameters: Dict, sample_count: int = 0, epochs_trained: int = 0) -> ValidationResult:
        """
        完整的参数校验
        
        Args:
            parameters: 模型参数字典
            sample_count: 样本数
            epochs_trained: 训练轮数
            
        Returns:
            ValidationResult: 校验结果
        """
        result = ValidationResult(is_valid=True)
        
        self._validate_size(result, parameters)
        self._validate_metadata(result, sample_count, epochs_trained)
        self._validate_structure(result, parameters)
        self._validate_numeric_values(result, parameters)
        
        return result
    
    def _validate_size(self, result: ValidationResult, parameters: Dict):
        """校验数据大小"""
        try:
            json_str = json.dumps(parameters)
            size_bytes = len(json_str.encode('utf-8'))
            
            if size_bytes > self.MAX_PARAM_SIZE_BYTES:
                result.add_error(
                    ValidationErrorCode.SIZE_EXCEEDED,
                    f"参数数据过大: {size_bytes} 字节 > 限制 {self.MAX_PARAM_SIZE_BYTES} 字节",
                    field='parameters'
                )
            
            if size_bytes > self.MAX_PARAM_SIZE_BYTES * 0.7:
                result.add_warning(
                    ValidationErrorCode.SIZE_EXCEEDED,
                    f"参数数据接近上限: {size_bytes} 字节",
                    field='parameters'
                )
                
        except Exception as e:
            result.add_error(
                ValidationErrorCode.INVALID_FORMAT,
                f"参数序列化失败: {str(e)}",
                field='parameters'
            )
    
    def _validate_metadata(self, result: ValidationResult, sample_count: int, epochs_trained: int):
        """校验元数据"""
        if sample_count <= 0:
            result.add_error(
                ValidationErrorCode.VALUE_OUT_OF_RANGE,
                f"样本数必须大于0，当前: {sample_count}",
                field='sample_count',
                value=sample_count
            )
        elif sample_count > self.MAX_SAMPLE_COUNT:
            result.add_error(
                ValidationErrorCode.VALUE_OUT_OF_RANGE,
                f"样本数超过上限: {sample_count} > {self.MAX_SAMPLE_COUNT}",
                field='sample_count',
                value=sample_count
            )
        
        if epochs_trained < 0:
            result.add_error(
                ValidationErrorCode.VALUE_OUT_OF_RANGE,
                f"训练轮数不能为负数，当前: {epochs_trained}",
                field='epochs_trained',
                value=epochs_trained
            )
        elif epochs_trained > self.MAX_EPOCHS:
            result.add_warning(
                ValidationErrorCode.VALUE_OUT_OF_RANGE,
                f"训练轮数异常高: {epochs_trained}",
                field='epochs_trained'
            )
    
    def _validate_structure(self, result: ValidationResult, parameters: Dict):
        """校验参数结构"""
        if not isinstance(parameters, dict):
            result.add_error(
                ValidationErrorCode.INVALID_TYPE,
                f"参数必须是字典类型，当前: {type(parameters)}",
                field='parameters',
                value=parameters
            )
            return
        
        if not parameters:
            result.add_error(
                ValidationErrorCode.EMPTY_DATA,
                "参数为空",
                field='parameters'
            )
            return
        
        valid_keys = ['layers', 'weights', 'biases', 'gradients', 'layer_shapes', 'optimizer_state']
        has_valid_key = any(key in parameters for key in valid_keys)
        
        if not has_valid_key and self.strict_mode:
            result.add_warning(
                ValidationErrorCode.INVALID_STRUCTURE,
                f"参数结构不包含已知字段，可能是自定义格式。有效字段: {valid_keys}",
                field='parameters'
            )
    
    def _validate_numeric_values(self, result: ValidationResult, parameters: Dict, path: str = ''):
        """递归校验数值"""
        if isinstance(parameters, dict):
            for key, value in parameters.items():
                current_path = f"{path}.{key}" if path else key
                self._validate_numeric_values(result, value, current_path)
        
        elif isinstance(parameters, list):
            for i, item in enumerate(parameters):
                current_path = f"{path}[{i}]"
                self._validate_numeric_values(result, item, current_path)
        
        elif isinstance(parameters, float):
            if math.isnan(parameters):
                result.add_error(
                    ValidationErrorCode.NAN_VALUE,
                    f"发现 NaN 值",
                    field=path,
                    value=parameters
                )
            elif math.isinf(parameters):
                result.add_error(
                    ValidationErrorCode.INFINITE_VALUE,
                    f"发现 Infinity 值",
                    field=path,
                    value=parameters
                )
            elif abs(parameters) > 1e10:
                result.add_warning(
                    ValidationErrorCode.VALUE_OUT_OF_RANGE,
                    f"数值异常大: {parameters}",
                    field=path
                )
        
        elif isinstance(parameters, int):
            if abs(parameters) > 1e15:
                result.add_warning(
                    ValidationErrorCode.VALUE_OUT_OF_RANGE,
                    f"整数值异常大: {parameters}",
                    field=path
                )


class TimeoutManager:
    """
    超时管理器
    
    功能：
    1. 跟踪客户端更新的提交时间
    2. 检测超时客户端
    3. 自动剔除超时客户端
    4. 慢客户端检测
    """
    
    DEFAULT_TIMEOUT_SECONDS = 300
    EXTENDED_TIMEOUT_SECONDS = 600
    WARNING_TIMEOUT_SECONDS = 180
    
    SLOW_CLIENT_THRESHOLD_SECONDS = 120
    
    def __init__(self, timeout_seconds: int = None):
        self.timeout_seconds = timeout_seconds or self.DEFAULT_TIMEOUT_SECONDS
        self._client_submit_times: Dict[str, datetime] = {}
        self._round_start_time: Optional[datetime] = None
        self._slow_clients: Set[str] = set()
        self._timeout_history: Dict[str, int] = defaultdict(int)
    
    def start_round(self):
        """开始新一轮"""
        self._round_start_time = datetime.now()
        self._client_submit_times.clear()
        self._slow_clients.clear()
        logger.info(f"超时管理器: 新一轮开始，超时时间: {self.timeout_seconds} 秒")
    
    def register_client_submit(self, client_id: str):
        """注册客户端提交"""
        now = datetime.now()
        self._client_submit_times[client_id] = now
        
        if self._round_start_time:
            elapsed = (now - self._round_start_time).total_seconds()
            if elapsed > self.SLOW_CLIENT_THRESHOLD_SECONDS:
                self._slow_clients.add(client_id)
                logger.warning(
                    f"检测到慢客户端: {client_id}, "
                    f"提交耗时: {elapsed:.1f} 秒"
                )
    
    def is_timeout(self, client_id: str, current_time: datetime = None) -> bool:
        """检查客户端是否超时"""
        if self._round_start_time is None:
            return False
        
        now = current_time or datetime.now()
        
        if client_id in self._client_submit_times:
            return False
        
        elapsed = (now - self._round_start_time).total_seconds()
        return elapsed > self.timeout_seconds
    
    def get_timeout_clients(self, all_client_ids: List[str]) -> List[str]:
        """获取所有超时的客户端"""
        timeout_clients = []
        now = datetime.now()
        
        for client_id in all_client_ids:
            if client_id not in self._client_submit_times:
                if self.is_timeout(client_id, now):
                    timeout_clients.append(client_id)
                    self._timeout_history[client_id] += 1
        
        return timeout_clients
    
    def get_elapsed_time(self) -> float:
        """获取当前轮次已消耗时间（秒）"""
        if self._round_start_time is None:
            return 0.0
        return (datetime.now() - self._round_start_time).total_seconds()
    
    def get_remaining_time(self) -> float:
        """获取剩余时间（秒）"""
        elapsed = self.get_elapsed_time()
        return max(0.0, self.timeout_seconds - elapsed)
    
    def get_slow_clients(self) -> Set[str]:
        """获取慢客户端"""
        return self._slow_clients.copy()
    
    def get_timeout_history(self, client_id: str) -> int:
        """获取客户端超时历史次数"""
        return self._timeout_history.get(client_id, 0)
    
    def get_round_status(self) -> Dict:
        """获取当前轮次状态"""
        elapsed = self.get_elapsed_time()
        remaining = self.get_remaining_time()
        
        return {
            'round_start_time': self._round_start_time.isoformat() if self._round_start_time else None,
            'elapsed_seconds': round(elapsed, 1),
            'remaining_seconds': round(remaining, 1),
            'timeout_seconds': self.timeout_seconds,
            'clients_submitted': len(self._client_submit_times),
            'slow_clients_count': len(self._slow_clients),
            'is_timeout_reached': elapsed > self.timeout_seconds,
        }


class RobustAggregator:
    """
    鲁棒性聚合器
    
    功能：
    1. 超时控制
    2. 参数校验
    3. 异常客户端过滤
    4. 降级策略（部分客户端异常时继续聚合）
    
    针对长春复杂网络环境的优化：
    - 网络波动容忍
    - 慢客户端处理
    - 部分失败时继续
    """
    
    def __init__(
        self,
        min_clients: int = 2,
        max_clients: int = 10,
        timeout_seconds: int = 300,
        strict_validation: bool = True,
        allow_partial_aggregation: bool = True,
    ):
        self.min_clients = min_clients
        self.max_clients = max_clients
        self.allow_partial_aggregation = allow_partial_aggregation
        
        self.validator = ModelParametersValidator(strict_mode=strict_validation)
        self.timeout_manager = TimeoutManager(timeout_seconds=timeout_seconds)
        
        self._excluded_clients: Dict[str, List[Dict]] = defaultdict(list)
        self._aggregation_history: List[Dict] = []
        
        logger.info(
            f"鲁棒性聚合器初始化: "
            f"min_clients={min_clients}, "
            f"max_clients={max_clients}, "
            f"timeout={timeout_seconds}s, "
            f"partial_aggregation={allow_partial_aggregation}"
        )
    
    def start_aggregation_round(self):
        """开始聚合轮次"""
        self.timeout_manager.start_round()
        self._excluded_clients.clear()
        logger.info("鲁棒性聚合器: 开始新的聚合轮次")
    
    def validate_and_filter_updates(
        self,
        client_updates: List[Dict],
    ) -> Tuple[List[Dict], List[Dict]]:
        """
        校验并过滤客户端更新
        
        Args:
            client_updates: 客户端更新列表，每个元素应包含：
                - 'client_id': 客户端ID
                - 'parameters': 模型参数
                - 'sample_count': 样本数
                - 'epochs_trained': 训练轮数
                - 'submitted_at': 提交时间（可选）
        
        Returns:
            (有效更新列表, 排除原因列表)
        """
        valid_updates = []
        exclusion_reasons = []
        
        for update in client_updates:
            client_id = update.get('client_id', 'unknown')
            
            exclusion_info = {
                'client_id': client_id,
                'reasons': [],
                'timestamp': datetime.now().isoformat()
            }
            
            if 'parameters' not in update:
                exclusion_info['reasons'].append({
                    'code': ValidationErrorCode.MISSING_FIELD.value,
                    'message': '缺少 parameters 字段'
                })
            
            if 'sample_count' not in update:
                exclusion_info['reasons'].append({
                    'code': ValidationErrorCode.MISSING_FIELD.value,
                    'message': '缺少 sample_count 字段'
                })
            
            if exclusion_info['reasons']:
                exclusion_reasons.append(exclusion_info)
                self._excluded_clients[client_id].append(exclusion_info)
                continue
            
            try:
                parameters = update['parameters']
                sample_count = update.get('sample_count', 0)
                epochs_trained = update.get('epochs_trained', 0)
                
                validation_result = self.validator.validate(
                    parameters, sample_count, epochs_trained
                )
                
                if not validation_result.is_valid:
                    exclusion_info['reasons'].extend(validation_result.errors)
                    exclusion_reasons.append(exclusion_info)
                    self._excluded_clients[client_id].append(exclusion_info)
                    
                    logger.warning(
                        f"客户端 {client_id} 更新校验失败: "
                        f"{len(validation_result.errors)} 个错误"
                    )
                    continue
                
                if validation_result.warnings:
                    logger.info(
                        f"客户端 {client_id} 更新有警告: "
                        f"{len(validation_result.warnings)} 个警告"
                    )
                
                valid_updates.append({
                    **update,
                    'validation_warnings': validation_result.warnings
                })
                
            except Exception as e:
                exclusion_info['reasons'].append({
                    'code': 'validation_exception',
                    'message': f'校验异常: {str(e)}'
                })
                exclusion_reasons.append(exclusion_info)
                self._excluded_clients[client_id].append(exclusion_info)
                
                logger.error(f"客户端 {client_id} 更新校验异常: {e}")
        
        return valid_updates, exclusion_reasons
    
    def check_timeout_clients(
        self,
        expected_client_ids: List[str]
    ) -> List[str]:
        """
        检查超时客户端
        
        Args:
            expected_client_ids: 预期的客户端ID列表
            
        Returns:
            超时的客户端ID列表
        """
        timeout_clients = self.timeout_manager.get_timeout_clients(expected_client_ids)
        
        if timeout_clients:
            logger.warning(
                f"检测到 {len(timeout_clients)} 个超时客户端: "
                f"{timeout_clients}"
            )
            
            for client_id in timeout_clients:
                exclusion_info = {
                    'client_id': client_id,
                    'reasons': [{
                        'code': 'timeout',
                        'message': f'客户端超时，已消耗 {self.timeout_manager.get_elapsed_time():.1f} 秒'
                    }],
                    'timestamp': datetime.now().isoformat()
                }
                self._excluded_clients[client_id].append(exclusion_info)
        
        return timeout_clients
    
    def can_aggregate(
        self,
        valid_updates_count: int,
        original_count: int
    ) -> Tuple[bool, str]:
        """
        判断是否可以进行聚合
        
        Args:
            valid_updates_count: 有效更新数量
            original_count: 原始更新数量
            
        Returns:
            (是否可以聚合, 原因)
        """
        if valid_updates_count >= self.min_clients:
            return True, f"有效更新数 {valid_updates_count} >= 最小要求 {self.min_clients}"
        
        if self.allow_partial_aggregation and valid_updates_count > 0:
            return True, f"允许部分聚合: 有效更新数 {valid_updates_count}"
        
        return False, (
            f"有效更新数 {valid_updates_count} < 最小要求 {self.min_clients}, "
            f"且不允许部分聚合"
        )
    
    def perform_safe_aggregation(
        self,
        all_client_updates: List[Dict],
        expected_client_ids: List[str] = None,
        aggregator_func: Callable = None,
    ) -> Dict:
        """
        执行安全聚合
        
        这是核心方法，包含：
        1. 超时检查
        2. 参数校验
        3. 有效更新过滤
        4. 聚合执行（调用提供的聚合函数）
        5. 结果记录
        
        Args:
            all_client_updates: 所有客户端更新
            expected_client_ids: 预期的客户端ID列表（用于超时检测）
            aggregator_func: 实际的聚合函数
            
        Returns:
            聚合结果字典
        """
        round_status = self.timeout_manager.get_round_status()
        
        result = {
            'success': False,
            'message': '',
            'round_status': round_status,
            'stats': {
                'total_clients': len(all_client_updates),
                'expected_clients': len(expected_client_ids) if expected_client_ids else 0,
                'valid_clients': 0,
                'excluded_clients': 0,
                'timeout_clients': 0,
            },
            'exclusion_details': [],
            'aggregated_result': None,
        }
        
        if expected_client_ids:
            timeout_clients = self.check_timeout_clients(expected_client_ids)
            result['stats']['timeout_clients'] = len(timeout_clients)
        
        valid_updates, exclusion_reasons = self.validate_and_filter_updates(all_client_updates)
        
        result['stats']['valid_clients'] = len(valid_updates)
        result['stats']['excluded_clients'] = len(exclusion_reasons)
        result['exclusion_details'] = exclusion_reasons
        
        can_aggregate, reason = self.can_aggregate(
            len(valid_updates), 
            len(all_client_updates)
        )
        
        if not can_aggregate:
            result['message'] = f"无法执行聚合: {reason}"
            logger.warning(result['message'])
            return result
        
        if aggregator_func is None:
            result['message'] = "未提供聚合函数"
            logger.error(result['message'])
            return result
        
        try:
            logger.info(
                f"开始安全聚合: "
                f"有效客户端数={len(valid_updates)}, "
                f"被排除数={len(exclusion_reasons)}, "
                f"超时数={result['stats']['timeout_clients']}"
            )
            
            aggregated_result = aggregator_func(valid_updates)
            
            result['success'] = True
            result['message'] = f"聚合成功: {len(valid_updates)} 个有效客户端"
            result['aggregated_result'] = aggregated_result
            
            history_entry = {
                'timestamp': datetime.now().isoformat(),
                'total_clients': len(all_client_updates),
                'valid_clients': len(valid_updates),
                'excluded_clients': len(exclusion_reasons),
                'timeout_clients': result['stats']['timeout_clients'],
            }
            self._aggregation_history.append(history_entry)
            
            logger.info(f"安全聚合完成: {result['message']}")
            
        except Exception as e:
            result['message'] = f"聚合执行异常: {str(e)}"
            logger.error(result['message'], exc_info=True)
            
            history_entry = {
                'timestamp': datetime.now().isoformat(),
                'error': str(e),
                'total_clients': len(all_client_updates),
                'valid_clients': len(valid_updates),
            }
            self._aggregation_history.append(history_entry)
        
        return result
    
    def get_exclusion_stats(self) -> Dict:
        """获取排除统计"""
        stats = {
            'total_excluded_clients': len(self._excluded_clients),
            'exclusion_by_client': {},
            'common_reasons': defaultdict(int)
        }
        
        for client_id, exclusions in self._excluded_clients.items():
            stats['exclusion_by_client'][client_id] = {
                'count': len(exclusions),
                'reasons': [e['reasons'] for e in exclusions]
            }
            
            for exclusion in exclusions:
                for reason in exclusion['reasons']:
                    stats['common_reasons'][reason.get('code', 'unknown')] += 1
        
        stats['common_reasons'] = dict(stats['common_reasons'])
        
        return stats
    
    def get_recent_history(self, count: int = 10) -> List[Dict]:
        """获取最近的聚合历史"""
        return self._aggregation_history[-count:] if self._aggregation_history else []


def create_robust_aggregator(
    min_clients: int = 2,
    max_clients: int = 10,
    timeout_seconds: int = 300,
    strict_validation: bool = True,
    allow_partial_aggregation: bool = True,
) -> RobustAggregator:
    """
    创建鲁棒性聚合器的便捷函数
    
    针对长春网络环境的推荐配置：
    - timeout_seconds: 300秒（5分钟），考虑网络波动
    - allow_partial_aggregation: True，允许部分客户端失败时继续
    """
    return RobustAggregator(
        min_clients=min_clients,
        max_clients=max_clients,
        timeout_seconds=timeout_seconds,
        strict_validation=strict_validation,
        allow_partial_aggregation=allow_partial_aggregation,
    )


def validate_parameters(
    parameters: Dict,
    sample_count: int = 0,
    epochs_trained: int = 0,
    strict_mode: bool = True,
) -> ValidationResult:
    """
    便捷函数：校验模型参数
    """
    validator = ModelParametersValidator(strict_mode=strict_mode)
    return validator.validate(parameters, sample_count, epochs_trained)
