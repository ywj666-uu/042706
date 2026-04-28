from django.urls import path, include
from rest_framework.routers import DefaultRouter
from ai_training.views import (
    ExerciseViewSet, KeypointStandardViewSet, FeedbackMessageViewSet,
    TrainingSessionViewSet, PoseAnalysisViewSet, FeedbackLogViewSet,
    RealtimeSessionViewSet, UserConsentViewSet, ArchivedBiometricDataViewSet,
    DataPurgeLogViewSet
)

router = DefaultRouter()
router.register(r'exercises', ExerciseViewSet, basename='exercise')
router.register(r'keypoint-standards', KeypointStandardViewSet, basename='keypoint-standard')
router.register(r'feedback-messages', FeedbackMessageViewSet, basename='feedback-message')
router.register(r'training-sessions', TrainingSessionViewSet, basename='training-session')
router.register(r'pose-analyses', PoseAnalysisViewSet, basename='pose-analysis')
router.register(r'feedback-logs', FeedbackLogViewSet, basename='feedback-log')
router.register(r'realtime-sessions', RealtimeSessionViewSet, basename='realtime-session')
router.register(r'user-consents', UserConsentViewSet, basename='user-consent')
router.register(r'archived-biometric-data', ArchivedBiometricDataViewSet, basename='archived-biometric-data')
router.register(r'data-purge-logs', DataPurgeLogViewSet, basename='data-purge-log')

urlpatterns = [
    path('', include(router.urls)),
]
