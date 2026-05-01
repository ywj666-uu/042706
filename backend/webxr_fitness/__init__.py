"""
WebXR 元宇宙健身模块

核心功能：
1. 数字分身动力源：将脱敏运动数据转化为虚拟角色动作
2. 虚拟场景管理：长春净月潭等沉浸式训练场景
3. WebXR 接口：支持 VR/AR 设备

数据流向：
脱敏运动数据（角度、评分）→ 动力源引擎 → 数字分身动作 → 虚拟场景
"""

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Callable
import uuid


class AvatarState(Enum):
    """数字分身状态"""
    IDLE = 'idle'
    WALKING = 'walking'
    RUNNING = 'running'
    JUMPING = 'jumping'
    SQUATTING = 'squatting'
    PUNCHING = 'punching'
    KICKING = 'kicking'
    SWIMMING = 'swimming'
    CYCLING = 'cycling'
    YOGA_POSE = 'yoga_pose'


class SceneType(Enum):
    """虚拟场景类型"""
    NATURE_TRAIL = 'nature_trail'
    CITY_RUN = 'city_run'
    MOUNTAIN_CLIMB = 'mountain_climb'
    BEACH_WALK = 'beach_walk'
    FOREST_TRAIL = 'forest_trail'
    DESERT_CROSSING = 'desert_crossing'
    SPACE_STATION = 'space_station'
    UNDERWATER = 'underwater'
    CUSTOM = 'custom'


@dataclass
class AvatarJointAngles:
    """
    数字分身关节角度
    
    用于驱动虚拟角色的姿态
    数据来源：脱敏后的 PoseAnalysis 角度数据
    """
    left_shoulder: float = 0.0
    right_shoulder: float = 0.0
    left_elbow: float = 0.0
    right_elbow: float = 0.0
    left_hip: float = 0.0
    right_hip: float = 0.0
    left_knee: float = 0.0
    right_knee: float = 0.0
    left_ankle: float = 0.0
    right_ankle: float = 0.0
    torso_bend: float = 0.0
    head_tilt: float = 0.0
    
    symmetry_score: float = 100.0
    overall_quality: float = 100.0


@dataclass
class AvatarMotionData:
    """
    数字分身运动数据
    
    包含位置、姿态、动画状态
    """
    position: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotation: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 1.0)
    velocity: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    
    joint_angles: AvatarJointAngles = field(default_factory=AvatarJointAngles)
    
    state: AvatarState = AvatarState.IDLE
    animation_blend: float = 0.0
    
    timestamp: float = field(default_factory=lambda: datetime.now().timestamp())
    frame_number: int = 0


@dataclass
class VirtualScenePoint:
    """虚拟场景路径点"""
    position: Tuple[float, float, float]
    landmark_name: Optional[str] = None
    elevation_meters: float = 0.0
    distance_from_start: float = 0.0
    scenic_rating: float = 5.0


