"""
帧级数据流处理引擎 - 即时流处理 vs 定时批处理

核心设计理念：
1. 原始生物特征数据（帧图像、关键点坐标）**绝不写入数据库**
2. 数据仅在内存中存在，处理完成后**立即安全销毁**
3. 只有**脱敏的结构化数据**（角度、评分）才被持久化
4. 会话断开时**强制清理**所有临时缓存

实现架构：
┌─────────────────────────────────────────────────────────────┐
│                      数据流动方向                              │
├─────────────────────────────────────────────────────────────┤
│  摄像头 → 内存缓冲区 → 姿态分析引擎 → 脱敏数据提取            │
│                      ↓                                       │
│              原始数据立即销毁                                  │
│                      ↓                                       │
│              脱敏数据 → PoseAnalysis（仅角度/评分）            │
└─────────────────────────────────────────────────────────────┘

隐私保障层级：
Level 1: 原始帧图像 - 处理后立即安全覆盖并删除
Level 2: 关键点坐标 - 计算角度后立即销毁
Level 3: 脱敏结构化数据 - 可持久化（角度、评分）
Level 4: 用户授权记录 - 必须签署才能归档
"""

import gc
import hashlib
import secrets
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple
from weakref import WeakKeyDictionary

import logging

logger = logging.getLogger(__name__)


class DataRetentionLevel(Enum):
    """数据保留等级 - 严格遵循隐私保护分级"""
    SENSITIVE_RAW = 'sensitive_raw'
    SENSITIVE_DERIVED = 'sensitive_derived'
    DESENSITIZED_STRUCTURED = 'desensitized_structured'
    METADATA_ONLY = 'metadata_only'


class FrameStatus(Enum):
    """帧处理状态"""
    RECEIVED = 'received'
    PROCESSING = 'processing'
    EXTRACTED = 'extracted'
    DESTROYED = 'destroyed'
    FAILED = 'failed'


