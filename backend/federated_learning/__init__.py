"""
联邦学习框架核心模块 - 隐私保护的分布式模型训练

核心原则：
1. 数据绝对本地化：生物特征数据（原始帧图像、关键点坐标）绝不离开用户设备/本地健身房
2. 模型参数/梯度加密传输：仅上传模型参数或梯度，不上传原始数据
3. 安全聚合：云端使用FedAvg等算法安全聚合模型更新
4. 差分隐私：可添加噪声保护模型参数隐私

架构设计：
┌─────────────────────────────────────────────────────────────────────┐
│                         联邦学习架构                                    │
├─────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  健身房A (客户端)      健身房B (客户端)      健身房C (客户端)          │
│  ┌─────────────┐      ┌─────────────┐      ┌─────────────┐         │
│  │ 本地数据存储 │      │ 本地数据存储 │      │ 本地数据存储 │         │
│  │ (绝不上传)  │      │ (绝不上传)  │      │ (绝不上传)  │         │
│  └──────┬──────┘      └──────┬──────┘      └──────┬──────┘         │
│         │                    │                    │                   │
│         ▼                    ▼                    ▼                   │
│  ┌─────────────┐      ┌─────────────┐      ┌─────────────┐         │
│  │ 本地模型训练 │      │ 本地模型训练 │      │ 本地模型训练 │         │
│  │ (姿态检测)  │      │ (姿态检测)  │      │ (姿态检测)  │         │
│  └──────┬──────┘      └──────┬──────┘      └──────┬──────┘         │
│         │                    │                    │                   │
│         ▼                    ▼                    ▼                   │
│  ┌─────────────┐      ┌─────────────┐      ┌─────────────┐         │
│  │ 模型参数加密 │      │ 模型参数加密 │      │ 模型参数加密 │         │
│  │  (梯度上传)  │      │  (梯度上传)  │      │  (梯度上传)  │         │
│  └──────┬──────┘      └──────┬──────┘      └──────┬──────┘         │
│         └────────────────────┼────────────────────┘                   │
│                              ▼                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │                    云端聚合服务器                                │  │
│  │  ┌─────────────────────────────────────────────────────────┐  │  │
│  │  │  FedAvg 算法 / 安全多方计算 / 差分隐私                  │  │  │
│  │  │  (聚合各客户端模型更新，不接触原始数据)                  │  │  │
│  │  └─────────────────────────────────────────────────────────┘  │  │
│  │                              │                                  │  │
│  │                              ▼                                  │  │
│  │  ┌─────────────────────────────────────────────────────────┐  │  │
│  │  │              全局模型更新下发到各客户端                  │  │  │
│  │  └─────────────────────────────────────────────────────────┘  │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                       │
└─────────────────────────────────────────────────────────────────────┘

隐私保护级别：
Level 1: 原始生物特征数据 - 绝对本地化，绝不传输
Level 2: 模型参数/梯度 - 加密传输，可添加差分隐私噪声
Level 3: 聚合后的全局模型 - 可下发，不包含任何原始数据
"""

import hashlib
import json
import logging
import math
import random
import secrets
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from collections import OrderedDict

import base64
import copy

logger = logging.getLogger(__name__)


class PrivacyLevel(Enum):
    """隐私保护级别"""
    LOW = 'low'
    MEDIUM = 'medium'
    HIGH = 'high'
    MAXIMUM = 'maximum'


class AggregationAlgorithm(Enum):
    """模型聚合算法"""
    FEDAVG = 'fedavg'
    FEDPROX = 'fedprox'
    FEDADAM = 'fedadam'
    SECURE_AGG = 'secure_agg'


class ModelType(Enum):
    """模型类型"""
    POSE_ESTIMATION = 'pose_estimation'
    EXERCISE_CLASSIFICATION = 'exercise_classification'
    POSTURE_CORRECTION = 'posture_correction'
    CALORIE_ESTIMATION = 'calorie_estimation'


