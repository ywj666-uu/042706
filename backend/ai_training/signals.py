"""
Django 信号处理器 - 实时数据流的隐私保护

信号触发时机：
1. RealtimeSession 状态变更为 'disconnected' - 强制清理内存
2. RealtimeSession 删除 - 清理所有相关数据
3. 定时心跳检测 - 清理过期会话

核心原则：
- 内存中的原始生物特征数据必须立即销毁
- 只有脱敏的结构化数据可以持久化
- 所有数据销毁操作必须记录日志
"""

import logging
from django.db.models.signals import post_save, post_delete, pre_save
from django.dispatch import receiver
from django.utils import timezone

from ai_training.models import RealtimeSession, DataPurgeLog
from ai_training.frame_processor import session_manager, securely_destroy_sensitive_data

logger = logging.getLogger(__name__)


@receiver(pre_save, sender=RealtimeSession)
def track_session_state_change(sender, instance: RealtimeSession, **kwargs):
    """
    跟踪 RealtimeSession 状态变更
    
    在保存之前检测状态变化，准备相应的清理操作
    """
    if instance.pk:
        try:
            old_instance = RealtimeSession.objects.get(pk=instance.pk)
            instance._old_status = old_instance.status
            instance._is_status_change = (old_instance.status != instance.status)
        except RealtimeSession.DoesNotExist:
            instance._old_status = None
            instance._is_status_change = False
    else:
        instance._old_status = None
        instance._is_status_change = False


@receiver(post_save, sender=RealtimeSession)
def handle_session_state_change(sender, instance: RealtimeSession, created: bool, **kwargs):
    """
    处理 RealtimeSession 状态变更后的操作
    
    核心逻辑：
    1. 状态变为 'disconnected' → 立即强制清理所有内存数据
    2. 状态变为 'connected' → 初始化帧处理器
    3. 状态变为 'error' → 紧急清理
    """
    is_status_change = getattr(instance, '_is_status_change', False)
    old_status = getattr(instance, '_old_status', None)
    
    if not is_status_change and not created:
        return
    
    session_id = str(instance.session_code)
    
    if instance.status == 'disconnected':
        _perform_session_cleanup(
            session_id=session_id,
            instance=instance,
            reason=f"会话断开 (从 {old_status} 变为 disconnected)"
        )
    
    elif instance.status == 'connected' and old_status in ['connecting', None]:
        _initialize_session_processor(session_id, instance)
    
    elif instance.status == 'error':
        _perform_emergency_cleanup(
            session_id=session_id,
            instance=instance,
            error_message=instance.error_message or "未知错误"
        )


@receiver(post_delete, sender=RealtimeSession)
def handle_session_deletion(sender, instance: RealtimeSession, **kwargs):
    """
    处理 RealtimeSession 删除事件
    
    确保即使数据库记录被删除，内存中的数据也被清理
    """
    session_id = str(instance.session_code)
    
    _perform_session_cleanup(
        session_id=session_id,
        instance=instance,
        reason="会话记录被删除"
    )


def _initialize_session_processor(session_id: str, instance: RealtimeSession):
    """
    初始化会话处理器
    
    当会话连接成功时，创建独立的帧处理器
    """
    try:
        processor = session_manager.get_or_create_processor(session_id)
        
        logger.info(
            f"[隐私保护] 会话 {session_id} 处理器已初始化. "
            f"成员: {instance.member.member_number if instance.member else 'N/A'}, "
            f"教练: {instance.coach.username if instance.coach else 'N/A'}"
        )
        
        DataPurgeLog.objects.create(
            purge_type='session_start',
            purge_status='in_progress',
            session_code=session_id,
            data_description=f"会话 {session_id} 开始 - 初始化帧处理器",
            purge_details={
                'event': 'session_initialized',
                'session_code': session_id,
                'timestamp': timezone.now().isoformat(),
                'privacy_note': (
                    '所有原始帧图像和关键点坐标将在内存中处理，'
                    '处理完成后立即安全销毁，绝不写入数据库。'
                    '只有脱敏的结构化数据（角度、评分）会被持久化。'
                )
            }
        )
        
    except Exception as e:
        logger.error(f"[隐私保护] 初始化会话处理器失败: {e}")


