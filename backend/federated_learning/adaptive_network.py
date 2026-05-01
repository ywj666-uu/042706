"""
自适应超时与网络质量评估模块

核心功能：
1. 网络质量评估器 - 实时评估网络质量
2. 历史数据追踪器 - 记录客户端历史表现
3. 自适应超时算法 - 根据网络波动动态调整超时阈值
4. 优化的慢客户端检测 - 结合历史数据综合评估
5. 可配置校验规则 - 灵活的校验策略
6. 高级降级策略 - 优先聚合快速响应客户端

针对长春复杂网络环境的深度优化：
- 考虑冬季低温对设备性能的影响
- 考虑偏远区域网络不稳定
- 考虑不同时段网络拥塞程度
"""

import hashlib
import json
import logging
import math
import statistics
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple, Union, Deque
from collections import defaultdict, deque

import copy

logger = logging.getLogger(__name__)


class NetworkQuality(Enum):
    """网络质量等级"""
    EXCELLENT = 'excellent'
    GOOD = 'good'
    FAIR = 'fair'
    POOR = 'poor'
    CRITICAL = 'critical'


class NetworkQualityAssessor:
    """
    网络质量评估器
    
    功能：
    1. 实时评估当前网络质量
    2. 考虑时间因素（高峰时段、非高峰时段）
    3. 考虑地域因素（长春不同区域网络差异）
    4. 考虑季节性因素（冬季设备性能影响）
    """
    
    TIME_PERIODS = {
        'early_morning': {'start_hour': 0, 'end_hour': 6, 'factor': 0.8},
        'morning_peak': {'start_hour': 6, 'end_hour': 9, 'factor': 1.5},
        'workday': {'start_hour': 9, 'end_hour': 12, 'factor': 1.0},
        'lunch_peak': {'start_hour': 12, 'end_hour': 14, 'factor': 1.3},
        'afternoon': {'start_hour': 14, 'end_hour': 18, 'factor': 1.0},
        'evening_peak': {'start_hour': 18, 'end_hour': 22, 'factor': 1.8},
        'night': {'start_hour': 22, 'end_hour': 24, 'factor': 0.9},
    }
    
    LOCATION_FACTORS = {
        'urban_center': 1.0,
        'suburban': 1.3,
        'rural': 1.8,
        'industrial': 1.5,
        'commercial': 1.2,
    }
    
    SEASON_FACTORS = {
        'spring': {'start_month': 3, 'end_month': 5, 'factor': 1.0},
        'summer': {'start_month': 6, 'end_month': 8, 'factor': 0.95},
        'autumn': {'start_month': 9, 'end_month': 11, 'factor': 1.0},
        'winter': {'start_month': 12, 'end_month': 2, 'factor': 1.3},
    }
    
    def __init__(self):
        self._location_cache: Dict[str, str] = {}
        self._quality_history: Deque[Dict] = deque(maxlen=100)
    
    def assess_current_quality(
        self,
        recent_latencies: List[float] = None,
        location: str = None,
        gym_id: str = None,
    ) -> Dict[str, Any]:
        """
        评估当前网络质量
        
        Args:
            recent_latencies: 最近的延迟数据（毫秒）
            location: 地理位置类型
            gym_id: 健身房ID
            
        Returns:
            网络质量评估结果
        """
        now = datetime.now()
        
        time_factor = self._get_time_factor(now)
        season_factor = self._get_season_factor(now)
        
        location_factor = 1.0
        if location and location in self.LOCATION_FACTORS:
            location_factor = self.LOCATION_FACTORS[location]
        elif gym_id and gym_id in self._location_cache:
            location_factor = self.LOCATION_FACTORS.get(
                self._location_cache[gym_id], 1.0
            )
        
        latency_factor = 1.0
        latency_stats = {}
        if recent_latencies and len(recent_latencies) > 0:
            latency_stats = self._analyze_latencies(recent_latencies)
            latency_factor = latency_stats.get('factor', 1.0)
        
        base_quality_score = 100.0
        base_quality_score /= time_factor
        base_quality_score /= season_factor
        base_quality_score /= location_factor
        base_quality_score /= latency_factor
        
        quality, quality_score = self._score_to_quality(base_quality_score)
        
        result = {
            'quality': quality.value,
            'quality_score': round(quality_score, 2),
            'factors': {
                'time': time_factor,
                'season': season_factor,
                'location': location_factor,
                'latency': latency_factor,
            },
            'current_time': now.isoformat(),
            'time_period': self._get_time_period(now),
            'season': self._get_season(now),
            'latency_stats': latency_stats,
        }
        
        self._quality_history.append(result)
        
        return result
    
    def _get_time_factor(self, now: datetime) -> float:
        """获取时间因子"""
        hour = now.hour
        
        for period_name, period_data in self.TIME_PERIODS.items():
            if period_data['start_hour'] <= hour < period_data['end_hour']:
                return period_data['factor']
        
        return 1.0
    
    def _get_time_period(self, now: datetime) -> str:
        """获取当前时段"""
        hour = now.hour
        
        for period_name, period_data in self.TIME_PERIODS.items():
            if period_data['start_hour'] <= hour < period_data['end_hour']:
                return period_name
        
        return 'unknown'
    
    def _get_season_factor(self, now: datetime) -> float:
        """获取季节因子"""
        month = now.month
        
        for season_name, season_data in self.SEASON_FACTORS.items():
            if season_name == 'winter':
                if month == 12 or month <= 2:
                    return season_data['factor']
            else:
                if season_data['start_month'] <= month <= season_data['end_month']:
                    return season_data['factor']
        
        return 1.0
    
    def _get_season(self, now: datetime) -> str:
        """获取当前季节"""
        month = now.month
        
        for season_name, season_data in self.SEASON_FACTORS.items():
            if season_name == 'winter':
                if month == 12 or month <= 2:
                    return season_name
            else:
                if season_data['start_month'] <= month <= season_data['end_month']:
                    return season_name
        
        return 'unknown'
    
    def _analyze_latencies(self, latencies: List[float]) -> Dict[str, Any]:
        """分析延迟数据"""
        if not latencies:
            return {}
        
        try:
            avg_latency = statistics.mean(latencies)
            median_latency = statistics.median(latencies)
            max_latency = max(latencies)
            min_latency = min(latencies)
            
            if len(latencies) >= 2:
                std_dev = statistics.stdev(latencies)
            else:
                std_dev = 0
            
            jitter = std_dev / avg_latency if avg_latency > 0 else 0
            
            if avg_latency < 50:
                factor = 0.8
            elif avg_latency < 100:
                factor = 1.0
            elif avg_latency < 200:
                factor = 1.3
            elif avg_latency < 500:
                factor = 1.8
            else:
                factor = 2.5
            
            if jitter > 0.5:
                factor *= 1.3
            
            return {
                'average_ms': round(avg_latency, 2),
                'median_ms': round(median_latency, 2),
                'max_ms': round(max_latency, 2),
                'min_ms': round(min_latency, 2),
                'std_dev_ms': round(std_dev, 2),
                'jitter_ratio': round(jitter, 3),
                'factor': factor,
            }
        except Exception as e:
            logger.error(f"延迟分析失败: {e}")
            return {}
    
    def _score_to_quality(self, score: float) -> Tuple[NetworkQuality, float]:
        """将分数转换为质量等级"""
        if score >= 90:
            return NetworkQuality.EXCELLENT, min(score, 100)
        elif score >= 75:
            return NetworkQuality.GOOD, score
        elif score >= 60:
            return NetworkQuality.FAIR, score
        elif score >= 40:
            return NetworkQuality.POOR, score
        else:
            return NetworkQuality.CRITICAL, max(score, 0)
    
    def get_recent_quality_trend(self, count: int = 10) -> Dict[str, Any]:
        """获取最近的质量趋势"""
        if not self._quality_history:
            return {'trend': 'unknown', 'samples': 0}
        
        recent = list(self._quality_history)[-count:]
        
        scores = [q['quality_score'] for q in recent]
        avg_score = statistics.mean(scores) if scores else 0
        
        if len(scores) >= 2:
            first_half = scores[:len(scores)//2]
            second_half = scores[len(scores)//2:]
            
            first_avg = statistics.mean(first_half)
            second_avg = statistics.mean(second_half)
            
            if second_avg > first_avg + 5:
                trend = 'improving'
            elif second_avg < first_avg - 5:
                trend = 'degrading'
            else:
                trend = 'stable'
        else:
            trend = 'insufficient_data'
        
        return {
            'trend': trend,
            'average_score': round(avg_score, 2),
            'samples': len(recent),
            'recent_samples': recent,
        }


class ClientPerformanceTracker:
    """
    客户端性能追踪器
    
    功能：
    1. 记录客户端历史表现
    2. 分析客户端网络稳定性
    3. 预测客户端可能的行为
    4. 用于优化慢客户端检测
    """
    
    MAX_HISTORY_ENTRIES = 50
    
    def __init__(self):
        self._client_history: Dict[str, Deque[Dict]] = defaultdict(
            lambda: deque(maxlen=self.MAX_HISTORY_ENTRIES)
        )
        self._client_stats: Dict[str, Dict] = {}
        self._lock = threading.Lock()
    
    def record_client_performance(
        self,
        client_id: str,
        response_time_ms: float,
        success: bool,
        update_size_bytes: int = 0,
        network_quality: str = None,
        round_number: int = 0,
    ):
        """记录客户端性能"""
        with self._lock:
            entry = {
                'timestamp': datetime.now().isoformat(),
                'response_time_ms': response_time_ms,
                'success': success,
                'update_size_bytes': update_size,
                'network_quality': network_quality,
                'round_number': round_number,
            }
            
            self._client_history[client_id].append(entry)
            self._update_client_stats(client_id, entry)
    
    def _update_client_stats(self, client_id: str, new_entry: Dict):
        """更新客户端统计"""
        if client_id not in self._client_stats:
            self._client_stats[client_id] = {
                'total_requests': 0,
                'successful_requests': 0,
                'response_times': [],
                'total_bytes': 0,
                'first_seen': datetime.now().isoformat(),
                'last_seen': datetime.now().isoformat(),
            }
        
        stats = self._client_stats[client_id]
        stats['total_requests'] += 1
        stats['last_seen'] = datetime.now().isoformat()
        
        if new_entry['success']:
            stats['successful_requests'] += 1
            stats['response_times'].append(new_entry['response_time_ms'])
            stats['total_bytes'] += new_entry['update_size_bytes']
            
            if len(stats['response_times']) > 100:
                stats['response_times'] = stats['response_times'][-100:]
    
    def get_client_stats(self, client_id: str) -> Optional[Dict]:
        """获取客户端统计"""
        with self._lock:
            if client_id not in self._client_stats:
                return None
            
            stats = self._client_stats[client_id].copy()
            
            response_times = stats.get('response_times', [])
            if response_times:
                stats['avg_response_time_ms'] = round(statistics.mean(response_times), 2)
                stats['median_response_time_ms'] = round(statistics.median(response_times), 2)
                if len(response_times) >= 2:
                    stats['response_time_std_dev_ms'] = round(statistics.stdev(response_times), 2)
                stats['min_response_time_ms'] = round(min(response_times), 2)
                stats['max_response_time_ms'] = round(max(response_times), 2)
            
            if stats['total_requests'] > 0:
                stats['success_rate'] = round(
                    stats['successful_requests'] / stats['total_requests'] * 100, 2
                )
            
            return stats
    
    def is_slow_client(
        self,
        client_id: str,
        current_response_time_ms: float = None,
        threshold_factor: float = 2.0,
        absolute_threshold_ms: float = 5000,
    ) -> Tuple[bool, Dict]:
        """
        判断是否为慢客户端
        
        Args:
            client_id: 客户端ID
            current_response_time_ms: 当前响应时间
            threshold_factor: 相对于历史平均的倍数因子
            absolute_threshold_ms: 绝对阈值（毫秒）
            
        Returns:
            (是否为慢客户端, 详细信息)
        """
        with self._lock:
            stats = self.get_client_stats(client_id)
            
            result = {
                'is_slow': False,
                'reason': None,
                'details': {},
            }
            
            if not stats:
                if current_response_time_ms and current_response_time_ms > absolute_threshold_ms:
                    result['is_slow'] = True
                    result['reason'] = 'exceeds_absolute_threshold'
                    result['details'] = {
                        'current_response_time_ms': current_response_time_ms,
                        'absolute_threshold_ms': absolute_threshold_ms,
                    }
                return result['is_slow'], result
            
            avg_response = stats.get('avg_response_time_ms', 0)
            success_rate = stats.get('success_rate', 100)
            
            result['details'] = {
                'client_id': client_id,
                'avg_response_time_ms': avg_response,
                'success_rate': success_rate,
                'total_requests': stats['total_requests'],
            }
            
            if current_response_time_ms:
                result['details']['current_response_time_ms'] = current_response_time_ms
                
                if current_response_time_ms > absolute_threshold_ms:
                    result['is_slow'] = True
                    result['reason'] = 'exceeds_absolute_threshold'
                
                if avg_response > 0 and current_response_time_ms > avg_response * threshold_factor:
                    result['is_slow'] = True
                    result['reason'] = 'exceeds_historical_average'
                    result['details']['threshold_factor'] = threshold_factor
                    result['details']['calculated_threshold_ms'] = avg_response * threshold_factor
            
            if success_rate < 70:
                result['is_slow'] = True
                result['reason'] = 'low_success_rate'
                result['details']['min_success_rate_threshold'] = 70
            
            if avg_response > 2000:
                result['is_slow'] = True
                result['reason'] = 'historically_slow'
            
            return result['is_slow'], result
    
    def get_all_clients_ranking(self) -> List[Dict]:
        """获取所有客户端性能排名"""
        with self._lock:
            rankings = []
            
            for client_id, stats in self._client_stats.items():
                avg_response = stats.get('avg_response_time_ms', float('inf'))
                success_rate = stats.get('success_rate', 0)
                
                score = success_rate / (avg_response + 1) * 1000
                
                rankings.append({
                    'client_id': client_id,
                    'avg_response_time_ms': avg_response,
                    'success_rate': success_rate,
                    'total_requests': stats['total_requests'],
                    'performance_score': round(score, 2),
                })
            
            rankings.sort(key=lambda x: x['performance_score'], reverse=True)
            
            return rankings


class AdaptiveTimeoutCalculator:
    """
    自适应超时计算器
    
    功能：
    1. 根据网络质量动态调整超时阈值
    2. 考虑客户端历史表现
    3. 考虑当前聚合轮次状态
    4. 提供多级超时策略
    """
    
    BASE_TIMEOUT_MS = 300000
    
    NETWORK_QUALITY_FACTORS = {
        NetworkQuality.EXCELLENT.value: 0.7,
        NetworkQuality.GOOD.value: 1.0,
        NetworkQuality.FAIR.value: 1.3,
        NetworkQuality.POOR.value: 1.8,
        NetworkQuality.CRITICAL.value: 2.5,
    }
    
    CLIENT_PERFORMANCE_FACTORS = {
        'excellent': 0.8,
        'good': 1.0,
        'average': 1.2,
        'poor': 1.5,
        'critical': 2.0,
    }
    
    def __init__(
        self,
        base_timeout_ms: int = None,
        min_timeout_ms: int = 60000,
        max_timeout_ms: int = 900000,
    ):
        self.base_timeout_ms = base_timeout_ms or self.BASE_TIMEOUT_MS
        self.min_timeout_ms = min_timeout_ms
        self.max_timeout_ms = max_timeout_ms
        
        self._network_assessor = NetworkQualityAssessor()
    
    def calculate_timeout(
        self,
        network_quality: str = None,
        client_performance: str = None,
        round_progress: float = 0.0,
        recent_latencies: List[float] = None,
        current_clients_count: int = 0,
        target_clients_count: int = 0,
    ) -> Dict[str, Any]:
        """
        计算自适应超时
        
        Args:
            network_quality: 网络质量等级
            client_performance: 客户端性能等级
            round_progress: 当前轮次进度 (0.0 - 1.0)
            recent_latencies: 最近的延迟数据
            current_clients_count: 当前已提交客户端数
            target_clients_count: 目标客户端数
            
        Returns:
            超时计算结果
        """
        if network_quality is None and recent_latencies:
            assessment = self._network_assessor.assess_current_quality(
                recent_latencies=recent_latencies
            )
            network_quality = assessment['quality']
        
        timeout_ms = self.base_timeout_ms
        
        if network_quality and network_quality in self.NETWORK_QUALITY_FACTORS:
            network_factor = self.NETWORK_QUALITY_FACTORS[network_quality]
            timeout_ms *= network_factor
        else:
            network_factor = 1.0
        
        if client_performance and client_performance in self.CLIENT_PERFORMANCE_FACTORS:
            performance_factor = self.CLIENT_PERFORMANCE_FACTORS[client_performance]
            timeout_ms *= performance_factor
        else:
            performance_factor = 1.0
        
        if target_clients_count > 0 and current_clients_count > 0:
            progress_factor = 1.0 + (1.0 - round_progress) * 0.5
            timeout_ms *= progress_factor
        else:
            progress_factor = 1.0
        
        timeout_ms = max(self.min_timeout_ms, min(self.max_timeout_ms, timeout_ms))
        
        stages = self._calculate_timeout_stages(timeout_ms)
        
        return {
            'timeout_ms': round(timeout_ms),
            'timeout_seconds': round(timeout_ms / 1000, 1),
            'factors': {
                'base_ms': self.base_timeout_ms,
                'network_quality': network_quality,
                'network_factor': network_factor,
                'client_performance': client_performance,
                'performance_factor': performance_factor,
                'progress_factor': progress_factor,
            },
            'stages': stages,
            'min_timeout_ms': self.min_timeout_ms,
            'max_timeout_ms': self.max_timeout_ms,
        }
    
    def _calculate_timeout_stages(self, total_timeout_ms: float) -> Dict[str, float]:
        """计算超时阶段"""
        return {
            'early_warning_ms': round(total_timeout_ms * 0.3),
            'warning_ms': round(total_timeout_ms * 0.5),
            'critical_ms': round(total_timeout_ms * 0.75),
            'final_ms': round(total_timeout_ms),
        }
    
    def get_timeout_for_client(
        self,
        client_id: str,
        performance_tracker: ClientPerformanceTracker,
        recent_latencies: List[float] = None,
    ) -> Dict[str, Any]:
        """
        为特定客户端计算超时
        
        Args:
            client_id: 客户端ID
            performance_tracker: 性能追踪器
            recent_latencies: 最近延迟数据
            
        Returns:
            超时计算结果
        """
        stats = performance_tracker.get_client_stats(client_id)
        
        client_performance = 'average'
        
        if stats:
            avg_response = stats.get('avg_response_time_ms', float('inf'))
            success_rate = stats.get('success_rate', 50)
            
            if avg_response < 500 and success_rate >= 95:
                client_performance = 'excellent'
            elif avg_response < 1000 and success_rate >= 85:
                client_performance = 'good'
            elif avg_response < 2000 and success_rate >= 70:
                client_performance = 'average'
            elif avg_response < 5000:
                client_performance = 'poor'
            else:
                client_performance = 'critical'
        
        return self.calculate_timeout(
            client_performance=client_performance,
            recent_latencies=recent_latencies,
        )


class ConfigurableValidator:
    """
    可配置的校验器
    
    功能：
    1. 允许根据场景配置校验规则
    2. 支持多种校验策略
    3. 可自定义校验阈值
    """
    
    DEFAULT_RULES = {
        'parameter_size': {
            'enabled': True,
            'max_bytes': 50 * 1024 * 1024,
            'warning_threshold_bytes': 40 * 1024 * 1024,
        },
        'sample_count': {
            'enabled': True,
            'min': 1,
            'max': 10000000,
        },
        'epochs': {
            'enabled': True,
            'min': 0,
            'max': 1000,
            'warning_threshold': 100,
        },
        'numeric_values': {
            'enabled': True,
            'check_nan': True,
            'check_infinity': True,
            'max_abs_value': 1e10,
            'warning_threshold': 1e8,
        },
        'structure': {
            'enabled': True,
            'allow_custom_structure': False,
            'required_keys': ['layers', 'weights', 'biases'],
            'at_least_one_required': True,
        },
    }
    
    SCENE_PRESETS = {
        'development': {
            'parameter_size': {'max_bytes': 100 * 1024 * 1024},
            'numeric_values': {'max_abs_value': 1e12},
            'structure': {'allow_custom_structure': True},
        },
        'production_strict': {
            'parameter_size': {'max_bytes': 30 * 1024 * 1024},
            'sample_count': {'min': 10, 'max': 1000000},
            'structure': {'allow_custom_structure': False},
        },
        'research': {
            'parameter_size': {'max_bytes': 200 * 1024 * 1024},
            'numeric_values': {'check_nan': False, 'max_abs_value': 1e15},
            'structure': {'allow_custom_structure': True},
        },
        'changchun_winter': {
            'parameter_size': {'max_bytes': 60 * 1024 * 1024},
            'numeric_values': {'max_abs_value': 1e11},
            'structure': {'allow_custom_structure': True},
            '_comment': '长春冬季优化 - 考虑设备性能下降',
        },
    }
    
    def __init__(self, rules: Dict = None, scene_preset: str = None):
        self._rules = copy.deepcopy(self.DEFAULT_RULES)
        
        if scene_preset and scene_preset in self.SCENE_PRESETS:
            self.apply_preset(scene_preset)
        
        if rules:
            self.update_rules(rules)
        
        self._validation_history: Deque[Dict] = deque(maxlen=100)
    
    def apply_preset(self, preset_name: str):
        """应用预设场景"""
        if preset_name not in self.SCENE_PRESETS:
            logger.warning(f"未知的预设场景: {preset_name}")
            return
        
        preset = self.SCENE_PRESETS[preset_name]
        
        for rule_name, updates in preset.items():
            if rule_name.startswith('_'):
                continue
            
            if rule_name in self._rules:
                self._rules[rule_name].update(updates)
        
        logger.info(f"已应用预设场景: {preset_name}")
    
    def update_rules(self, rules: Dict):
        """更新校验规则"""
        for rule_name, updates in rules.items():
            if rule_name in self._rules:
                self._rules[rule_name].update(updates)
    
    def get_current_rules(self) -> Dict:
        """获取当前规则"""
        return copy.deepcopy(self._rules)
    
    def validate(
        self,
        parameters: Dict,
        sample_count: int = 0,
        epochs_trained: int = 0,
    ) -> Tuple[bool, List[Dict], List[Dict]]:
        """
        执行校验
        
        Returns:
            (是否通过, 错误列表, 警告列表)
        """
        errors = []
        warnings = []
        
        if self._rules['parameter_size']['enabled']:
            result = self._validate_parameter_size(parameters)
            if result['error']:
                errors.append(result['error'])
            if result['warning']:
                warnings.append(result['warning'])
        
        if self._rules['sample_count']['enabled']:
            result = self._validate_sample_count(sample_count)
            if result['error']:
                errors.append(result['error'])
            if result['warning']:
                warnings.append(result['warning'])
        
        if self._rules['epochs']['enabled']:
            result = self._validate_epochs(epochs_trained)
            if result['error']:
                errors.append(result['error'])
            if result['warning']:
                warnings.append(result['warning'])
        
        if self._rules['numeric_values']['enabled']:
            result = self._validate_numeric_values(parameters)
            errors.extend(result['errors'])
            warnings.extend(result['warnings'])
        
        if self._rules['structure']['enabled']:
            result = self._validate_structure(parameters)
            if result['error']:
                errors.append(result['error'])
            if result['warning']:
                warnings.append(result['warning'])
        
        is_valid = len(errors) == 0
        
        self._validation_history.append({
            'timestamp': datetime.now().isoformat(),
            'is_valid': is_valid,
            'error_count': len(errors),
            'warning_count': len(warnings),
        })
        
        return is_valid, errors, warnings
    
    def _validate_parameter_size(self, parameters: Dict) -> Dict:
        """校验参数大小"""
        rule = self._rules['parameter_size']
        result = {'error': None, 'warning': None}
        
        try:
            size_bytes = len(json.dumps(parameters).encode('utf-8'))
            
            if size_bytes > rule['max_bytes']:
                result['error'] = {
                    'code': 'size_exceeded',
                    'message': f'参数大小超过限制: {size_bytes} 字节 > {rule["max_bytes"]} 字节',
                    'size_bytes': size_bytes,
                    'max_bytes': rule['max_bytes'],
                }
            elif size_bytes > rule['warning_threshold_bytes']:
                result['warning'] = {
                    'code': 'size_warning',
                    'message': f'参数大小接近上限: {size_bytes} 字节',
                    'size_bytes': size_bytes,
                    'warning_threshold_bytes': rule['warning_threshold_bytes'],
                }
        except Exception as e:
            result['error'] = {
                'code': 'size_check_failed',
                'message': f'参数大小检查失败: {str(e)}',
            }
        
        return result
    
    def _validate_sample_count(self, sample_count: int) -> Dict:
        """校验样本数"""
        rule = self._rules['sample_count']
        result = {'error': None, 'warning': None}
        
        if sample_count < rule['min']:
            result['error'] = {
                'code': 'sample_count_too_low',
                'message': f'样本数过少: {sample_count} < 最小值 {rule["min"]}',
                'sample_count': sample_count,
                'min': rule['min'],
            }
        elif sample_count > rule['max']:
            result['error'] = {
                'code': 'sample_count_too_high',
                'message': f'样本数过多: {sample_count} > 最大值 {rule["max"]}',
                'sample_count': sample_count,
                'max': rule['max'],
            }
        
        return result
    
    def _validate_epochs(self, epochs_trained: int) -> Dict:
        """校验训练轮数"""
        rule = self._rules['epochs']
        result = {'error': None, 'warning': None}
        
        if epochs_trained < rule['min']:
            result['error'] = {
                'code': 'epochs_too_low',
                'message': f'训练轮数过少: {epochs_trained} < 最小值 {rule["min"]}',
                'epochs_trained': epochs_trained,
                'min': rule['min'],
            }
        elif epochs_trained > rule['max']:
            result['error'] = {
                'code': 'epochs_too_high',
                'message': f'训练轮数过多: {epochs_trained} > 最大值 {rule["max"]}',
                'epochs_trained': epochs_trained,
                'max': rule['max'],
            }
        elif epochs_trained > rule['warning_threshold']:
            result['warning'] = {
                'code': 'epochs_warning',
                'message': f'训练轮数较高: {epochs_trained}',
                'epochs_trained': epochs_trained,
                'warning_threshold': rule['warning_threshold'],
            }
        
        return result
    
    def _validate_numeric_values(self, data: Any, path: str = '') -> Dict:
        """递归校验数值"""
        rule = self._rules['numeric_values']
        result = {'errors': [], 'warnings': []}
        
        if isinstance(data, dict):
            for key, value in data.items():
                current_path = f"{path}.{key}" if path else key
                sub_result = self._validate_numeric_values(value, current_path)
                result['errors'].extend(sub_result['errors'])
                result['warnings'].extend(sub_result['warnings'])
        
        elif isinstance(data, list):
            for i, item in enumerate(data):
                current_path = f"{path}[{i}]"
                sub_result = self._validate_numeric_values(item, current_path)
                result['errors'].extend(sub_result['errors'])
                result['warnings'].extend(sub_result['warnings'])
        
        elif isinstance(data, float):
            if rule['check_nan'] and math.isnan(data):
                result['errors'].append({
                    'code': 'nan_value',
                    'message': f'发现 NaN 值: {path}',
                    'field': path,
                })
            
            if rule['check_infinity'] and math.isinf(data):
                result['errors'].append({
                    'code': 'infinite_value',
                    'message': f'发现 Infinity 值: {path}',
                    'field': path,
                })
            
            if abs(data) > rule['max_abs_value']:
                result['errors'].append({
                    'code': 'value_out_of_range',
                    'message': f'数值超出范围: {path} = {data}',
                    'field': path,
                    'value': data,
                    'max_abs_value': rule['max_abs_value'],
                })
            elif abs(data) > rule['warning_threshold']:
                result['warnings'].append({
                    'code': 'value_warning',
                    'message': f'数值接近上限: {path} = {data}',
                    'field': path,
                    'value': data,
                    'warning_threshold': rule['warning_threshold'],
                })
        
        return result
    
    def _validate_structure(self, parameters: Dict) -> Dict:
        """校验结构"""
        rule = self._rules['structure']
        result = {'error': None, 'warning': None}
        
        if not isinstance(parameters, dict):
            result['error'] = {
                'code': 'invalid_structure',
                'message': f'参数必须是字典类型，当前: {type(parameters)}',
            }
            return result
        
        if rule['at_least_one_required']:
            has_any = any(key in parameters for key in rule['required_keys'])
            if not has_any and not rule['allow_custom_structure']:
                result['error'] = {
                    'code': 'missing_required_keys',
                    'message': f'缺少必要的键，至少需要一个: {rule["required_keys"]}',
                    'required_keys': rule['required_keys'],
                }
        
        return result
    
    def get_validation_stats(self) -> Dict:
        """获取校验统计"""
        if not self._validation_history:
            return {'total': 0}
        
        total = len(self._validation_history)
        valid = sum(1 for h in self._validation_history if h['is_valid'])
        invalid = total - valid
        
        return {
            'total_validations': total,
            'valid_count': valid,
            'invalid_count': invalid,
            'valid_rate': round(valid / total * 100, 2) if total > 0 else 0,
        }


class AdvancedDegradationStrategy:
    """
    高级降级策略
    
    功能：
    1. 优先聚合快速响应客户端
    2. 动态调整聚合策略
    3. 极端网络状况下的主动应对
    4. 多阶段聚合策略
    """
    
    class AggregationPhase(Enum):
        """聚合阶段"""
        INITIAL = 'initial'
        FAST_CLIENTS = 'fast_clients'
        WAITING = 'waiting'
        DEGRADATION = 'degradation'
        FINAL = 'final'
    
    def __init__(
        self,
        performance_tracker: ClientPerformanceTracker = None,
        min_clients: int = 2,
        ideal_clients: int = 5,
        max_clients: int = 10,
    ):
        self.performance_tracker = performance_tracker or ClientPerformanceTracker()
        self.min_clients = min_clients
        self.ideal_clients = ideal_clients
        self.max_clients = max_clients
        
        self._current_phase = self.AggregationPhase.INITIAL
        self._phase_start_time = datetime.now()
        self._phase_durations = {
            'INITIAL': 60,
            'FAST_CLIENTS': 120,
            'WAITING': 180,
            'DEGRADATION': 120,
        }
    
    def start_aggregation_round(self):
        """开始聚合轮次"""
        self._current_phase = self.AggregationPhase.INITIAL
        self._phase_start_time = datetime.now()
        logger.info("开始新的聚合轮次，阶段: INITIAL")
    
    def check_phase_transition(
        self,
        current_clients_count: int,
        pending_updates: List[Dict],
    ) -> Dict[str, Any]:
        """
        检查阶段转换
        
        Args:
            current_clients_count: 当前已提交客户端数
            pending_updates: 待处理的更新列表
            
        Returns:
            阶段信息和推荐操作
        """
        now = datetime.now()
        elapsed_seconds = (now - self._phase_start_time).total_seconds()
        
        phase_duration = self._phase_durations.get(
            self._current_phase.name, 60
        )
        
        should_transition = elapsed_seconds >= phase_duration
        
        result = {
            'current_phase': self._current_phase.value,
            'elapsed_seconds': round(elapsed_seconds, 1),
            'phase_duration_seconds': phase_duration,
            'should_transition': should_transition,
            'recommended_action': 'wait',
            'clients_status': {
                'current_count': current_clients_count,
                'min_required': self.min_clients,
                'ideal': self.ideal_clients,
                'max': self.max_clients,
            },
        }
        
        if self._current_phase == self.AggregationPhase.INITIAL:
            if current_clients_count >= self.ideal_clients:
                result['recommended_action'] = 'start_aggregation'
                result['reason'] = '已达到理想客户端数'
            elif should_transition:
                self._current_phase = self.AggregationPhase.FAST_CLIENTS
                self._phase_start_time = now
                result['next_phase'] = self._current_phase.value
                result['recommended_action'] = 'prioritize_fast_clients'
        
        elif self._current_phase == self.AggregationPhase.FAST_CLIENTS:
            fast_clients = self._identify_fast_clients(pending_updates)
            
            if len(fast_clients) >= self.min_clients:
                result['recommended_action'] = 'aggregate_fast_clients'
                result['fast_clients_count'] = len(fast_clients)
                result['fast_clients'] = fast_clients
            elif should_transition:
                self._current_phase = self.AggregationPhase.WAITING
                self._phase_start_time = now
                result['next_phase'] = self._current_phase.value
        
        elif self._current_phase == self.AggregationPhase.WAITING:
            if current_clients_count >= self.min_clients:
                result['recommended_action'] = 'aggregate_available'
            elif should_transition:
                self._current_phase = self.AggregationPhase.DEGRADATION
                self._phase_start_time = now
                result['next_phase'] = self._current_phase.value
                result['warning'] = '进入降级阶段，可能无法满足最小客户端要求'
        
        elif self._current_phase == self.AggregationPhase.DEGRADATION:
            if current_clients_count >= self.min_clients:
                result['recommended_action'] = 'aggregate_with_degradation'
            elif should_transition:
                self._current_phase = self.AggregationPhase.FINAL
                self._phase_start_time = now
                result['next_phase'] = self._current_phase.value
                result['error'] = '超时，无法满足最小客户端要求'
        
        elif self._current_phase == self.AggregationPhase.FINAL:
            if current_clients_count >= self.min_clients:
                result['recommended_action'] = 'final_aggregate'
            else:
                result['recommended_action'] = 'abort'
                result['error'] = '无法完成聚合，客户端数量不足'
        
        return result
    
    def _identify_fast_clients(self, pending_updates: List[Dict]) -> List[Dict]:
        """识别快速客户端"""
        ranked_clients = []
        
        for update in pending_updates:
            client_id = update.get('client_id', 'unknown')
            
            stats = self.performance_tracker.get_client_stats(client_id)
            
            if stats:
                score = stats.get('success_rate', 50) / (stats.get('avg_response_time_ms', 1000) + 1)
                ranked_clients.append({
                    'update': update,
                    'client_id': client_id,
                    'score': score,
                    'avg_response_time_ms': stats.get('avg_response_time_ms'),
                    'success_rate': stats.get('success_rate'),
                })
            else:
                ranked_clients.append({
                    'update': update,
                    'client_id': client_id,
                    'score': 0.5,
                    'avg_response_time_ms': None,
                    'success_rate': None,
                })
        
        ranked_clients.sort(key=lambda x: x['score'], reverse=True)
        
        return ranked_clients[:self.max_clients]
    
    def select_optimal_clients(
        self,
        pending_updates: List[Dict],
        strategy: str = 'balanced',
    ) -> List[Dict]:
        """
        选择最优客户端进行聚合
        
        策略：
        - 'fast': 优先选择快速客户端
        - 'diverse': 选择多样化的客户端（避免过拟合）
        - 'balanced': 平衡速度和多样性
        - 'all_valid': 所有有效客户端
        """
        if not pending_updates:
            return []
        
        if strategy == 'fast':
            ranked = self._identify_fast_clients(pending_updates)
            return [c['update'] for c in ranked[:self.max_clients]]
        
        elif strategy == 'diverse':
            selected = []
            seen_gyms = set()
            
            for update in pending_updates:
                gym_id = update.get('gym_id', update.get('client_id', ''))
                
                if gym_id not in seen_gyms and len(selected) < self.max_clients:
                    selected.append(update)
                    seen_gyms.add(gym_id)
            
            if len(selected) < self.min_clients:
                for update in pending_updates:
                    if update not in selected and len(selected) < self.max_clients:
                        selected.append(update)
            
            return selected
        
        elif strategy == 'balanced':
            ranked = self._identify_fast_clients(pending_updates)
            
            selected = []
            seen_gyms = set()
            fast_threshold = int(len(ranked) * 0.6)
            
            for c in ranked[:fast_threshold]:
                gym_id = c['update'].get('gym_id', c['client_id'])
                if gym_id not in seen_gyms:
                    selected.append(c['update'])
                    seen_gyms.add(gym_id)
            
            remaining = [c['update'] for c in ranked[fast_threshold:]]
            for update in remaining:
                if len(selected) < self.max_clients:
                    selected.append(update)
            
            return selected[:self.max_clients]
        
        else:
            return pending_updates[:self.max_clients]
    
    def get_aggregation_readiness(
        self,
        pending_updates: List[Dict],
    ) -> Dict[str, Any]:
        """
        获取聚合就绪状态
        
        返回详细的就绪评估
        """
        total_count = len(pending_updates)
        
        fast_clients = self._identify_fast_clients(pending_updates)
        fast_count = len(fast_clients)
        
        can_aggregate = total_count >= self.min_clients
        can_aggregate_fast = fast_count >= self.min_clients
        
        if can_aggregate and total_count >= self.ideal_clients:
            readiness = 'ready_ideal'
        elif can_aggregate:
            readiness = 'ready_minimum'
        elif can_aggregate_fast:
            readiness = 'ready_fast_only'
        else:
            readiness = 'not_ready'
        
        return {
            'readiness': readiness,
            'current_phase': self._current_phase.value,
            'can_aggregate': can_aggregate,
            'can_aggregate_fast_only': can_aggregate_fast,
            'counts': {
                'total_pending': total_count,
                'fast_clients': fast_count,
                'min_required': self.min_clients,
                'ideal': self.ideal_clients,
                'max': self.max_clients,
            },
            'recommended_strategy': (
                'balanced' if can_aggregate and total_count >= self.ideal_clients 
                else 'fast' if can_aggregate_fast
                else 'all_valid'
            ),
        }


_network_assessor = NetworkQualityAssessor()
_performance_tracker = ClientPerformanceTracker()
_timeout_calculator = AdaptiveTimeoutCalculator()


def get_network_assessor() -> NetworkQualityAssessor:
    """获取网络质量评估器单例"""
    return _network_assessor


def get_performance_tracker() -> ClientPerformanceTracker:
    """获取性能追踪器单例"""
    return _performance_tracker


def get_timeout_calculator() -> AdaptiveTimeoutCalculator:
    """获取超时计算器单例"""
    return _timeout_calculator


_configurable_validator = ConfigurableValidator()
_degradation_strategy = AdvancedDegradationStrategy()


def get_configurable_validator() -> ConfigurableValidator:
    """获取可配置校验器单例"""
    return _configurable_validator


def get_degradation_strategy() -> AdvancedDegradationStrategy:
    """获取高级降级策略单例"""
    return _degradation_strategy