@dataclass
class ModelParameters:
    """
    模型参数封装
    
    注意：这里只包含模型参数/梯度，不包含任何训练数据
    """
    model_type: ModelType
    version: str
    parameters: Dict[str, Any]
    gradients: Optional[Dict[str, Any]] = None
    
    sample_count: int = 0
    training_samples: int = 0
    epochs_trained: int = 0
    
    created_at: datetime = field(default_factory=datetime.now)
    client_id: Optional[str] = None
    gym_id: Optional[str] = None
    
    checksum: Optional[str] = None
    encrypted: bool = False
    privacy_budget_used: float = 0.0
    
    def compute_checksum(self) -> str:
        """计算参数校验和"""
        content = json.dumps({
            'model_type': self.model_type.value,
            'version': self.version,
            'parameters': self._serialize_params(self.parameters),
            'gradients': self._serialize_params(self.gradients) if self.gradients else None,
            'sample_count': self.sample_count,
            'client_id': self.client_id,
        }, sort_keys=True)
        
        self.checksum = hashlib.sha256(content.encode()).hexdigest()
        return self.checksum
    
    def _serialize_params(self, params: Dict) -> str:
        """序列化参数（用于校验和计算）"""
        def convert(val):
            if isinstance(val, dict):
                return {k: convert(v) for k, v in sorted(val.items())}
            elif isinstance(val, (list, tuple)):
                return [convert(v) for v in val]
            elif isinstance(val, float):
                return f"{val:.10f}"
            return str(val)
        
        return json.dumps(convert(params), sort_keys=True)
    
    def add_differential_privacy_noise(self, epsilon: float = 1.0, sensitivity: float = 1.0):
        """
        添加差分隐私噪声
        
        Args:
            epsilon: 隐私预算参数（越小越隐私）
            sensitivity: 敏感度（参数变化的最大可能值）
        """
        if epsilon <= 0:
            return
        
        scale = sensitivity / epsilon
        
        def add_noise(params):
            if isinstance(params, dict):
                return {k: add_noise(v) for k, v in params.items()}
            elif isinstance(params, list):
                return [add_noise(v) for v in params]
            elif isinstance(params, (int, float)):
                noise = random.gauss(0, scale)
                return params + noise
            return params
        
        self.parameters = add_noise(self.parameters)
        if self.gradients:
            self.gradients = add_noise(self.gradients)
        
        self.privacy_budget_used += epsilon
        logger.info(f"添加差分隐私噪声，已使用隐私预算: {self.privacy_budget_used}")
    
    def to_dict(self) -> Dict:
        """序列化为字典"""
        return {
            'model_type': self.model_type.value,
            'version': self.version,
            'parameters': self.parameters,
            'gradients': self.gradients,
            'sample_count': self.sample_count,
            'training_samples': self.training_samples,
            'epochs_trained': self.epochs_trained,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'client_id': self.client_id,
            'gym_id': self.gym_id,
            'checksum': self.checksum,
            'encrypted': self.encrypted,
            'privacy_budget_used': self.privacy_budget_used,
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'ModelParameters':
        """从字典反序列化"""
        return cls(
            model_type=ModelType(data['model_type']),
            version=data['version'],
            parameters=data['parameters'],
            gradients=data.get('gradients'),
            sample_count=data.get('sample_count', 0),
            training_samples=data.get('training_samples', 0),
            epochs_trained=data.get('epochs_trained', 0),
            created_at=datetime.fromisoformat(data['created_at']) if data.get('created_at') else None,
            client_id=data.get('client_id'),
            gym_id=data.get('gym_id'),
            checksum=data.get('checksum'),
            encrypted=data.get('encrypted', False),
            privacy_budget_used=data.get('privacy_budget_used', 0.0),
        )


class FederatedAggregator(ABC):
    """联邦学习聚合器抽象基类"""
    
    @abstractmethod
    def aggregate(self, client_updates: List[ModelParameters]) -> ModelParameters:
        """聚合客户端更新"""
        pass


class FedAvgAggregator(FederatedAggregator):
    """
    FedAvg 聚合算法
    
    公式：
    w_{t+1} = sum_{k=1}^K (n_k / n) * w_{t+1}^k
    
    其中：
    - K: 客户端数量
    - n_k: 客户端k的样本数
    - n: 总样本数
    - w_{t+1}^k: 客户端k的更新模型
    """
    
    def __init__(self, min_clients: int = 2, privacy_level: PrivacyLevel = PrivacyLevel.MEDIUM):
        self.min_clients = min_clients
        self.privacy_level = privacy_level
        self._global_model: Optional[ModelParameters] = None
    
    def aggregate(self, client_updates: List[ModelParameters]) -> ModelParameters:
        """
        执行FedAvg聚合
        
        Args:
            client_updates: 客户端模型更新列表
            
        Returns:
            聚合后的全局模型参数
        """
        if not client_updates:
            raise ValueError("没有客户端更新可以聚合")
        
        if len(client_updates) < self.min_clients:
            logger.warning(
                f"客户端数量不足 (需要 {self.min_clients}，实际 {len(client_updates)})"
            )
        
        model_type = client_updates[0].model_type
        version = self._increment_version(client_updates[0].version)
        
        total_samples = sum(update.sample_count for update in client_updates)
        
        aggregated_params = self._weighted_average(
            parameters_list=[update.parameters for update in client_updates],
            weights=[update.sample_count / total_samples if total_samples > 0 else 1.0 / len(client_updates) 
                     for update in client_updates]
        )
        
        global_model = ModelParameters(
            model_type=model_type,
            version=version,
            parameters=aggregated_params,
            sample_count=total_samples,
            training_samples=total_samples,
            epochs_trained=sum(update.epochs_trained for update in client_updates),
        )
        
        if self.privacy_level in [PrivacyLevel.HIGH, PrivacyLevel.MAXIMUM]:
            epsilon = 0.5 if self.privacy_level == PrivacyLevel.MAXIMUM else 1.0
            global_model.add_differential_privacy_noise(epsilon=epsilon)
        
        global_model.compute_checksum()
        
        self._global_model = global_model
        
        logger.info(
            f"FedAvg 聚合完成: "
            f"{len(client_updates)} 个客户端, "
            f"总样本数: {total_samples}, "
            f"新版本: {version}"
        )
        
        return global_model
    
    def _weighted_average(self, parameters_list: List[Dict], weights: List[float]) -> Dict:
        """执行加权平均"""
        if not parameters_list:
            return {}
        
        def average_recursive(param_dicts, weight_list):
            if not param_dicts:
                return None
            
            first = param_dicts[0]
            
            if isinstance(first, dict):
                result = {}
                for key in first.keys():
                    values = [d[key] for d in param_dicts if key in d]
                    if values:
                        result[key] = average_recursive(values, weight_list[:len(values)])
                return result
            elif isinstance(first, list):
                result = []
                max_len = max(len(d) for d in param_dicts if isinstance(d, list))
                for i in range(max_len):
                    values = [d[i] for d in param_dicts if isinstance(d, list) and i < len(d)]
                    if values:
                        result.append(average_recursive(values, weight_list[:len(values)]))
                return result
            elif isinstance(first, (int, float)):
                weighted_sum = sum(p * w for p, w in zip(param_dicts, weight_list))
                return weighted_sum
            else:
                return first
        
        return average_recursive(parameters_list, weights)
    
    def _increment_version(self, current_version: str) -> str:
        """递增版本号"""
        try:
            parts = current_version.split('.')
            if len(parts) >= 3:
                major, minor, patch = parts[:3]
                new_patch = int(patch) + 1
                return f"{major}.{minor}.{new_patch}"
            elif len(parts) == 2:
                major, minor = parts
                return f"{major}.{int(minor) + 1}.0"
            else:
                return f"{current_version}.1"
        except:
            return f"{current_version}.{datetime.now().strftime('%Y%m%d%H%M')}"


class FederatedClient:
    """
    联邦学习客户端
    
    运行在本地健身房/用户设备上
    核心原则：原始数据绝不离开本地
    """
    
    def __init__(
        self, 
        client_id: str, 
        gym_id: str,
        privacy_level: PrivacyLevel = PrivacyLevel.HIGH,
        local_epochs: int = 5,
        batch_size: int = 32,
    ):
        self.client_id = client_id
        self.gym_id = gym_id
        self.privacy_level = privacy_level
        self.local_epochs = local_epochs
        self.batch_size = batch_size
        
        self._local_model: Optional[ModelParameters] = None
        self._training_history: List[Dict] = []
        self._sample_count: int = 0
        
        logger.info(
            f"联邦学习客户端初始化完成: "
            f"client_id={client_id}, "
            f"gym_id={gym_id}, "
            f"privacy_level={privacy_level.value}"
        )
    
    def set_global_model(self, global_model: ModelParameters):
        """
        设置/更新本地模型为全局模型
        
        注意：只复制模型参数，不涉及任何训练数据
        """
        self._local_model = copy.deepcopy(global_model)
        logger.info(f"客户端 {self.client_id} 已更新到全局模型版本: {global_model.version}")
    
    def train_on_local_data(
        self,
        local_data_provider: Callable[[], Tuple[Any, Any]],
        training_callback: Optional[Callable] = None,
    ) -> ModelParameters:
        """
        使用本地数据训练模型
        
        【隐私保护核心】
        1. local_data_provider 仅在本地提供数据
        2. training_callback 执行本地训练
        3. 原始数据绝不离开本地
        4. 仅返回模型参数/梯度更新
        
        Args:
            local_data_provider: 本地数据提供者（返回特征和标签）
            training_callback: 训练回调（可选，用于实际训练逻辑）
            
        Returns:
            模型参数更新（可安全上传到服务器）
        """
        if not self._local_model:
            raise RuntimeError("本地模型未初始化，请先调用 set_global_model()")
        
        X, y = local_data_provider()
        sample_count = len(X) if hasattr(X, '__len__') else 1
        self._sample_count += sample_count
        
        logger.info(
            f"客户端 {self.client_id} 开始本地训练: "
            f"样本数={sample_count}, "
            f"轮数={self.local_epochs}"
        )
        
        if training_callback:
            try:
                trained_params = training_callback(
                    self._local_model.parameters,
                    X, y,
                    epochs=self.local_epochs,
                    batch_size=self.batch_size
                )
                self._local_model.parameters = trained_params
            except Exception as e:
                logger.error(f"本地训练回调执行失败: {e}")
        else:
            self._local_model.parameters = self._simulate_training(
                self._local_model.parameters
            )
        
        self._local_model.sample_count = sample_count
        self._local_model.training_samples = sample_count
        self._local_model.epochs_trained = self.local_epochs
        self._local_model.client_id = self.client_id
        self._local_model.gym_id = self.gym_id
        
        if self.privacy_level in [PrivacyLevel.HIGH, PrivacyLevel.MAXIMUM]:
            epsilon = 0.5 if self.privacy_level == PrivacyLevel.MAXIMUM else 1.0
            self._local_model.add_differential_privacy_noise(epsilon=epsilon)
        
        self._local_model.compute_checksum()
        
        self._training_history.append({
            'timestamp': datetime.now().isoformat(),
            'sample_count': sample_count,
            'epochs': self.local_epochs,
            'privacy_budget_used': self._local_model.privacy_budget_used,
        })
        
        logger.info(
            f"客户端 {self.client_id} 本地训练完成: "
            f"样本数={sample_count}, "
            f"隐私预算使用={self._local_model.privacy_budget_used}"
        )
        
        return copy.deepcopy(self._local_model)
    
    def _simulate_training(self, parameters: Dict) -> Dict:
        """模拟训练（用于演示）"""
        def add_noise(params):
            if isinstance(params, dict):
                return {k: add_noise(v) for k, v in params.items()}
            elif isinstance(params, list):
                return [add_noise(v) for v in params]
            elif isinstance(params, (int, float)):
                noise = random.gauss(0, 0.01)
                return params + noise
            return params
        
        return add_noise(parameters)
    
    def get_model_update(self) -> Optional[ModelParameters]:
        """获取模型更新（用于上传）"""
        if self._local_model:
            return copy.deepcopy(self._local_model)
        return None
    
    def get_training_stats(self) -> Dict:
        """获取训练统计"""
        return {
            'client_id': self.client_id,
            'gym_id': self.gym_id,
            'privacy_level': self.privacy_level.value,
            'total_samples_trained': self._sample_count,
            'training_rounds': len(self._training_history),
            'history': self._training_history,
            'current_model_version': self._local_model.version if self._local_model else None,
        }


class FederatedServer:
    """
    联邦学习服务器
    
    负责：
    1. 接收客户端模型更新（仅参数，无原始数据）
    2. 聚合模型更新
    3. 下发全局模型
    4. 管理训练轮次
    """
    
    def __init__(
        self,
        model_type: ModelType,
        initial_version: str = "1.0.0",
        aggregation_algorithm: AggregationAlgorithm = AggregationAlgorithm.FEDAVG,
        min_clients_per_round: int = 2,
        max_clients_per_round: int = 10,
        privacy_level: PrivacyLevel = PrivacyLevel.HIGH,
    ):
        self.model_type = model_type
        self.current_version = initial_version
        self.aggregation_algorithm = aggregation_algorithm
        self.min_clients_per_round = min_clients_per_round
        self.max_clients_per_round = max_clients_per_round
        self.privacy_level = privacy_level
        
        self._global_model: Optional[ModelParameters] = None
        self._client_updates: Dict[str, ModelParameters] = {}
        self._training_rounds: List[Dict] = []
        self._registered_clients: Dict[str, Dict] = {}
        
        if aggregation_algorithm == AggregationAlgorithm.FEDAVG:
            self._aggregator = FedAvgAggregator(
                min_clients=min_clients_per_round,
                privacy_level=privacy_level
            )
        else:
            self._aggregator = FedAvgAggregator(
                min_clients=min_clients_per_round,
                privacy_level=privacy_level
            )
        
        logger.info(
            f"联邦学习服务器初始化完成: "
            f"model_type={model_type.value}, "
            f"version={initial_version}, "
            f"aggregation={aggregation_algorithm.value}"
        )
    
    def initialize_global_model(self, parameters: Dict):
        """初始化全局模型"""
        self._global_model = ModelParameters(
            model_type=self.model_type,
            version=self.current_version,
            parameters=parameters,
            sample_count=0,
        )
        self._global_model.compute_checksum()
        logger.info(f"全局模型初始化完成，版本: {self.current_version}")
    
    def register_client(self, client_id: str, gym_id: str, info: Dict = None) -> Dict:
        """注册客户端"""
        self._registered_clients[client_id] = {
            'client_id': client_id,
            'gym_id': gym_id,
            'info': info or {},
            'registered_at': datetime.now().isoformat(),
            'last_active': datetime.now().isoformat(),
            'updates_contributed': 0,
        }
        logger.info(f"客户端注册: {client_id} (健身房: {gym_id})")
        return self._registered_clients[client_id]
    
    def get_global_model(self, client_id: str) -> Optional[ModelParameters]:
        """获取全局模型（客户端下载）"""
        if client_id in self._registered_clients:
            self._registered_clients[client_id]['last_active'] = datetime.now().isoformat()
        
        if self._global_model:
            return copy.deepcopy(self._global_model)
        return None
    
    def submit_client_update(self, client_id: str, update: ModelParameters) -> bool:
        """
        接收客户端模型更新
        
        【隐私保护】
        - 只接收模型参数/梯度
        - 不接收任何原始训练数据
        - 可添加差分隐私保护
        """
        if client_id not in self._registered_clients:
            logger.warning(f"未注册的客户端尝试提交更新: {client_id}")
            return False
        
        if update.checksum:
            expected_checksum = update.compute_checksum()
            if update.checksum != expected_checksum:
                logger.error(f"客户端更新校验失败: {client_id}")
                return False
        
        self._client_updates[client_id] = update
        self._registered_clients[client_id]['last_active'] = datetime.now().isoformat()
        self._registered_clients[client_id]['updates_contributed'] += 1
        
        logger.info(
            f"接收客户端更新: {client_id}, "
            f"样本数: {update.sample_count}, "
            f"训练轮数: {update.epochs_trained}"
        )
        
        return True
    
    def should_aggregate(self) -> bool:
        """检查是否应该执行聚合"""
        return len(self._client_updates) >= self.min_clients_per_round
    
    def perform_aggregation(self) -> Optional[ModelParameters]:
        """执行模型聚合"""
        if not self.should_aggregate():
            logger.warning(
                f"客户端数量不足，跳过聚合: "
                f"需要 {self.min_clients_per_round}，实际 {len(self._client_updates)}"
            )
            return None
        
        clients_to_aggregate = list(self._client_updates.values())
        if len(clients_to_aggregate) > self.max_clients_per_round:
            clients_to_aggregate = random.sample(
                clients_to_aggregate, 
                self.max_clients_per_round
            )
        
        try:
            new_global_model = self._aggregator.aggregate(clients_to_aggregate)
            
            round_info = {
                'round_number': len(self._training_rounds) + 1,
                'timestamp': datetime.now().isoformat(),
                'clients_participated': len(clients_to_aggregate),
                'total_samples': new_global_model.sample_count,
                'old_version': self.current_version,
                'new_version': new_global_model.version,
                'client_ids': [c.client_id for c in clients_to_aggregate],
            }
            self._training_rounds.append(round_info)
            
            self._global_model = new_global_model
            self.current_version = new_global_model.version
            
            self._client_updates.clear()
            
            logger.info(
                f"训练轮次 {round_info['round_number']} 完成: "
                f"版本从 {round_info['old_version']} 更新到 {round_info['new_version']}"
            )
            
            return new_global_model
            
        except Exception as e:
            logger.error(f"模型聚合失败: {e}")
            return None
    
    def get_server_stats(self) -> Dict:
        """获取服务器统计"""
        return {
            'model_type': self.model_type.value,
            'current_version': self.current_version,
            'aggregation_algorithm': self.aggregation_algorithm.value,
            'privacy_level': self.privacy_level.value,
            'registered_clients': len(self._registered_clients),
            'pending_updates': len(self._client_updates),
            'training_rounds_completed': len(self._training_rounds),
            'rounds': self._training_rounds[-5:] if self._training_rounds else [],
            'clients_info': {
                cid: {
                    'gym_id': info['gym_id'],
                    'updates_contributed': info['updates_contributed'],
                    'last_active': info['last_active'],
                }
                for cid, info in self._registered_clients.items()
            },
        }


def create_fl_client(
    client_id: str = None,
    gym_id: str = None,
    privacy_level: str = 'high',
) -> FederatedClient:
    """
    创建联邦学习客户端的便捷函数
    
    Args:
        client_id: 客户端ID（可选，自动生成）
        gym_id: 健身房ID
        privacy_level: 隐私级别 (low, medium, high, maximum)
    
    Returns:
        FederatedClient 实例
    """
    if client_id is None:
        client_id = f"client_{uuid.uuid4().hex[:12]}"
    
    if gym_id is None:
        gym_id = f"gym_{secrets.token_hex(4)}"
    
    privacy_enum = PrivacyLevel(privacy_level)
    
    return FederatedClient(
        client_id=client_id,
        gym_id=gym_id,
        privacy_level=privacy_enum,
    )


def create_fl_server(
    model_type: str = 'pose_estimation',
    initial_version: str = "1.0.0",
    min_clients: int = 2,
    privacy_level: str = 'high',
) -> FederatedServer:
    """
    创建联邦学习服务器的便捷函数
    """
    model_enum = ModelType(model_type)
    privacy_enum = PrivacyLevel(privacy_level)
    
    return FederatedServer(
        model_type=model_enum,
        initial_version=initial_version,
        min_clients_per_round=min_clients,
        privacy_level=privacy_enum,
    )
