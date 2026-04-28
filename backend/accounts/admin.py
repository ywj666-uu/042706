from django.db import models
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from accounts.models import User, Role, Permission, UserRole, RolePermission


class UserRoleInline(admin.TabularInline):
    model = UserRole
    extra = 0
    verbose_name = '用户角色'
    verbose_name_plural = '用户角色'


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'phone', 'first_name', 'last_name', 'is_active', 'is_staff', 'is_superuser')
    list_filter = ('is_active', 'is_staff', 'is_superuser', 'gender')
    search_fields = ('username', 'email', 'phone', 'first_name', 'last_name')
    readonly_fields = ('last_login', 'date_joined', 'created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('个人信息', {'fields': ('first_name', 'last_name', 'email', 'phone', 'avatar', 'gender', 'birth_date', 'address', 'id_card', 'emergency_contact', 'emergency_phone')}),
        ('权限', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('重要日期', {'fields': ('last_login', 'date_joined', 'created_at', 'updated_at')}),
    )
    
    inlines = [UserRoleInline]


class RolePermissionInline(admin.TabularInline):
    model = RolePermission
    extra = 0
    verbose_name = '角色权限'
    verbose_name_plural = '角色权限'


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'description', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'code', 'description')
    readonly_fields = ('created_at', 'updated_at')
    
    inlines = [RolePermissionInline]


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'resource', 'action', 'parent', 'is_active')
    list_filter = ('resource', 'action', 'is_active')
    search_fields = ('name', 'code', 'resource', 'description')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'created_at')
    list_filter = ('role',)
    search_fields = ('user__username', 'role__name')
    readonly_fields = ('created_at',)


@admin.register(RolePermission)
class RolePermissionAdmin(admin.ModelAdmin):
    list_display = ('role', 'permission', 'created_at')
    list_filter = ('role',)
    search_fields = ('role__name', 'permission__name')
    readonly_fields = ('created_at',)
