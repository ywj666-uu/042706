"""
WebXR 健身路由配置
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter

from webxr_fitness.views import (
    AvatarProfileViewSet, VirtualSceneViewSet, ImmersiveTrainingSessionViewSet,
    AvatarAchievementViewSet, MemberAchievementViewSet, XRDeviceViewSet,
    MotionDataViewSet
)

router = DefaultRouter()
router.register(r'avatars', AvatarProfileViewSet, basename='webxr-avatar')
router.register(r'scenes', VirtualSceneViewSet, basename='webxr-scene')
router.register(r'sessions', ImmersiveTrainingSessionViewSet, basename='webxr-session')
router.register(r'achievements', AvatarAchievementViewSet, basename='webxr-achievement')
router.register(r'member-achievements', MemberAchievementViewSet, basename='webxr-member-achievement')
router.register(r'devices', XRDeviceViewSet, basename='webxr-device')
router.register(r'motion', MotionDataViewSet, basename='webxr-motion')

urlpatterns = [
    path('', include(router.urls)),
]
