import json
import os
import sys
import getpass
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction, IntegrityError, DatabaseError
from django.core.exceptions import ValidationError as DjangoValidationError
from accounts.models import User, Role, Permission, UserRole, RolePermission


class Command(BaseCommand):
    help = 'Initialize default roles and permissions for the gym management system'

    def add_arguments(self, parser):
        parser.add_argument(
            '--config',
            type=str,
            help='Path to the RBAC configuration JSON file',
            default=None
        )
        parser.add_argument(
            '--password',
            type=str,
            help='Admin user password (not recommended, use environment variable instead)',
            default=None
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force initialization even if database is not empty',
            default=False
        )
        parser.add_argument(
            '--skip-admin',
            action='store_true',
            help='Skip creating default admin user',
            default=False
        )
        parser.add_argument(
            '--reset-permissions',
            action='store_true',
            help='Reset all permissions and reassign to roles (use with caution)',
            default=False
        )

    def handle(self, *args, **options):
        self.config_path = options['config']
        self.admin_password = options['password']
        self.force = options['force']
        self.skip_admin = options['skip_admin']
        self.reset_permissions = options['reset_permissions']

        try:
            self._execute_initialization()
        except CommandError as e:
            raise e
        except Exception as e:
            self.stderr.write(self.style.ERROR(f'Initialization failed: {str(e)}'))
            self.stderr.write(self.style.ERROR('Transaction rolled back.'))
            raise CommandError('Initialization failed')

    def _execute_initialization(self):
        self.stdout.write('=' * 60)
        self.stdout.write('RBAC Initialization Script')
        self.stdout.write('=' * 60)

        config = self._load_configuration()
        self._validate_configuration(config)

        if not self.force:
            self._check_database_state()

        with transaction.atomic():
            self._create_permissions(config.get('permissions', []))
            self._create_roles(config.get('roles', []))
            self._assign_role_permissions(config.get('role_permissions', {}))
            
            if not self.skip_admin:
                self._create_default_admin_user(config.get('default_admin', {}))

        self.stdout.write(self.style.SUCCESS('\n' + '=' * 60))
        self.stdout.write(self.style.SUCCESS('Initialization completed successfully!'))
        self.stdout.write(self.style.SUCCESS('=' * 60))

    def _load_configuration(self):
        self.stdout.write('\nLoading configuration...')

        if self.config_path:
            config_file = Path(self.config_path)
            if not config_file.exists():
                raise CommandError(f'Configuration file not found: {self.config_path}')
        else:
            config_file = Path(__file__).parent / 'rbac_config.json'
            if not config_file.exists():
                self.stdout.write(self.style.WARNING(
                    f'Default config file not found at {config_file}. '
                    'Using embedded configuration as fallback.'
                ))
                return self._get_fallback_config()

        self.stdout.write(f'  Using configuration file: {config_file}')

        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except json.JSONDecodeError as e:
            raise CommandError(f'Invalid JSON in configuration file: {e}')
        except IOError as e:
            raise CommandError(f'Failed to read configuration file: {e}')

        config_version = config.get('version', 'unknown')
        self.stdout.write(f'  Configuration version: {config_version}')
        self.stdout.write(self.style.SUCCESS('  Configuration loaded successfully'))

        return config

    def _validate_configuration(self, config):
        self.stdout.write('\nValidating configuration...')

        errors = []

        if 'permissions' not in config or not config['permissions']:
            errors.append('No permissions defined in configuration')

        if 'roles' not in config or not config['roles']:
            errors.append('No roles defined in configuration')

        if 'role_permissions' not in config:
            errors.append('No role_permissions defined in configuration')

        if errors:
            for error in errors:
                self.stderr.write(self.style.ERROR(f'  - {error}'))
            raise CommandError('Configuration validation failed')

        permission_codes = set()
        for perm in config.get('permissions', []):
            code = perm.get('code')
            if not code:
                errors.append('Permission without code found')
            elif code in permission_codes:
                errors.append(f'Duplicate permission code: {code}')
            else:
                permission_codes.add(code)

        role_codes = set()
        for role in config.get('roles', []):
            code = role.get('code')
            if not code:
                errors.append('Role without code found')
            elif code in role_codes:
                errors.append(f'Duplicate role code: {code}')
            else:
                role_codes.add(code)

        role_permissions = config.get('role_permissions', {})
        for role_code, perms in role_permissions.items():
            if role_code not in role_codes:
                self.stdout.write(self.style.WARNING(
                    f'  Role "{role_code}" in role_permissions but not in roles list'
                ))
            for perm_code in perms:
                if perm_code not in permission_codes:
                    self.stdout.write(self.style.WARNING(
                        f'  Permission "{perm_code}" for role "{role_code}" not found in permissions list'
                    ))

        if errors:
            for error in errors:
                self.stderr.write(self.style.ERROR(f'  - {error}'))
            raise CommandError('Configuration validation failed')

        self.stdout.write(self.style.SUCCESS('  Configuration validated successfully'))

    def _check_database_state(self):
        self.stdout.write('\nChecking database state...')

        try:
            user_count = User.objects.count()
            role_count = Role.objects.count()
            permission_count = Permission.objects.count()

            self.stdout.write(f'  Users: {user_count}')
            self.stdout.write(f'  Roles: {role_count}')
            self.stdout.write(f'  Permissions: {permission_count}')

            if user_count > 0 and not self.reset_permissions:
                self.stdout.write(self.style.WARNING(
                    '\n  Database is not empty. Use --force to proceed anyway.'
                ))
                self.stdout.write(self.style.WARNING(
                    '  Or use --reset-permissions to only reset permissions and roles.'
                ))
                raise CommandError('Database is not empty. Use --force to override.')

            if role_count > 0 or permission_count > 0:
                if not self.reset_permissions:
                    self.stdout.write(self.style.WARNING(
                        '\n  Roles or permissions already exist in database.'
                    ))
                    self.stdout.write(self.style.WARNING(
                        '  Use --reset-permissions to reset permissions and reassign them.'
                    ))
                else:
                    self.stdout.write(self.style.WARNING(
                        '\n  Will reset permissions and reassign to roles (--reset-permissions flag used).'
                    ))

        except DatabaseError as e:
            raise CommandError(f'Failed to check database state: {e}')

        self.stdout.write(self.style.SUCCESS('  Database check passed'))

    def _create_permissions(self, permissions_data):
        self.stdout.write('\nCreating/Updating permissions...')

        created_count = 0
        updated_count = 0
        skipped_count = 0

        for perm_data in permissions_data:
            code = perm_data.get('code')
            name = perm_data.get('name', code)
            resource = perm_data.get('resource', 'system')
            action = perm_data.get('action', 'view')
            description = perm_data.get('description', '')
            is_active = perm_data.get('is_active', True)

            try:
                permission, created = Permission.objects.get_or_create(
                    code=code,
                    defaults={
                        'name': name,
                        'resource': resource,
                        'action': action,
                        'description': description,
                        'is_active': is_active
                    }
                )

                if created:
                    created_count += 1
                    self.stdout.write(f'  Created permission: {code}')
                else:
                    needs_update = False
                    if permission.name != name:
                        permission.name = name
                        needs_update = True
                    if permission.resource != resource:
                        permission.resource = resource
                        needs_update = True
                    if permission.action != action:
                        permission.action = action
                        needs_update = True
                    if permission.description != description:
                        permission.description = description
                        needs_update = True
                    if permission.is_active != is_active:
                        permission.is_active = is_active
                        needs_update = True

                    if needs_update:
                        permission.save()
                        updated_count += 1
                        self.stdout.write(f'  Updated permission: {code}')
                    else:
                        skipped_count += 1
                        self.stdout.write(f'  Permission unchanged: {code}')

            except IntegrityError as e:
                self.stderr.write(self.style.ERROR(
                    f'  Integrity error creating permission {code}: {e}'
                ))
                raise CommandError(f'Failed to create permission: {code}')
            except Exception as e:
                self.stderr.write(self.style.ERROR(
                    f'  Error creating permission {code}: {e}'
                ))
                raise

        self.stdout.write(self.style.SUCCESS(
            f'  Permissions: {created_count} created, {updated_count} updated, {skipped_count} unchanged'
        ))

    def _create_roles(self, roles_data):
        self.stdout.write('\nCreating/Updating roles...')

        created_count = 0
        updated_count = 0
        skipped_count = 0

        for role_data in roles_data:
            code = role_data.get('code')
            name = role_data.get('name', code)
            description = role_data.get('description', '')
            is_active = role_data.get('is_active', True)

            try:
                role, created = Role.objects.get_or_create(
                    code=code,
                    defaults={
                        'name': name,
                        'description': description,
                        'is_active': is_active
                    }
                )

                if created:
                    created_count += 1
                    self.stdout.write(f'  Created role: {name} ({code})')
                else:
                    needs_update = False
                    if role.name != name:
                        role.name = name
                        needs_update = True
                    if role.description != description:
                        role.description = description
                        needs_update = True
                    if role.is_active != is_active:
                        role.is_active = is_active
                        needs_update = True

                    if needs_update:
                        role.save()
                        updated_count += 1
                        self.stdout.write(f'  Updated role: {name} ({code})')
                    else:
                        skipped_count += 1
                        self.stdout.write(f'  Role unchanged: {name} ({code})')

            except IntegrityError as e:
                self.stderr.write(self.style.ERROR(
                    f'  Integrity error creating role {code}: {e}'
                ))
                raise CommandError(f'Failed to create role: {code}')
            except Exception as e:
                self.stderr.write(self.style.ERROR(
                    f'  Error creating role {code}: {e}'
                ))
                raise

        self.stdout.write(self.style.SUCCESS(
            f'  Roles: {created_count} created, {updated_count} updated, {skipped_count} unchanged'
        ))

    def _assign_role_permissions(self, role_permissions_map):
        self.stdout.write('\nAssigning permissions to roles...')

        if self.reset_permissions:
            self.stdout.write('  Clearing existing role permissions (--reset-permissions)...')
            RolePermission.objects.all().delete()

        all_permissions = {p.code: p for p in Permission.objects.filter(is_active=True)}
        all_roles = {r.code: r for r in Role.objects.all()}

        total_assigned = 0

        for role_code, permission_codes in role_permissions_map.items():
            if role_code not in all_roles:
                self.stdout.write(self.style.WARNING(
                    f'  Role "{role_code}" not found, skipping permission assignment'
                ))
                continue

            role = all_roles[role_code]
            current_permissions = set()

            existing_relations = RolePermission.objects.filter(role=role)
            existing_permission_ids = set()
            for relation in existing_relations:
                existing_permission_ids.add(relation.permission.id)
                current_permissions.add(relation.permission.code)

            permissions_to_assign = []
            permissions_to_remove = []

            for perm_code in permission_codes:
                if perm_code in all_permissions:
                    perm = all_permissions[perm_code]
                    if perm.id not in existing_permission_ids:
                        permissions_to_assign.append(RolePermission(role=role, permission=perm))
                else:
                    self.stdout.write(self.style.WARNING(
                        f'  Permission "{perm_code}" for role "{role_code}" not found in database'
                    ))

            for existing in existing_relations:
                if existing.permission.code not in permission_codes:
                    permissions_to_remove.append(existing)

            if permissions_to_assign:
                RolePermission.objects.bulk_create(permissions_to_assign)
                total_assigned += len(permissions_to_assign)
                self.stdout.write(f'  Assigned {len(permissions_to_assign)} new permissions to role: {role.name}')

            if permissions_to_remove:
                for rel in permissions_to_remove:
                    rel.delete()
                self.stdout.write(f'  Removed {len(permissions_to_remove)} permissions from role: {role.name}')

            if not permissions_to_assign and not permissions_to_remove:
                self.stdout.write(f'  No permission changes needed for role: {role.name}')

        self.stdout.write(self.style.SUCCESS(f'  Total permissions assigned: {total_assigned}'))

    def _create_default_admin_user(self, admin_config):
        self.stdout.write('\nCreating default admin user...')

        username = admin_config.get('username', 'admin')
        email = admin_config.get('email', 'admin@gym.com')
        default_role_code = admin_config.get('default_role', 'super_admin')

        try:
            existing_user = User.objects.filter(username=username).first()
            if existing_user:
                self.stdout.write(self.style.WARNING(
                    f'  User "{username}" already exists. Skipping admin user creation.'
                ))
                self.stdout.write(self.style.WARNING(
                    '  If you need to reset the password, use Django admin or createsuperuser command.'
                ))
                return

            password = self._get_admin_password()

            admin_user = User.objects.create(
                username=username,
                email=email,
                is_staff=True,
                is_superuser=True,
                is_active=True,
                first_name=admin_config.get('first_name', '系统'),
                last_name=admin_config.get('last_name', '管理员')
            )

            admin_user.set_password(password)
            admin_user.save()

            self.stdout.write(self.style.SUCCESS(f'  Created admin user: {username}'))
            self.stdout.write(self.style.SUCCESS(
                '  Password has been set (not displayed for security)'
            ))

            try:
                super_admin_role = Role.objects.get(code=default_role_code)
                UserRole.objects.create(user=admin_user, role=super_admin_role)
                self.stdout.write(self.style.SUCCESS(
                    f'  Assigned "{super_admin_role.name}" role to admin user'
                ))
            except Role.DoesNotExist:
                self.stdout.write(self.style.WARNING(
                    f'  Role "{default_role_code}" not found. Admin user created without role assignment.'
                ))

        except IntegrityError as e:
            self.stderr.write(self.style.ERROR(f'  Integrity error creating admin user: {e}'))
            raise CommandError('Failed to create admin user')
        except DjangoValidationError as e:
            self.stderr.write(self.style.ERROR(f'  Validation error: {e}'))
            raise CommandError('Invalid admin user data')
        except Exception as e:
            self.stderr.write(self.style.ERROR(f'  Error creating admin user: {e}'))
            raise

    def _get_admin_password(self):
        if self.admin_password:
            self.stdout.write(self.style.WARNING(
                '  Warning: Password provided via command line argument. '
                'This is not recommended for production use.'
            ))
            self.stdout.write(self.style.WARNING(
                '  Use DJANGO_ADMIN_PASSWORD environment variable instead.'
            ))
            return self.admin_password

        env_password = os.environ.get('DJANGO_ADMIN_PASSWORD')
        if env_password:
            self.stdout.write('  Using password from DJANGO_ADMIN_PASSWORD environment variable')
            return env_password

        if sys.stdin.isatty():
            self.stdout.write('\nPlease set a password for the admin user.')
            self.stdout.write('(Minimum 8 characters recommended)')

            while True:
                password1 = getpass.getpass(prompt='  Enter password: ')
                password2 = getpass.getpass(prompt='  Confirm password: ')

                if password1 != password2:
                    self.stderr.write(self.style.ERROR('  Passwords do not match. Please try again.'))
                    continue

                if len(password1) < 8:
                    self.stdout.write(self.style.WARNING(
                        '  Warning: Password is less than 8 characters. '
                        'This is not recommended for production use.'
                    ))
                    confirm = input('  Do you want to continue? (y/N): ')
                    if confirm.lower() != 'y':
                        continue

                return password1
        else:
            raise CommandError(
                'No password provided and not running in interactive mode. '
                'Please set DJANGO_ADMIN_PASSWORD environment variable or use --password argument.'
            )

    def _get_fallback_config(self):
        return {
            'version': '1.0.0-fallback',
            'description': 'Fallback configuration (embedded)',
            'permissions': [
                {'code': 'user_view', 'name': '查看用户', 'resource': 'user', 'action': 'view'},
                {'code': 'user_create', 'name': '创建用户', 'resource': 'user', 'action': 'create'},
                {'code': 'user_edit', 'name': '编辑用户', 'resource': 'user', 'action': 'edit'},
                {'code': 'user_delete', 'name': '删除用户', 'resource': 'user', 'action': 'delete'},
                {'code': 'user_manage', 'name': '管理用户', 'resource': 'user', 'action': 'manage'},
                {'code': 'role_view', 'name': '查看角色', 'resource': 'role', 'action': 'view'},
                {'code': 'role_create', 'name': '创建角色', 'resource': 'role', 'action': 'create'},
                {'code': 'role_edit', 'name': '编辑角色', 'resource': 'role', 'action': 'edit'},
                {'code': 'role_delete', 'name': '删除角色', 'resource': 'role', 'action': 'delete'},
                {'code': 'role_manage', 'name': '管理角色', 'resource': 'role', 'action': 'manage'},
                {'code': 'permission_view', 'name': '查看权限', 'resource': 'permission', 'action': 'view'},
                {'code': 'permission_manage', 'name': '管理权限', 'resource': 'permission', 'action': 'manage'},
            ],
            'roles': [
                {'code': 'super_admin', 'name': '超级管理员', 'description': '拥有系统全部权限', 'is_active': True},
                {'code': 'admin', 'name': '系统管理员', 'description': '拥有系统管理权限', 'is_active': True},
            ],
            'role_permissions': {
                'super_admin': ['user_view', 'user_create', 'user_edit', 'user_delete', 'user_manage',
                               'role_view', 'role_create', 'role_edit', 'role_delete', 'role_manage',
                               'permission_view', 'permission_manage'],
                'admin': ['user_view', 'user_create', 'user_edit', 'user_delete', 'user_manage',
                         'role_view', 'role_create', 'role_edit', 'role_delete', 'role_manage',
                         'permission_view', 'permission_manage'],
            },
            'default_admin': {
                'username': 'admin',
                'email': 'admin@gym.com',
                'is_staff': True,
                'is_superuser': True,
                'is_active': True,
                'first_name': '系统',
                'last_name': '管理员',
                'default_role': 'super_admin'
            }
        }