class AvatarPowerSourceEngine:
    """
    数字分身动力源引擎
    
    将脱敏的运动数据转化为虚拟角色动作
    
    核心转换逻辑：
    1. 关节角度 → 骨骼姿态
    2. 运动强度 → 移动速度
    3. 动作类型 → 动画状态机
    """
    
    def __init__(self):
        self.current_motion: Optional[AvatarMotionData] = None
        self.history: List[AvatarMotionData] = []
        self.max_history_frames = 60
        
        self.position = [0.0, 0.0, 0.0]
        self.rotation = [0.0, 0.0, 0.0, 1.0]
        self.base_speed = 1.0
        
        self.state_transitions = {
            (AvatarState.IDLE, AvatarState.WALKING): 0.3,
            (AvatarState.WALKING, AvatarState.RUNNING): 0.6,
        }
    
    def process_pose_analysis(
        self, 
        angle_data: Dict[str, float],
        symmetry_data: Dict[str, float],
        pose_score: float,
        exercise_type: str = None,
    ) -> AvatarMotionData:
        """
        处理姿态分析数据，生成运动数据
        
        Args:
            angle_data: 关节角度数据（脱敏）
            symmetry_data: 对称性评分（脱敏）
            pose_score: 姿态评分（0-100）
            exercise_type: 动作类型
        
        Returns:
            AvatarMotionData: 数字分身运动数据
        """
        joint_angles = AvatarJointAngles(
            left_shoulder=angle_data.get('left_shoulder', 90.0),
            right_shoulder=angle_data.get('right_shoulder', 90.0),
            left_elbow=angle_data.get('left_elbow', 160.0),
            right_elbow=angle_data.get('right_elbow', 160.0),
            left_hip=angle_data.get('left_hip', 180.0),
            right_hip=angle_data.get('right_hip', 180.0),
            left_knee=angle_data.get('left_knee', 180.0),
            right_knee=angle_data.get('right_knee', 180.0),
            left_ankle=angle_data.get('left_ankle', 90.0),
            right_ankle=angle_data.get('right_ankle', 90.0),
            torso_bend=angle_data.get('torso_bend', 0.0),
            head_tilt=angle_data.get('head_tilt', 0.0),
            symmetry_score=self._calculate_overall_symmetry(symmetry_data),
            overall_quality=pose_score,
        )
        
        state = self._determine_avatar_state(exercise_type, joint_angles, pose_score)
        velocity = self._calculate_velocity(state, joint_angles, pose_score)
        
        self._update_position(velocity)
        
        motion_data = AvatarMotionData(
            position=tuple(self.position),
            rotation=tuple(self.rotation),
            velocity=velocity,
            joint_angles=joint_angles,
            state=state,
            animation_blend=self._calculate_animation_blend(state, joint_angles),
            frame_number=len(self.history) + 1,
        )
        
        self.current_motion = motion_data
        self.history.append(motion_data)
        
        if len(self.history) > self.max_history_frames:
            self.history = self.history[-self.max_history_frames:]
        
        return motion_data
    
    def _calculate_overall_symmetry(self, symmetry_data: Dict[str, float]) -> float:
        """计算整体对称性评分"""
        if not symmetry_data:
            return 100.0
        
        values = list(symmetry_data.values())
        if not values:
            return 100.0
        
        return sum(values) / len(values)
    
    def _determine_avatar_state(
        self, 
        exercise_type: Optional[str],
        joint_angles: AvatarJointAngles,
        pose_score: float
    ) -> AvatarState:
        """根据运动数据确定数字分身状态"""
        if exercise_type:
            exercise_mapping = {
                'running': AvatarState.RUNNING,
                'jogging': AvatarState.WALKING,
                'walking': AvatarState.WALKING,
                'squat': AvatarState.SQUATTING,
                'squats': AvatarState.SQUATTING,
                'push_up': AvatarState.PUNCHING,
                'pushups': AvatarState.PUNCHING,
                'yoga': AvatarState.YOGA_POSE,
                'cycling': AvatarState.CYCLING,
                'swimming': AvatarState.SWIMMING,
            }
            
            lower_type = exercise_type.lower()
            for key, state in exercise_mapping.items():
                if key in lower_type:
                    return state
        
        left_knee = joint_angles.left_knee or 180.0
        right_knee = joint_angles.right_knee or 180.0
        avg_knee = (left_knee + right_knee) / 2
        
        if avg_knee < 120:
            return AvatarState.SQUATTING
        
        left_hip = joint_angles.left_hip or 180.0
        right_hip = joint_angles.right_hip or 180.0
        hip_movement = abs(180.0 - left_hip) + abs(180.0 - right_hip)
        
        if hip_movement > 30:
            if pose_score > 80:
                return AvatarState.RUNNING
            return AvatarState.WALKING
        
        return AvatarState.IDLE
    
    def _calculate_velocity(
        self,
        state: AvatarState,
        joint_angles: AvatarJointAngles,
        pose_score: float
    ) -> Tuple[float, float, float]:
        """计算移动速度"""
        speed_factor = pose_score / 100.0
        
        speed_map = {
            AvatarState.IDLE: 0.0,
            AvatarState.WALKING: 1.5 * speed_factor,
            AvatarState.RUNNING: 4.0 * speed_factor,
            AvatarState.JUMPING: 2.0 * speed_factor,
            AvatarState.SQUATTING: 0.0,
            AvatarState.PUNCHING: 0.0,
            AvatarState.KICKING: 0.0,
            AvatarState.SWIMMING: 2.0 * speed_factor,
            AvatarState.CYCLING: 5.0 * speed_factor,
            AvatarState.YOGA_POSE: 0.0,
        }
        
        speed = speed_map.get(state, 0.0)
        
        return (speed, 0.0, 0.0)
    
    def _update_position(self, velocity: Tuple[float, float, float]):
        """更新位置"""
        dt = 1.0 / 30.0
        self.position[0] += velocity[0] * dt
        self.position[1] += velocity[1] * dt
        self.position[2] += velocity[2] * dt
    
    def _calculate_animation_blend(
        self,
        state: AvatarState,
        joint_angles: AvatarJointAngles
    ) -> float:
        """计算动画混合因子（0-1）"""
        if state in [AvatarState.IDLE, AvatarState.SQUATTING, AvatarState.YOGA_POSE]:
            return 0.0
        
        left_knee = joint_angles.left_knee or 180.0
        right_knee = joint_angles.right_knee or 180.0
        
        if state == AvatarState.RUNNING:
            return min(1.0, (180.0 - (left_knee + right_knee) / 2) / 60.0)
        
        return 0.5
    
    def get_current_motion(self) -> Optional[AvatarMotionData]:
        """获取当前运动数据"""
        return self.current_motion
    
    def get_motion_history(self) -> List[AvatarMotionData]:
        """获取运动历史"""
        return self.history.copy()
    
    def reset(self):
        """重置引擎状态"""
        self.position = [0.0, 0.0, 0.0]
        self.rotation = [0.0, 0.0, 0.0, 1.0]
        self.current_motion = None
        self.history.clear()


