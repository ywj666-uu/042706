"""
联邦学习路由配置
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter

from federated_learning.views import (
    GymClientViewSet, GlobalModelViewSet, ClientUpdateViewSet,
    TrainingRoundViewSet, FederatedLearningStatsViewSet,
    FederatedLearningAdminViewSet
)

router = DefaultRouter()
router.register(r'clients', GymClientViewSet, basename='fl-client')
router.register(r'models', GlobalModelViewSet, basename='fl-model')
router.register(r'updates', ClientUpdateViewSet, basename='fl-update')
router.register(r'training-rounds', TrainingRoundViewSet, basename='fl-training-round')
router.register(r'stats', FederatedLearningStatsViewSet, basename='fl-stats')
router.register(r'admin', FederatedLearningAdminViewSet, basename='fl-admin')

urlpatterns = [
    path('', include(router.urls)),
]
