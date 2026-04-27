from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import User, Role, Permission, UserRole, RolePermission


class Command(BaseCommand):
    help = 'Initialize default roles and permissions for the gym management system'

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write('Initializing default roles and permissions...')

        self.create_default_permissions()
        self.create_default_roles()
        self.create_default_admin_user()

        self.stdout.write(self.style.SUCCESS('Successfully initialized default roles and permissions!'))

    def create_default_permissions(self):
        self.stdout.write('Creating default permissions...')

        permissions_data = [
            ('user_view', '查看用户', 'user', 'view'),
            ('user_create', '创建用户', 'user', 'create'),
            ('user_edit', '编辑用户', 'user', 'edit'),
            ('user_delete', '删除用户', 'user', 'delete'),
            ('user_manage', '管理用户', 'user', 'manage'),

            ('role_view', '查看角色', 'role', 'view'),
            ('role_create', '创建角色', 'role', 'create'),
            ('role_edit', '编辑角色', 'role', 'edit'),
            ('role_delete', '删除角色', 'role', 'delete'),
            ('role_manage', '管理角色', 'role', 'manage'),

            ('permission_view', '查看权限', 'permission', 'view'),
            ('permission_manage', '管理权限', 'permission', 'manage'),

            ('user_role_view', '查看用户角色', 'user_role', 'view'),
            ('user_role_manage', '管理用户角色', 'user_role', 'manage'),

            ('role_permission_view', '查看角色权限', 'role_permission', 'view'),
            ('role_permission_manage', '管理角色权限', 'role_permission', 'manage'),

            ('member_view', '查看会员', 'member', 'view'),
            ('member_create', '创建会员', 'member', 'create'),
            ('member_edit', '编辑会员', 'member', 'edit'),
            ('member_delete', '删除会员', 'member', 'delete'),
            ('member_manage', '管理会员', 'member', 'manage'),

            ('coach_view', '查看教练', 'coach', 'view'),
            ('coach_create', '创建教练', 'coach', 'create'),
            ('coach_edit', '编辑教练', 'coach', 'edit'),
            ('coach_delete', '删除教练', 'coach', 'delete'),
            ('coach_manage', '管理教练', 'coach', 'manage'),

            ('course_view', '查看课程', 'course', 'view'),
            ('course_create', '创建课程', 'course', 'create'),
            ('course_edit', '编辑课程', 'course', 'edit'),
            ('course_delete', '删除课程', 'course', 'delete'),
            ('course_manage', '管理课程', 'course', 'manage'),
            ('course_book', '预约课程', 'course', 'book'),
            ('course_schedule', '排课', 'course', 'schedule'),

            ('equipment_view', '查看器材', 'equipment', 'view'),
            ('equipment_create', '创建器材', 'equipment', 'create'),
            ('equipment_edit', '编辑器材', 'equipment', 'edit'),
            ('equipment_delete', '删除器材', 'equipment', 'delete'),
            ('equipment_manage', '管理器材', 'equipment', 'manage'),
            ('equipment_book', '预约器材', 'equipment', 'book'),
            ('equipment_maintenance', '维护器材', 'equipment', 'maintenance'),

            ('booking_view', '查看预约', 'booking', 'view'),
            ('booking_create', '创建预约', 'booking', 'create'),
            ('booking_edit', '编辑预约', 'booking', 'edit'),
            ('booking_cancel', '取消预约', 'booking', 'cancel'),
            ('booking_manage', '管理预约', 'booking', 'manage'),

            ('finance_view', '查看财务', 'finance', 'view'),
            ('finance_create', '创建交易', 'finance', 'create'),
            ('finance_edit', '编辑交易', 'finance', 'edit'),
            ('finance_delete', '删除交易', 'finance', 'delete'),
            ('finance_manage', '管理财务', 'finance', 'manage'),
            ('finance_reconcile', '对账', 'finance', 'reconcile'),
            ('finance_report', '生成报表', 'finance', 'report'),
            ('pos_operate', 'POS收银', 'finance', 'pos'),

            ('analytics_view', '查看分析', 'analytics', 'view'),
            ('analytics_report', '生成分析报告', 'analytics', 'report'),
            ('analytics_predict', '预测分析', 'analytics', 'predict'),
            ('recommendation_view', '查看推荐', 'recommendation', 'view'),
            ('recommendation_manage', '管理推荐', 'recommendation', 'manage'),

            ('churn_view', '查看流失预测', 'churn', 'view'),
            ('churn_manage', '管理流失风险', 'churn', 'manage'),
            ('churn_action', '执行挽留措施', 'churn', 'action'),

            ('check_in', '签到', 'system', 'check_in'),
            ('check_out', '签退', 'system', 'check_out'),
            ('report_view', '查看报表', 'system', 'report'),
            ('settings_view', '查看设置', 'system', 'settings'),
            ('settings_manage', '管理设置', 'system', 'manage_settings'),
        ]

        for code, name, resource, action in permissions_data:
            permission, created = Permission.objects.get_or_create(
                code=code,
                defaults={
                    'name': name,
                    'resource': resource,
                    'action': action,
                    'is_active': True
                }
            )
            if created:
                self.stdout.write(f'  Created permission: {code}')
            else:
                self.stdout.write(f'  Permission already exists: {code}')

    def create_default_roles(self):
        self.stdout.write('Creating default roles...')

        roles_data = [
            {
                'name': '超级管理员',
                'code': 'super_admin',
                'description': '拥有系统全部权限的管理员',
            },
            {
                'name': '系统管理员',
                'code': 'admin',
                'description': '拥有系统管理权限的管理员',
            },
            {
                'name': '前台接待',
                'code': 'receptionist',
                'description': '负责前台接待、会员签到、收银等工作',
            },
            {
                'name': '教练主管',
                'code': 'coach_manager',
                'description': '负责教练管理、排课安排等工作',
            },
            {
                'name': '教练',
                'code': 'coach',
                'description': '负责授课、私教预约等工作',
            },
            {
                'name': '财务人员',
                'code': 'financial',
                'description': '负责财务管理、报表统计等工作',
            },
            {
                'name': '器材管理员',
                'code': 'equipment_manager',
                'description': '负责器材管理、维护保养等工作',
            },
            {
                'name': '会员',
                'code': 'member',
                'description': '普通会员角色',
            },
        ]

        all_permissions = list(Permission.objects.filter(is_active=True))

        for role_data in roles_data:
            role, created = Role.objects.get_or_create(
                code=role_data['code'],
                defaults={
                    'name': role_data['name'],
                    'description': role_data['description'],
                    'is_active': True
                }
            )
            if created:
                self.stdout.write(f'  Created role: {role_data["name"]} ({role_data["code"]})')
            else:
                self.stdout.write(f'  Role already exists: {role_data["name"]} ({role_data["code"]})')

            self.assign_role_permissions(role, all_permissions)

    def assign_role_permissions(self, role, all_permissions):
        permission_mapping = {
            'super_admin': [p.code for p in all_permissions],
            'admin': [
                'user_view', 'user_create', 'user_edit', 'user_delete', 'user_manage',
                'role_view', 'role_create', 'role_edit', 'role_delete', 'role_manage',
                'permission_view', 'permission_manage',
                'user_role_view', 'user_role_manage',
                'role_permission_view', 'role_permission_manage',
                'member_view', 'member_create', 'member_edit', 'member_delete', 'member_manage',
                'coach_view', 'coach_create', 'coach_edit', 'coach_delete', 'coach_manage',
                'course_view', 'course_create', 'course_edit', 'course_delete', 'course_manage',
                'course_book', 'course_schedule',
                'equipment_view', 'equipment_create', 'equipment_edit', 'equipment_delete',
                'equipment_manage', 'equipment_book', 'equipment_maintenance',
                'booking_view', 'booking_create', 'booking_edit', 'booking_cancel', 'booking_manage',
                'finance_view', 'finance_create', 'finance_edit', 'finance_delete', 'finance_manage',
                'finance_reconcile', 'finance_report', 'pos_operate',
                'analytics_view', 'analytics_report', 'analytics_predict',
                'recommendation_view', 'recommendation_manage',
                'churn_view', 'churn_manage', 'churn_action',
                'check_in', 'check_out', 'report_view', 'settings_view', 'settings_manage',
            ],
            'receptionist': [
                'user_view',
                'member_view', 'member_create', 'member_edit', 'member_manage',
                'coach_view',
                'course_view', 'course_book',
                'equipment_view', 'equipment_book',
                'booking_view', 'booking_create', 'booking_edit', 'booking_cancel',
                'check_in', 'check_out',
                'pos_operate',
                'finance_view',
            ],
            'coach_manager': [
                'coach_view', 'coach_create', 'coach_edit', 'coach_delete', 'coach_manage',
                'course_view', 'course_create', 'course_edit', 'course_delete', 'course_manage',
                'course_schedule',
                'member_view',
                'booking_view', 'booking_manage',
            ],
            'coach': [
                'coach_view',
                'course_view', 'course_book', 'course_schedule',
                'member_view',
                'booking_view',
            ],
            'financial': [
                'finance_view', 'finance_create', 'finance_edit', 'finance_delete', 'finance_manage',
                'finance_reconcile', 'finance_report', 'pos_operate',
                'member_view',
                'report_view',
            ],
            'equipment_manager': [
                'equipment_view', 'equipment_create', 'equipment_edit', 'equipment_delete',
                'equipment_manage', 'equipment_maintenance',
                'booking_view',
            ],
            'member': [
                'member_view',
                'course_view', 'course_book',
                'equipment_view', 'equipment_book',
                'booking_view', 'booking_create', 'booking_edit', 'booking_cancel',
                'check_in',
            ],
        }

        if role.code in permission_mapping:
            role_codes = permission_mapping[role.code]
            permissions = [p for p in all_permissions if p.code in role_codes]

            RolePermission.objects.filter(role=role).delete()
            RolePermission.objects.bulk_create([
                RolePermission(role=role, permission=perm)
                for perm in permissions
            ])

            self.stdout.write(f'    Assigned {len(permissions)} permissions to role: {role.name}')

    def create_default_admin_user(self):
        self.stdout.write('Creating default admin user...')

        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@gym.com',
                'is_staff': True,
                'is_superuser': True,
                'is_active': True,
                'first_name': '系统',
                'last_name': '管理员',
            }
        )

        if created:
            admin_user.set_password('admin123')
            admin_user.save()
            self.stdout.write(f'  Created default admin user: admin (password: admin123)')

            super_admin_role = Role.objects.filter(code='super_admin').first()
            if super_admin_role:
                UserRole.objects.get_or_create(
                    user=admin_user,
                    role=super_admin_role
                )
                self.stdout.write(f'  Assigned super_admin role to admin user')
        else:
            self.stdout.write(f'  Default admin user already exists')
