from rest_framework.permissions import BasePermission, SAFE_METHODS
from rest_framework.exceptions import PermissionDenied


class IsOwnerOrReadOnly(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj == request.user


class HasPermission(BasePermission):
    def __init__(self, permission_code=None):
        self.permission_code = permission_code

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_superuser:
            return True

        if self.permission_code is None:
            self.permission_code = getattr(view, 'permission_code', None)

        if self.permission_code is None:
            return True

        return self.check_user_permission(request.user, self.permission_code)

    def check_user_permission(self, user, permission_code):
        user_roles = user.user_roles.select_related('role').all()
        for user_role in user_roles:
            role = user_role.role
            if not role.is_active:
                continue

            role_permissions = role.role_permissions.select_related('permission').all()
            for role_permission in role_permissions:
                permission = role_permission.permission
                if permission.is_active and permission.code == permission_code:
                    return True

        return False


class HasAnyPermission(BasePermission):
    def __init__(self, permission_codes=None):
        self.permission_codes = permission_codes or []

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_superuser:
            return True

        if not self.permission_codes:
            self.permission_codes = getattr(view, 'permission_codes', [])

        if not self.permission_codes:
            return True

        for code in self.permission_codes:
            if self.check_user_permission(request.user, code):
                return True

        return False

    def check_user_permission(self, user, permission_code):
        user_roles = user.user_roles.select_related('role').all()
        for user_role in user_roles:
            role = user_role.role
            if not role.is_active:
                continue

            role_permissions = role.role_permissions.select_related('permission').all()
            for role_permission in role_permissions:
                permission = role_permission.permission
                if permission.is_active and permission.code == permission_code:
                    return True

        return False


class HasAllPermissions(BasePermission):
    def __init__(self, permission_codes=None):
        self.permission_codes = permission_codes or []

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_superuser:
            return True

        if not self.permission_codes:
            self.permission_codes = getattr(view, 'permission_codes', [])

        if not self.permission_codes:
            return True

        for code in self.permission_codes:
            if not self.check_user_permission(request.user, code):
                return False

        return True

    def check_user_permission(self, user, permission_code):
        user_roles = user.user_roles.select_related('role').all()
        for user_role in user_roles:
            role = user_role.role
            if not role.is_active:
                continue

            role_permissions = role.role_permissions.select_related('permission').all()
            for role_permission in role_permissions:
                permission = role_permission.permission
                if permission.is_active and permission.code == permission_code:
                    return True

        return False


class IsRole(BasePermission):
    def __init__(self, role_codes=None):
        self.role_codes = role_codes or []

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if request.user.is_superuser:
            return True

        if not self.role_codes:
            self.role_codes = getattr(view, 'role_codes', [])

        if not self.role_codes:
            return True

        user_roles = user.user_roles.select_related('role').all()
        for user_role in user_roles:
            role = user_role.role
            if role.is_active and role.code in self.role_codes:
                return True

        return False


def get_user_permissions(user):
    if not user or not user.is_authenticated:
        return []

    if user.is_superuser:
        from accounts.models import Permission
        return list(Permission.objects.filter(is_active=True).values_list('code', flat=True))

    permissions = set()
    user_roles = user.user_roles.select_related('role').all()
    for user_role in user_roles:
        role = user_role.role
        if not role.is_active:
            continue

        role_permissions = role.role_permissions.select_related('permission').all()
        for role_permission in role_permissions:
            permission = role_permission.permission
            if permission.is_active:
                permissions.add(permission.code)

    return list(permissions)


def get_user_roles(user):
    if not user or not user.is_authenticated:
        return []

    roles = []
    user_roles = user.user_roles.select_related('role').all()
    for user_role in user_roles:
        role = user_role.role
        if role.is_active:
            roles.append({
                'id': role.id,
                'name': role.name,
                'code': role.code,
                'description': role.description,
            })

    return roles


def has_permission(user, permission_code):
    if not user or not user.is_authenticated:
        return False

    if user.is_superuser:
        return True

    user_roles = user.user_roles.select_related('role').all()
    for user_role in user_roles:
        role = user_role.role
        if not role.is_active:
            continue

        role_permissions = role.role_permissions.select_related('permission').all()
        for role_permission in role_permissions:
            permission = role_permission.permission
            if permission.is_active and permission.code == permission_code:
                return True

    return False
