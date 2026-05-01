from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.contrib.auth import get_user_model
from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter

from accounts.models import User, Role, Permission, UserRole, RolePermission
from accounts.serializers import (
    UserSerializer, UserCreateSerializer, UserUpdateSerializer,
    UserPasswordChangeSerializer,
    RoleSerializer, RoleCreateSerializer, RoleUpdateSerializer,
    PermissionSerializer,
    UserRoleSerializer, UserRoleCreateSerializer,
    RolePermissionSerializer
)
from accounts.permissions import HasPermission, HasAnyPermission, get_user_permissions, get_user_roles


User = get_user_model()


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().order_by('-created_at')
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['is_active', 'is_staff', 'is_superuser', 'gender']
    search_fields = ['username', 'email', 'phone', 'first_name', 'last_name']
    ordering_fields = ['created_at', 'updated_at', 'username']

    def get_serializer_class(self):
        if self.action == 'create':
            return UserCreateSerializer
        elif self.action == 'update' or self.action == 'partial_update':
            return UserUpdateSerializer
        return UserSerializer

    def get_permissions(self):
        if self.action == 'create':
            permission_classes = [permissions.AllowAny]
        elif self.action in ['list', 'retrieve']:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['user_view', 'user_manage']
        elif self.action in ['update', 'partial_update', 'destroy']:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['user_manage']
        else:
            permission_classes = [permissions.IsAuthenticated]
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser:
            return User.objects.all().order_by('-created_at')
        return User.objects.filter(is_active=True).order_by('-created_at')

    @action(detail=False, methods=['get'], url_path='current-user')
    def current_user(self, request):
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)

    @action(detail=False, methods=['post'], url_path='change-password')
    def change_password(self, request):
        serializer = UserPasswordChangeSerializer(
            data=request.data,
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)

        user = request.user
        user.set_password(serializer.validated_data['new_password'])
        user.save()

        return Response(
            {'message': '密码修改成功'},
            status=status.HTTP_200_OK
        )

    @action(detail=False, methods=['get'], url_path='permissions')
    def my_permissions(self, request):
        permissions_list = get_user_permissions(request.user)
        roles = get_user_roles(request.user)
        return Response({
            'permissions': permissions_list,
            'roles': roles
        })


class RoleViewSet(viewsets.ModelViewSet):
    queryset = Role.objects.all().order_by('-created_at')
    serializer_class = RoleSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['is_active']
    search_fields = ['name', 'code', 'description']
    ordering_fields = ['created_at', 'updated_at', 'name']

    def get_serializer_class(self):
        if self.action == 'create':
            return RoleCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return RoleUpdateSerializer
        return RoleSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve', 'permission_detail']:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['role_view', 'role_manage']
        else:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['role_manage']
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        return Role.objects.all().order_by('-created_at')

    @action(detail=True, methods=['get'], url_path='permission-detail')
    def permission_detail(self, request, pk=None):
        role = self.get_object()
        role_permissions = RolePermission.objects.filter(role=role).select_related('permission')
        all_permissions = Permission.objects.filter(is_active=True).order_by('resource', 'action')
        
        assigned_permission_ids = set(rp.permission.id for rp in role_permissions)
        
        resource_tree = {}
        for perm in all_permissions:
            if perm.resource not in resource_tree:
                resource_tree[perm.resource] = {
                    'resource': perm.resource,
                    'permissions': []
                }
            resource_tree[perm.resource]['permissions'].append({
                'id': perm.id,
                'name': perm.name,
                'code': perm.code,
                'action': perm.action,
                'description': perm.description,
                'is_assigned': perm.id in assigned_permission_ids
            })

        return Response({
            'role': {
                'id': role.id,
                'name': role.name,
                'code': role.code,
                'description': role.description,
                'is_active': role.is_active
            },
            'assigned_count': len(assigned_permission_ids),
            'total_permissions': all_permissions.count(),
            'resource_tree': list(resource_tree.values())
        })

    @action(detail=True, methods=['post'], url_path='assign-permissions')
    def assign_permissions_to_role(self, request, pk=None):
        role = self.get_object()
        permission_ids = request.data.get('permission_ids', [])

        with transaction.atomic():
            RolePermission.objects.filter(role=role).delete()

            permissions = Permission.objects.filter(id__in=permission_ids, is_active=True)
            RolePermission.objects.bulk_create([
                RolePermission(role=role, permission=permission)
                for permission in permissions
            ])

        return Response(
            {'message': '权限分配成功', 'assigned_count': permissions.count()},
            status=status.HTTP_200_OK
        )


class PermissionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Permission.objects.all().order_by('resource', 'action')
    serializer_class = PermissionSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['is_active', 'resource', 'action']
    search_fields = ['name', 'code', 'resource', 'description']
    ordering_fields = ['resource', 'action', 'created_at']

    def get_permissions(self):
        permission_classes = [permissions.IsAuthenticated]
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        return Permission.objects.filter(is_active=True).order_by('resource', 'action')

    @action(detail=False, methods=['get'], url_path='tree')
    def permission_tree(self, request):
        permissions = Permission.objects.filter(is_active=True).order_by('resource', 'action')
        
        tree = {}
        for perm in permissions:
            if perm.resource not in tree:
                tree[perm.resource] = {
                    'resource': perm.resource,
                    'permissions': []
                }
            tree[perm.resource]['permissions'].append({
                'id': perm.id,
                'name': perm.name,
                'code': perm.code,
                'action': perm.action,
                'description': perm.description
            })

        return Response({
            'total': permissions.count(),
            'resources': list(tree.values())
        })


class UserRoleViewSet(viewsets.ModelViewSet):
    queryset = UserRole.objects.all().order_by('-created_at')
    serializer_class = UserRoleSerializer
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['user', 'role']
    ordering_fields = ['created_at']

    def get_serializer_class(self):
        if self.action == 'create':
            return UserRoleCreateSerializer
        return UserRoleSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['user_role_view', 'user_role_manage']
        else:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['user_role_manage']
        return [permission() for permission in permission_classes]

    @action(detail=False, methods=['post'], url_path='assign-roles')
    def assign_roles(self, request):
        user_id = request.data.get('user_id')
        role_ids = request.data.get('role_ids', [])

        if not user_id:
            return Response(
                {'error': '请提供用户ID'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response(
                {'error': '用户不存在'},
                status=status.HTTP_404_NOT_FOUND
            )

        with transaction.atomic():
            UserRole.objects.filter(user=user).delete()

            roles = Role.objects.filter(id__in=role_ids, is_active=True)
            UserRole.objects.bulk_create([
                UserRole(user=user, role=role)
                for role in roles
            ])

        return Response(
            {'message': '角色分配成功', 'assigned_count': roles.count()},
            status=status.HTTP_200_OK
        )


class RolePermissionViewSet(viewsets.ModelViewSet):
    queryset = RolePermission.objects.all().order_by('-created_at')
    serializer_class = RolePermissionSerializer
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['role', 'permission']
    ordering_fields = ['created_at']

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['role_permission_view', 'role_permission_manage']
        else:
            permission_classes = [permissions.IsAuthenticated, HasAnyPermission]
            self.permission_codes = ['role_permission_manage']
        return [permission() for permission in permission_classes]

    @action(detail=False, methods=['post'], url_path='assign-permissions')
    def assign_permissions(self, request):
        role_id = request.data.get('role_id')
        permission_ids = request.data.get('permission_ids', [])

        if not role_id:
            return Response(
                {'error': '请提供角色ID'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            role = Role.objects.get(id=role_id)
        except Role.DoesNotExist:
            return Response(
                {'error': '角色不存在'},
                status=status.HTTP_404_NOT_FOUND
            )

        with transaction.atomic():
            RolePermission.objects.filter(role=role).delete()

            permissions = Permission.objects.filter(id__in=permission_ids, is_active=True)
            RolePermission.objects.bulk_create([
                RolePermission(role=role, permission=permission)
                for permission in permissions
            ])

        return Response(
            {'message': '权限分配成功', 'assigned_count': permissions.count()},
            status=status.HTTP_200_OK
        )
