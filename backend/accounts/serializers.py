from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from accounts.models import User, Role, Permission, UserRole, RolePermission


class UserSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'phone', 'first_name', 'last_name', 'full_name',
            'avatar', 'gender', 'birth_date', 'address', 'id_card',
            'emergency_contact', 'emergency_phone', 'is_active', 'is_staff', 'is_superuser',
            'roles', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'is_staff', 'is_superuser', 'created_at', 'updated_at']

    def get_roles(self, obj):
        from accounts.permissions import get_user_roles
        return get_user_roles(obj)

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username


class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True, required=True)

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'phone', 'password', 'password_confirm',
            'first_name', 'last_name', 'avatar', 'gender', 'birth_date',
            'address', 'id_card', 'emergency_contact', 'emergency_phone'
        ]

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({'password_confirm': '两次密码不一致'})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        user = User.objects.create_user(**validated_data)
        return user


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            'email', 'phone', 'first_name', 'last_name', 'avatar',
            'gender', 'birth_date', 'address', 'id_card',
            'emergency_contact', 'emergency_phone', 'is_active'
        ]


class UserPasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True, validators=[validate_password])
    new_password_confirm = serializers.CharField(required=True, write_only=True)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError({'new_password_confirm': '两次密码不一致'})
        return attrs

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('旧密码不正确')
        return value


class PermissionSerializer(serializers.ModelSerializer):
    parent_name = serializers.SerializerMethodField()

    class Meta:
        model = Permission
        fields = [
            'id', 'name', 'code', 'resource', 'action', 'description',
            'parent', 'parent_name', 'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_parent_name(self, obj):
        if obj.parent:
            return obj.parent.name
        return None


class RoleSerializer(serializers.ModelSerializer):
    permissions = serializers.SerializerMethodField()
    user_count = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = [
            'id', 'name', 'code', 'description', 'is_active',
            'permissions', 'user_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_permissions(self, obj):
        role_permissions = RolePermission.objects.filter(role=obj).select_related('permission')
        return [
            {
                'id': rp.permission.id,
                'name': rp.permission.name,
                'code': rp.permission.code,
                'resource': rp.permission.resource,
                'action': rp.permission.action,
            }
            for rp in role_permissions
            if rp.permission.is_active
        ]

    def get_user_count(self, obj):
        return UserRole.objects.filter(role=obj).count()


class RoleCreateSerializer(serializers.ModelSerializer):
    permission_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False
    )

    class Meta:
        model = Role
        fields = ['name', 'code', 'description', 'is_active', 'permission_ids']

    def create(self, validated_data):
        permission_ids = validated_data.pop('permission_ids', [])
        role = Role.objects.create(**validated_data)

        if permission_ids:
            permissions = Permission.objects.filter(id__in=permission_ids, is_active=True)
            RolePermission.objects.bulk_create([
                RolePermission(role=role, permission=permission)
                for permission in permissions
            ])

        return role


class RoleUpdateSerializer(serializers.ModelSerializer):
    permission_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False
    )

    class Meta:
        model = Role
        fields = ['name', 'description', 'is_active', 'permission_ids']

    def update(self, instance, validated_data):
        permission_ids = validated_data.pop('permission_ids', None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if permission_ids is not None:
            RolePermission.objects.filter(role=instance).delete()
            permissions = Permission.objects.filter(id__in=permission_ids, is_active=True)
            RolePermission.objects.bulk_create([
                RolePermission(role=instance, permission=permission)
                for permission in permissions
            ])

        return instance


class UserRoleSerializer(serializers.ModelSerializer):
    user_info = serializers.SerializerMethodField()
    role_info = serializers.SerializerMethodField()

    class Meta:
        model = UserRole
        fields = ['id', 'user', 'user_info', 'role', 'role_info', 'created_at']
        read_only_fields = ['id', 'created_at']

    def get_user_info(self, obj):
        return {
            'id': obj.user.id,
            'username': obj.user.username,
            'email': obj.user.email,
            'phone': obj.user.phone,
        }

    def get_role_info(self, obj):
        return {
            'id': obj.role.id,
            'name': obj.role.name,
            'code': obj.role.code,
        }


class UserRoleCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserRole
        fields = ['user', 'role']

    def validate(self, attrs):
        if UserRole.objects.filter(user=attrs['user'], role=attrs['role']).exists():
            raise serializers.ValidationError('该用户已拥有此角色')
        return attrs


class RolePermissionSerializer(serializers.ModelSerializer):
    role_info = serializers.SerializerMethodField()
    permission_info = serializers.SerializerMethodField()

    class Meta:
        model = RolePermission
        fields = ['id', 'role', 'role_info', 'permission', 'permission_info', 'created_at']
        read_only_fields = ['id', 'created_at']

    def get_role_info(self, obj):
        return {
            'id': obj.role.id,
            'name': obj.role.name,
            'code': obj.role.code,
        }

    def get_permission_info(self, obj):
        return {
            'id': obj.permission.id,
            'name': obj.permission.name,
            'code': obj.permission.code,
            'resource': obj.permission.resource,
            'action': obj.permission.action,
        }
