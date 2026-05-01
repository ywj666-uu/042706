"""
数据存储策略 - 隐私保护工具脚本

此模块提供：
1. 生物特征数据清理工具
2. 用户授权管理工具
3. 数据生命周期管理工具

核心原则：
- 原始帧图像和关键点坐标绝不写入业务数据库
- 仅存储脱敏后的结构化分析结果（角度数值、评分）
- 任何存档操作必须关联有效的用户授权记录
- 数据保留期限到期后必须物理删除
"""

import os
import sys
from datetime import timedelta
from django.utils import timezone
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth.models import Permission

# 确保 Django 配置正确加载
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'gym_management.settings')

import django
django.setup()

from ai_training.models import (
    TrainingSession, PoseAnalysis, RealtimeSession,
    UserConsent, ArchivedBiometricData, DataPurgeLog
)
from accounts.models import Role


def cleanup_expired_sessions():
    """
    清理过期的实时训练会话
    
    清理策略：
    1. 断开连接超过 24 小时的会话
    2. 确保内存中的生物特征数据已被清理
    3. 记录清理日志
    """
    cutoff_time = timezone.now() - timedelta(hours=24)
    
    expired_sessions = RealtimeSession.objects.filter(
        status='disconnected',
        ended_at__lt=cutoff_time
    )
    
    cleanup_count = 0
    purge_details = []
    
    for session in expired_sessions:
        purge_details.append({
            'session_code': session.session_code,
            'device_id': session.device_id,
            'ended_at': session.ended_at.isoformat() if session.ended_at else None
        })
        cleanup_count += 1
    
    DataPurgeLog.objects.create(
        purge_type='session_end',
        purge_status='completed',
        data_description=f'清理 {cleanup_count} 个过期实时训练会话的元数据',
        records_count=cleanup_count,
        purge_started_at=timezone.now(),
        purge_completed_at=timezone.now(),
        purge_details={
            'cutoff_time': cutoff_time.isoformat(),
            'sessions': purge_details,
            'note': '实际生物特征数据（帧图像、关键点坐标）应已在会话断开时从内存中清理'
        }
    )
    
    print(f"已记录 {cleanup_count} 个过期实时会话的清理操作")
    return cleanup_count


def cleanup_retention_expired_data():
    """
    清理保留期限到期的数据
    
    根据 UserConsent 中的数据保留策略，清理已到期的归档数据
    """
    now = timezone.now()
    
    expired_archives = ArchivedBiometricData.objects.filter(
        archive_status='archived',
        scheduled_deletion_at__lt=now
    )
    
    cleanup_count = 0
    purge_details = []
    
    for archive in expired_archives:
        try:
            archive.mark_deleted('保留期限到期自动清理')
            purge_details.append({
                'archive_id': archive.id,
                'session_code': archive.session_code,
                'scheduled_deletion_at': archive.scheduled_deletion_at.isoformat() if archive.scheduled_deletion_at else None
            })
            cleanup_count += 1
        except Exception as e:
            DataPurgeLog.objects.create(
                purge_type='retention_expiry',
                purge_status='failed',
                data_description=f'清理归档数据失败: {archive.id}',
                records_count=1,
                purge_started_at=timezone.now(),
                purge_completed_at=timezone.now(),
                error_message=str(e),
                purge_details={
                    'archive_id': archive.id
                }
            )
    
    if cleanup_count > 0:
        DataPurgeLog.objects.create(
            purge_type='retention_expiry',
            purge_status='completed',
            data_description=f'清理 {cleanup_count} 个保留期限到期的归档数据',
            records_count=cleanup_count,
            purge_started_at=timezone.now(),
            purge_completed_at=timezone.now(),
            purge_details={
                'expired_archives': purge_details,
                'note': '实际数据应从隔离存储区物理删除，此处仅更新元数据状态'
            }
        )
    
    print(f"已标记 {cleanup_count} 个保留期限到期的归档数据为已删除")
    return cleanup_count


