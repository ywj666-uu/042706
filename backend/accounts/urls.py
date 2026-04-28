from django.urls import path, include
from rest_framework.routers import DefaultRouter
from accounts.views import (
    UserViewSet,
    RoleViewSet,
    PermissionViewSet,
    UserRoleViewSet,
    RolePermissionViewSet
)

router = DefaultRouter()
router.register(r'users', UserViewSet, basename='user')
router.register(r'roles', RoleViewSet, basename='role')
router.register(r'permissions', PermissionViewSet, basename='permission')
router.register(r'user-roles', UserRoleViewSet, basename='user-role')
router.register(r'role-permissions', RolePermissionViewSet, basename='role-permission')

urlpatterns = [
    path('', include(router.urls)),
]