class VirtualScene:
    """
    虚拟场景
    
    管理沉浸式训练场景，如长春净月潭
    """
    
    def __init__(
        self,
        scene_id: str,
        name: str,
        scene_type: SceneType = SceneType.NATURE_TRAIL,
        description: str = "",
    ):
        self.scene_id = scene_id
        self.name = name
        self.scene_type = scene_type
        self.description = description
        
        self.path_points: List[VirtualScenePoint] = []
        self.total_distance_km = 0.0
        self.elevation_gain_meters = 0.0
        
        self.environment_settings = {
            'time_of_day': 'day',
            'weather': 'clear',
            'ambient_temperature': 20.0,
            'wind_speed': 5.0,
        }
        
        self.landmarks: List[Dict] = []
        self.audio_ambience: List[str] = []
    
    def add_path_point(
        self,
        position: Tuple[float, float, float],
        landmark_name: Optional[str] = None,
        elevation_meters: float = 0.0,
        scenic_rating: float = 5.0,
    ) -> VirtualScenePoint:
        """添加路径点"""
        distance_from_start = 0.0
        if self.path_points:
            last = self.path_points[-1]
            distance_from_start = last.distance_from_start + self._calculate_distance(
                last.position, position
            )
        
        point = VirtualScenePoint(
            position=position,
            landmark_name=landmark_name,
            elevation_meters=elevation_meters,
            distance_from_start=distance_from_start,
            scenic_rating=scenic_rating,
        )
        
        self.path_points.append(point)
        
        if len(self.path_points) >= 2:
            self.elevation_gain_meters += max(0, elevation_meters - self.path_points[-2].elevation_meters)
        
        self.total_distance_km = distance_from_start / 1000.0
        
        return point
    
    def _calculate_distance(
        self,
        pos1: Tuple[float, float, float],
        pos2: Tuple[float, float, float]
    ) -> float:
        """计算两点距离"""
        return math.sqrt(
            (pos2[0] - pos1[0]) ** 2 +
            (pos2[1] - pos1[1]) ** 2 +
            (pos2[2] - pos1[2]) ** 2
        )
    
    def get_progress_info(self, current_position: Tuple[float, float, float]) -> Dict:
        """获取当前位置在场景中的进度信息"""
        if not self.path_points:
            return {
                'progress_percent': 0,
                'current_landmark': None,
                'next_landmark': None,
                'distance_traveled_meters': 0,
                'distance_remaining_meters': self.total_distance_km * 1000,
                'current_elevation_meters': 0,
            }
        
        travel_distance = self._find_nearest_path_distance(current_position)
        progress_percent = min(100, (travel_distance / (self.total_distance_km * 1000)) * 100) if self.total_distance_km > 0 else 0
        
        current_landmark = None
        next_landmark = None
        current_elevation = 0
        
        for i, point in enumerate(self.path_points):
            if point.distance_from_start <= travel_distance:
                if point.landmark_name:
                    current_landmark = point.landmark_name
                current_elevation = point.elevation_meters
            else:
                if point.landmark_name and next_landmark is None:
                    next_landmark = point.landmark_name
                break
        
        return {
            'progress_percent': round(progress_percent, 1),
            'current_landmark': current_landmark,
            'next_landmark': next_landmark,
            'distance_traveled_meters': round(travel_distance, 1),
            'distance_remaining_meters': round(max(0, self.total_distance_km * 1000 - travel_distance), 1),
            'current_elevation_meters': round(current_elevation, 1),
            'total_distance_km': self.total_distance_km,
            'elevation_gain_meters': self.elevation_gain_meters,
        }
    
    def _find_nearest_path_distance(self, position: Tuple[float, float, float]) -> float:
        """查找最近路径点的距离"""
        if not self.path_points:
            return 0.0
        
        min_distance = float('inf')
        nearest_point_distance = 0.0
        
        for point in self.path_points:
            dist = self._calculate_distance(position, point.position)
            if dist < min_distance:
                min_distance = dist
                nearest_point_distance = point.distance_from_start
        
        return nearest_point_distance
    
    def to_dict(self) -> Dict:
        """序列化为字典"""
        return {
            'scene_id': self.scene_id,
            'name': self.name,
            'scene_type': self.scene_type.value,
            'description': self.description,
            'total_distance_km': self.total_distance_km,
            'elevation_gain_meters': self.elevation_gain_meters,
            'environment_settings': self.environment_settings,
            'path_points': [
                {
                    'position': list(p.position),
                    'landmark_name': p.landmark_name,
                    'elevation_meters': p.elevation_meters,
                    'distance_from_start': p.distance_from_start,
                    'scenic_rating': p.scenic_rating,
                }
                for p in self.path_points
            ],
            'landmarks': self.landmarks,
        }