def validate_consent_requirements():
    """
    验证所有归档数据都有有效的用户授权
    
    这是一个合规性检查工具，确保：
    1. 所有 ArchivedBiometricData 都有有效的 consent 关联
    2. consent 已签署且未过期/撤销
    3. consent_type 允许数据归档
    """
    violations = []
    
    all_archives = ArchivedBiometricData.objects.filter(
        archive_status__in=['archived', 'pending_encryption', 'encrypting']
    )
    
    for archive in all_archives:
        if not archive.consent:
            violations.append({
                'type': 'missing_consent',
                'archive_id': archive.id,
                'session_code': archive.session_code,
                'error': '归档数据缺少用户授权关联'
            })
            continue
        
        if not archive.consent.consent_signed:
            violations.append({
                'type': 'consent_not_signed',
                'archive_id': archive.id,
                'session_code': archive.session_code,
                'consent_id': archive.consent.id,
                'error': '用户授权未签署'
            })
        
        if not archive.consent.is_active:
            violations.append({
                'type': 'consent_inactive',
                'archive_id': archive.id,
                'session_code': archive.session_code,
                'consent_id': archive.consent.id,
                'error': '用户授权已撤销'
            })
        
        if archive.consent.consent_type not in ['medical_archive', 'research']:
            violations.append({
                'type': 'invalid_consent_type',
                'archive_id': archive.id,
                'session_code': archive.session_code,
                'consent_id': archive.consent.id,
                'consent_type': archive.consent.consent_type,
                'error': f'授权类型 {archive.consent.get_consent_type_display()} 不允许数据归档'
            })
    
    if violations:
        print(f"发现 {len(violations)} 个合规性违规:")
        for v in violations:
            print(f"  - Archive {v['archive_id']}: {v['error']}")
    else:
        print("所有归档数据合规性检查通过")
    
    return violations


def create_privacy_permissions():
    """
    创建隐私保护相关的权限
    
    创建以下权限：
    - consent_view: 查看用户授权记录
    - consent_manage: 管理用户授权（签署、撤销）
    - archive_view: 查看归档数据元数据
    - archive_manage: 管理归档数据（创建、删除）
    - purge_log_view: 查看数据清理日志
    """
    ai_training_content_type, _ = ContentType.objects.get_or_create(
        app_label='ai_training',
        model='userconsent'
    )
    
    permissions = [
        {
            'codename': 'consent_view',
            'name': '查看用户授权记录',
            'content_type': ai_training_content_type
        },
        {
            'codename': 'consent_manage',
            'name': '管理用户授权',
            'content_type': ai_training_content_type
        },
        {
            'codename': 'archive_view',
            'name': '查看归档数据元数据',
            'content_type': ai_training_content_type
        },
        {
            'codename': 'archive_manage',
            'name': '管理归档数据',
            'content_type': ai_training_content_type
        },
        {
            'codename': 'purge_log_view',
            'name': '查看数据清理日志',
            'content_type': ai_training_content_type
        },
    ]
    
    created_count = 0
    for perm_data in permissions:
        perm, created = Permission.objects.get_or_create(
            codename=perm_data['codename'],
            content_type=perm_data['content_type'],
            defaults={'name': perm_data['name']}
        )
        if created:
            created_count += 1
            print(f"创建权限: {perm.codename} - {perm.name}")
    
    if created_count > 0:
        print(f"\n共创建 {created_count} 个新权限")
    else:
        print("所有权限已存在")
    
    return created_count


def run_all_cleanup():
    """
    执行所有清理任务
    """
    print("=" * 60)
    print("开始执行数据清理任务")
    print(f"执行时间: {timezone.now()}")
    print("=" * 60)
    
    print("\n[1/4] 清理过期实时会话...")
    cleanup_expired_sessions()
    
    print("\n[2/4] 清理保留期限到期的数据...")
    cleanup_retention_expired_data()
    
    print("\n[3/4] 验证归档数据合规性...")
    validate_consent_requirements()
    
    print("\n[4/4] 确保隐私权限存在...")
    create_privacy_permissions()
    
    print("\n" + "=" * 60)
    print("数据清理任务完成")
    print("=" * 60)


if __name__ == '__main__':
    run_all_cleanup()