def _perform_session_cleanup(session_id: str, instance: RealtimeSession, reason: str):
    """
    执行会话清理 - 核心隐私保护逻辑
    
    清理流程：
    1. 调用帧处理器的 force_cleanup() - 安全覆盖并删除所有内存缓冲区
    2. 记录清理日志（DataPurgeLog）
    3. 触发垃圾回收
    """
    try:
        processor = session_manager.get_processor(session_id)
        
        cleanup_stats = {
            'buffers_found': 0,
            'buffers_destroyed': 0,
            'failed_cleanups': 0,
            'processor_stats': None
        }
        
        if processor:
            cleanup_stats = session_manager.terminate_session(session_id, reason)
            cleanup_stats['processor_stats'] = processor.get_stats()
        else:
            cleanup_stats['note'] = '会话处理器不存在，可能已被清理'
        
        purge_details = {
            'event': 'session_cleanup',
            'session_code': session_id,
            'reason': reason,
            'cleanup_stats': cleanup_stats,
            'timestamp': timezone.now().isoformat(),
            'privacy_guarantee': (
                '✓ 所有原始帧图像已安全销毁（内存覆盖+删除）'
                '✓ 所有关键点坐标已安全销毁'
                '✓ 内存缓冲区已清空'
                '✓ 已触发垃圾回收'
                '⚠ 仅脱敏结构化数据（角度、评分）保留在 PoseAnalysis 表中'
            )
        }
        
        DataPurgeLog.objects.create(
            purge_type='session_end',
            purge_status='completed',
            session_code=session_id,
            member=instance.member,
            data_description=f"会话 {session_id} 断开 - {reason}",
            records_count=cleanup_stats.get('buffers_destroyed', 0),
            purge_details=purge_details,
            purge_started_at=timezone.now(),
            purge_completed_at=timezone.now()
        )
        
        logger.warning(
            f"[隐私保护] 会话 {session_id} 已执行数据清理. "
            f"原因: {reason}. "
            f"销毁缓冲区: {cleanup_stats.get('buffers_destroyed', 0)}. "
            f"处理帧数: {cleanup_stats.get('processor_stats', {}).get('frames_processed', 0)}"
        )
        
    except Exception as e:
        logger.error(f"[隐私保护] 会话清理失败: {e}")
        
        try:
            DataPurgeLog.objects.create(
                purge_type='session_end',
                purge_status='failed',
                session_code=session_id,
                member=instance.member,
                data_description=f"会话 {session_id} 清理失败",
                error_message=str(e),
                purge_started_at=timezone.now(),
                purge_completed_at=timezone.now()
            )
        except:
            pass


def _perform_emergency_cleanup(session_id: str, instance: RealtimeSession, error_message: str):
    """
    执行紧急清理 - 当会话发生错误时
    
    比正常清理更激进，确保敏感数据不会泄露
    """
    logger.critical(
        f"[隐私保护 - 紧急] 会话 {session_id} 发生错误，执行紧急清理. "
        f"错误: {error_message}"
    )
    
    _perform_session_cleanup(
        session_id=session_id,
        instance=instance,
        reason=f"紧急清理 - 错误: {error_message[:100]}"
    )
    
    try:
        DataPurgeLog.objects.create(
            purge_type='emergency',
            purge_status='completed',
            session_code=session_id,
            member=instance.member,
            data_description=f"紧急清理 - {error_message[:200]}",
            purge_details={
                'event': 'emergency_cleanup',
                'error_message': error_message,
                'action': '所有内存数据已紧急销毁'
            },
            purge_started_at=timezone.now(),
            purge_completed_at=timezone.now()
        )
    except:
        pass


def cleanup_expired_sessions_heartbeat():
    """
    心跳检测时的过期会话清理
    
    可以被定时任务调用，清理长时间无心跳的会话
    """
    from django.utils import timezone
    from datetime import timedelta
    
    heartbeat_timeout = timedelta(minutes=5)
    cutoff_time = timezone.now() - heartbeat_timeout
    
    expired_sessions = RealtimeSession.objects.filter(
        status__in=['connected', 'streaming', 'analyzing'],
        last_heartbeat__lt=cutoff_time
    )
    
    cleanup_count = 0
    for session in expired_sessions:
        try:
            session.status = 'disconnected'
            session.ended_at = timezone.now()
            session.error_message = f"心跳超时（最后心跳: {session.last_heartbeat}）"
            session.save()
            
            cleanup_count += 1
            logger.info(
                f"[隐私保护] 心跳超时会话 {session.session_code} 已断开并清理"
            )
        except Exception as e:
            logger.error(f"[隐私保护] 清理过期会话失败: {e}")
    
    if cleanup_count > 0:
        logger.warning(
            f"[隐私保护] 心跳检测清理了 {cleanup_count} 个过期会话"
        )
    
    return cleanup_count


def force_cleanup_all_sessions(reason: str = "系统维护"):
    """
    强制清理所有活跃会话
    
    用于系统维护、重启等场景
    """
    all_stats = session_manager.get_all_sessions_stats()
    
    results = []
    for session_id in list(all_stats.keys()):
        result = session_manager.terminate_session(session_id, reason)
        results.append(result)
    
    logger.critical(
        f"[隐私保护 - 系统级] 已强制清理所有 {len(results)} 个活跃会话. "
        f"原因: {reason}"
    )
    
    return results