def create_jingyuetan_scene() -> VirtualScene:
    """
    创建长春净月潭虚拟场景
    
    净月潭国家森林公园是长春著名景点，适合作为沉浸式跑步/骑行场景
    """
    scene = VirtualScene(
        scene_id='jingyuetan_changchun',
        name='长春净月潭国家森林公园',
        scene_type=SceneType.FOREST_TRAIL,
        description='净月潭被誉为"台湾日月潭姊妹潭"，是长春最大的森林公园，'
                    '拥有亚洲最大的人工森林。这里湖光山色，空气清新，'
                    '非常适合进行沉浸式户外训练体验。'
    )
    
    scene.environment_settings = {
        'time_of_day': 'day',
        'weather': 'clear',
        'ambient_temperature': 22.0,
        'wind_speed': 3.0,
    }
    
    scene.add_path_point(
        position=(0.0, 0.0, 0.0),
        landmark_name='净月潭正门',
        elevation_meters=220.0,
        scenic_rating=4.5,
    )
    
    scene.add_path_point(
        position=(500.0, 10.0, 0.0),
        landmark_name='森林浴场入口',
        elevation_meters=225.0,
        scenic_rating=5.0,
    )
    
    scene.add_path_point(
        position=(1200.0, 25.0, 0.0),
        landmark_name='净月女神广场',
        elevation_meters=230.0,
        scenic_rating=4.8,
    )
    
    scene.add_path_point(
        position=(2000.0, 40.0, 0.0),
        landmark_name='环湖步道',
        elevation_meters=228.0,
        scenic_rating=5.0,
    )
    
    scene.add_path_point(
        position=(3000.0, 60.0, 0.0),
        landmark_name='森林氧吧',
        elevation_meters=240.0,
        scenic_rating=4.9,
    )
    
    scene.add_path_point(
        position=(4000.0, 30.0, 0.0),
        landmark_name='净月潭水库观景台',
        elevation_meters=225.0,
        scenic_rating=5.0,
    )
    
    scene.add_path_point(
        position=(5000.0, 50.0, 0.0),
        landmark_name='滑雪场（夏季观景）',
        elevation_meters=260.0,
        scenic_rating=4.7,
    )
    
    scene.add_path_point(
        position=(6000.0, 20.0, 0.0),
        landmark_name='北普陀寺',
        elevation_meters=230.0,
        scenic_rating=4.6,
    )
    
    scene.add_path_point(
        position=(7000.0, 0.0, 0.0),
        landmark_name='正门（全程7公里）',
        elevation_meters=220.0,
        scenic_rating=4.5,
    )
    
    scene.landmarks = [
        {'name': '净月女神雕塑', 'distance_meters': 1200, 'type': 'monument'},
        {'name': '森林浴场', 'distance_meters': 500, 'type': 'nature'},
        {'name': '净月潭水库', 'distance_meters': 4000, 'type': 'water'},
        {'name': '北普陀寺', 'distance_meters': 6000, 'type': 'cultural'},
    ]
    
    scene.audio_ambience = [
        'forest_birds',
        'wind_in_trees',
        'distant_water',
    ]
    
    return scene