@dataclass
class SecureMemoryBuffer:
    """
    安全内存缓冲区 - 用于存储敏感生物特征数据
    
    特性：
    1. 自动过期机制
    2. 安全销毁（覆盖内存）
    3. 访问审计
    """
    
    data: Any
    data_type: str
    retention_level: DataRetentionLevel
    created_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    frame_number: Optional[int] = None
    session_id: Optional[str] = None
    
    _is_destroyed: bool = field(default=False, repr=False)
    _access_count: int = field(default=0, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    
    def __post_init__(self):
        if self.expires_at is None:
            if self.retention_level == DataRetentionLevel.SENSITIVE_RAW:
                self.expires_at = self.created_at + timedelta(seconds=5)
            elif self.retention_level == DataRetentionLevel.SENSITIVE_DERIVED:
                self.expires_at = self.created_at + timedelta(seconds=10)
    
    def is_expired(self) -> bool:
        if self._is_destroyed:
            return True
        if self.expires_at is None:
            return False
        return datetime.now() > self.expires_at
    
    def mark_accessed(self):
        with self._lock:
            self._access_count += 1
    
    def destroy(self, secure_override: bool = True) -> Tuple[bool, str]:
        """
        安全销毁敏感数据
        
        Args:
            secure_override: 是否执行安全覆盖（对于敏感数据应该总是 True）
        
        Returns:
            (是否成功, 销毁消息)
        """
        with self._lock:
            if self._is_destroyed:
                return True, "数据已被销毁"
            
            try:
                if secure_override and hasattr(self.data, '__len__'):
                    if isinstance(self.data, (bytes, bytearray)):
                        for i in range(len(self.data)):
                            self.data[i:i+1] = secrets.token_bytes(1)
                    elif isinstance(self.data, list):
                        for i in range(len(self.data)):
                            self.data[i] = None
                        self.data.clear()
                    elif isinstance(self.data, dict):
                        for key in list(self.data.keys()):
                            self.data[key] = None
                        self.data.clear()
                
                del self.data
                self.data = None
                self._is_destroyed = True
                
                gc.collect()
                
                return True, f"数据已安全销毁 (访问次数: {self._access_count})"
                
            except Exception as e:
                logger.error(f"安全销毁数据失败: {e}")
                return False, f"销毁失败: {str(e)}"
    
    def __del__(self):
        if not self._is_destroyed:
            try:
                self.destroy(secure_override=True)
            except:
                pass


class FrameDataProcessor:
    """
    帧数据处理器 - 实现即时流处理
    
    核心职责：
    1. 接收原始帧数据（仅内存）
    2. 提取脱敏结构化数据（角度、评分）
    3. 处理完成后立即销毁原始数据
    4. 仅返回可持久化的脱敏数据
    """
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self._lock = threading.Lock()
        self._active_buffers: WeakKeyDictionary = WeakKeyDictionary()
        self._processing_stats = {
            'frames_received': 0,
            'frames_processed': 0,
            'frames_destroyed': 0,
            'failed_frames': 0,
            'total_processing_time_ms': 0
        }
    
    def process_frame(
        self,
        frame_data: Any,
        keypoints_data: Optional[Dict] = None,
        frame_number: int = 0,
        analysis_callback: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """
        处理单帧数据 - 阅后即焚
        
        处理流程：
        1. 创建安全内存缓冲区
        2. 执行分析回调（提取脱敏数据）
        3. 立即销毁原始数据
        4. 返回仅包含脱敏数据的结果
        
        Args:
            frame_data: 原始帧图像数据（bytes/numpy array 等）
            keypoints_data: 原始关键点坐标数据（可选）
            frame_number: 帧序号
            analysis_callback: 姿态分析回调函数
        
        Returns:
            仅包含脱敏结构化数据的字典
        """
        start_time = datetime.now()
        
        frame_buffer = None
        keypoints_buffer = None
        
        try:
            with self._lock:
                self._processing_stats['frames_received'] += 1
            
            frame_buffer = SecureMemoryBuffer(
                data=frame_data,
                data_type='frame_image',
                retention_level=DataRetentionLevel.SENSITIVE_RAW,
                frame_number=frame_number,
                session_id=self.session_id
            )
            self._active_buffers[frame_buffer] = True
            
            if keypoints_data:
                keypoints_buffer = SecureMemoryBuffer(
                    data=keypoints_data,
                    data_type='keypoints_coordinates',
                    retention_level=DataRetentionLevel.SENSITIVE_DERIVED,
                    frame_number=frame_number,
                    session_id=self.session_id
                )
                self._active_buffers[keypoints_buffer] = True
            
            frame_buffer.mark_accessed()
            if keypoints_buffer:
                keypoints_buffer.mark_accessed()
            
            desensitized_result = {
                'frame_number': frame_number,
                'relative_time_seconds': 0.0,
                'pose_score': None,
                'confidence_score': None,
                'has_issues': False,
                'angle_data': {},
                'symmetry_data': {}
            }
            
            if analysis_callback:
                try:
                    extracted_data = analysis_callback(
                        frame_buffer.data,
                        keypoints_buffer.data if keypoints_buffer else None
                    )
                    
                    if extracted_data:
                        desensitized_result.update({
                            'pose_score': extracted_data.get('pose_score'),
                            'confidence_score': extracted_data.get('confidence_score'),
                            'has_issues': extracted_data.get('has_issues', False),
                            'angle_data': self._extract_angles(extracted_data),
                            'symmetry_data': self._extract_symmetry(extracted_data),
                            'relative_time_seconds': extracted_data.get('relative_time_seconds', 0.0)
                        })
                except Exception as e:
                    logger.error(f"帧分析回调执行失败: {e}")
                    with self._lock:
                        self._processing_stats['failed_frames'] += 1
                    desensitized_result['processing_error'] = str(e)
            
            with self._lock:
                self._processing_stats['frames_processed'] += 1
                processing_time = (datetime.now() - start_time).total_seconds() * 1000
                self._processing_stats['total_processing_time_ms'] += processing_time
            
            return desensitized_result
            
        finally:
            destruction_messages = []
            
            if frame_buffer:
                success, msg = frame_buffer.destroy(secure_override=True)
                destruction_messages.append(f"帧图像: {msg}")
                with self._lock:
                    self._processing_stats['frames_destroyed'] += 1
            
            if keypoints_buffer:
                success, msg = keypoints_buffer.destroy(secure_override=True)
                destruction_messages.append(f"关键点坐标: {msg}")
            
            logger.debug(
                f"帧 {frame_number} 处理完成 - "
                f"原始数据已销毁: {'; '.join(destruction_messages)}"
            )
    
    def _extract_angles(self, extracted_data: Dict) -> Dict[str, float]:
        """
        从分析结果中提取关节角度（脱敏数据）
        
        注意：只提取角度数值，不保留任何坐标信息
        """
        angle_keys = [
            'left_shoulder', 'right_shoulder',
            'left_elbow', 'right_elbow',
            'left_hip', 'right_hip',
            'left_knee', 'right_knee',
            'left_ankle', 'right_ankle',
            'torso_bend', 'head_tilt'
        ]
        
        angles = {}
        for key in angle_keys:
            if key in extracted_data:
                val = extracted_data[key]
                if isinstance(val, (int, float)):
                    angles[key] = round(val, 1) if isinstance(val, float) else val
        
        return angles
    
    def _extract_symmetry(self, extracted_data: Dict) -> Dict[str, float]:
        """
        从分析结果中提取对称性评分（脱敏数据）
        """
        symmetry_keys = ['shoulder_symmetry', 'hip_symmetry', 'knee_symmetry']
        
        symmetry = {}
        for key in symmetry_keys:
            if key in extracted_data:
                val = extracted_data[key]
                if isinstance(val, (int, float)):
                    symmetry[key] = round(val, 2)
        
        return symmetry
    
    def force_cleanup(self) -> Dict:
        """
        强制清理所有活跃缓冲区 - 用于会话断开时
        
        返回清理统计
        """
        cleanup_stats = {
            'buffers_found': 0,
            'buffers_destroyed': 0,
            'failed_cleanups': 0
        }
        
        buffers_to_clean = list(self._active_buffers.keys())
        cleanup_stats['buffers_found'] = len(buffers_to_clean)
        
        for buffer in buffers_to_clean:
            try:
                success, _ = buffer.destroy(secure_override=True)
                if success:
                    cleanup_stats['buffers_destroyed'] += 1
                else:
                    cleanup_stats['failed_cleanups'] += 1
            except Exception as e:
                logger.error(f"强制清理缓冲区失败: {e}")
                cleanup_stats['failed_cleanups'] += 1
        
        self._active_buffers.clear()
        gc.collect()
        
        return cleanup_stats
    
    def get_stats(self) -> Dict:
        """获取处理统计"""
        with self._lock:
            return self._processing_stats.copy()


class SessionDataManager:
    """
    会话数据管理器 - 管理实时会话的数据流
    
    核心功能：
    1. 为每个会话创建独立的处理器
    2. 追踪所有活跃会话
    3. 会话断开时强制清理所有数据
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._processors: Dict[str, FrameDataProcessor] = {}
                    cls._instance._global_lock = threading.Lock()
        return cls._instance
    
    def get_or_create_processor(self, session_id: str) -> FrameDataProcessor:
        """获取或创建会话处理器"""
        with self._global_lock:
            if session_id not in self._processors:
                self._processors[session_id] = FrameDataProcessor(session_id)
                logger.info(f"为会话 {session_id} 创建新的帧处理器")
            return self._processors[session_id]
    
    def get_processor(self, session_id: str) -> Optional[FrameDataProcessor]:
        """获取现有处理器"""
        with self._global_lock:
            return self._processors.get(session_id)
    
    def terminate_session(self, session_id: str, reason: str = "会话断开") -> Dict:
        """
        终止会话并强制清理所有数据
        
        Args:
            session_id: 会话ID
            reason: 终止原因
        
        Returns:
            清理结果统计
        """
        with self._global_lock:
            processor = self._processors.pop(session_id, None)
        
        if processor:
            logger.warning(
                f"强制终止会话 {session_id} - 原因: {reason}. "
                f"正在清理所有临时数据..."
            )
            
            cleanup_stats = processor.force_cleanup()
            processor_stats = processor.get_stats()
            
            result = {
                'session_id': session_id,
                'reason': reason,
                'cleanup_stats': cleanup_stats,
                'processor_stats': processor_stats,
                'timestamp': datetime.now().isoformat()
            }
            
            logger.info(
                f"会话 {session_id} 数据清理完成: "
                f"销毁 {cleanup_stats['buffers_destroyed']} 个缓冲区, "
                f"处理了 {processor_stats['frames_processed']} 帧"
            )
            
            return result
        
        return {
            'session_id': session_id,
            'reason': reason,
            'cleanup_stats': {'buffers_found': 0, 'buffers_destroyed': 0, 'failed_cleanups': 0},
            'note': '会话处理器不存在，可能已被清理',
            'timestamp': datetime.now().isoformat()
        }
    
    def get_all_sessions_stats(self) -> Dict:
        """获取所有会话统计"""
        with self._global_lock:
            return {
                session_id: proc.get_stats()
                for session_id, proc in self._processors.items()
            }


def create_desensitized_pose_analysis_record(
    training_session_id: int,
    desensitized_data: Dict,
) -> Dict:
    """
    创建脱敏的姿态分析记录（仅包含可持久化数据）
    
    此函数确保：
    1. 只提取角度数值和评分
    2. 不包含任何原始坐标或图像数据
    3. 返回的字典可以直接用于创建 PoseAnalysis 记录
    """
    angle_data = desensitized_data.get('angle_data', {})
    symmetry_data = desensitized_data.get('symmetry_data', {})
    
    return {
        'training_session_id': training_session_id,
        'frame_number': desensitized_data.get('frame_number', 0),
        'relative_time_seconds': desensitized_data.get('relative_time_seconds', 0.0),
        'status': 'completed',
        'pose_score': desensitized_data.get('pose_score'),
        'confidence_score': desensitized_data.get('confidence_score'),
        'has_issues': desensitized_data.get('has_issues', False),
        'left_shoulder_angle': angle_data.get('left_shoulder'),
        'right_shoulder_angle': angle_data.get('right_shoulder'),
        'left_elbow_angle': angle_data.get('left_elbow'),
        'right_elbow_angle': angle_data.get('right_elbow'),
        'left_hip_angle': angle_data.get('left_hip'),
        'right_hip_angle': angle_data.get('right_hip'),
        'left_knee_angle': angle_data.get('left_knee'),
        'right_knee_angle': angle_data.get('right_knee'),
        'left_ankle_angle': angle_data.get('left_ankle'),
        'right_ankle_angle': angle_data.get('right_ankle'),
        'torso_bend_angle': angle_data.get('torso_bend'),
        'head_tilt_angle': angle_data.get('head_tilt'),
        'shoulder_symmetry': symmetry_data.get('shoulder_symmetry'),
        'hip_symmetry': symmetry_data.get('hip_symmetry'),
        'knee_symmetry': symmetry_data.get('knee_symmetry'),
    }


def securely_destroy_sensitive_data(data: Any, data_type: str = "unknown") -> Tuple[bool, str]:
    """
    安全销毁敏感数据的便捷函数
    
    Args:
        data: 要销毁的数据
        data_type: 数据类型描述
    
    Returns:
        (是否成功, 消息)
    """
    buffer = SecureMemoryBuffer(
        data=data,
        data_type=data_type,
        retention_level=DataRetentionLevel.SENSITIVE_RAW
    )
    return buffer.destroy(secure_override=True)


session_manager = SessionDataManager()