def create_motion_data_from_pose_analysis(
    angle_data: Dict[str, float],
    symmetry_data: Dict[str, float],
    pose_score: float,
    exercise_type: str = None,
    previous_position: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Dict:
    """
    从姿态分析数据创建运动数据的便捷函数
    
    用于WebXR接口
    """
    engine = AvatarPowerSourceEngine()
    engine.position = list(previous_position)
    
    motion = engine.process_pose_analysis(
        angle_data=angle_data,
        symmetry_data=symmetry_data,
        pose_score=pose_score,
        exercise_type=exercise_type,
    )
    
    return {
        'position': list(motion.position),
        'rotation': list(motion.rotation),
        'velocity': list(motion.velocity),
        'joint_angles': {
            'left_shoulder': motion.joint_angles.left_shoulder,
            'right_shoulder': motion.joint_angles.right_shoulder,
            'left_elbow': motion.joint_angles.left_elbow,
            'right_elbow': motion.joint_angles.right_elbow,
            'left_hip': motion.joint_angles.left_hip,
            'right_hip': motion.joint_angles.right_hip,
            'left_knee': motion.joint_angles.left_knee,
            'right_knee': motion.joint_angles.right_knee,
            'left_ankle': motion.joint_angles.left_ankle,
            'right_ankle': motion.joint_angles.right_ankle,
            'torso_bend': motion.joint_angles.torso_bend,
            'head_tilt': motion.joint_angles.head_tilt,
        },
        'symmetry_score': motion.joint_angles.symmetry_score,
        'overall_quality': motion.joint_angles.overall_quality,
        'state': motion.state.value,
        'animation_blend': motion.animation_blend,
        'timestamp': motion.timestamp,
        'frame_number': motion.frame_number,
    }


PRESET_SCENES = {
    'jingyuetan_changchun': create_jingyuetan_scene,
}


def get_preset_scene(scene_id: str) -> Optional[VirtualScene]:
    """获取预设场景"""
    creator = PRESET_SCENES.get(scene_id)
    if creator:
        return creator()
    return None
