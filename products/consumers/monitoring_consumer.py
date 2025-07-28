"""
实时监控WebSocket消费者

提供实时监控数据的WebSocket推送
创建日期：2025-07-28
"""

import json
import asyncio
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser

from products.services.realtime_monitoring_service import RealtimeMonitoringService

logger = logging.getLogger(__name__)


class MonitoringConsumer(AsyncWebsocketConsumer):
    """实时监控WebSocket消费者"""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.monitoring_service = None
        self.update_task = None
        self.room_group_name = 'monitoring_room'
        self.update_interval = 5  # 5秒更新一次
    
    async def connect(self):
        """WebSocket连接"""
        # 检查用户权限
        user = self.scope.get('user', AnonymousUser())
        
        if user.is_anonymous or not user.is_staff:
            logger.warning(f"未授权的监控连接尝试: {user}")
            await self.close()
            return
        
        # 加入监控房间
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        
        await self.accept()
        
        # 初始化监控服务
        self.monitoring_service = RealtimeMonitoringService()
        
        # 发送初始数据
        await self.send_monitoring_data()
        
        # 启动定期更新任务
        self.update_task = asyncio.create_task(self.periodic_update())
        
        logger.info(f"监控WebSocket连接建立: {user.username}")
    
    async def disconnect(self, close_code):
        """WebSocket断开连接"""
        # 停止定期更新任务
        if self.update_task:
            self.update_task.cancel()
        
        # 离开监控房间
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
        
        logger.info(f"监控WebSocket连接断开: {close_code}")
    
    async def receive(self, text_data):
        """接收WebSocket消息"""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'get_metrics':
                # 请求实时指标
                await self.send_monitoring_data()
            
            elif message_type == 'get_health':
                # 请求健康状态
                await self.send_health_data()
            
            elif message_type == 'get_history':
                # 请求历史数据
                hours = data.get('hours', 24)
                metric_types = data.get('metric_types', None)
                await self.send_historical_data(hours, metric_types)
            
            elif message_type == 'update_interval':
                # 更新推送间隔
                new_interval = data.get('interval', 5)
                if 1 <= new_interval <= 60:  # 限制在1-60秒之间
                    self.update_interval = new_interval
                    await self.send(text_data=json.dumps({
                        'type': 'interval_updated',
                        'interval': self.update_interval
                    }))
            
            else:
                await self.send(text_data=json.dumps({
                    'type': 'error',
                    'message': f'未知消息类型: {message_type}'
                }))
                
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': '无效的JSON格式'
            }))
        except Exception as e:
            logger.error(f"处理WebSocket消息失败: {str(e)}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': f'处理消息失败: {str(e)}'
            }))
    
    async def periodic_update(self):
        """定期更新监控数据"""
        try:
            while True:
                await asyncio.sleep(self.update_interval)
                await self.send_monitoring_data()
        except asyncio.CancelledError:
            logger.info("定期更新任务已取消")
        except Exception as e:
            logger.error(f"定期更新失败: {str(e)}")
    
    async def send_monitoring_data(self):
        """发送监控数据"""
        try:
            # 在线程池中执行同步操作
            metrics = await database_sync_to_async(
                self.monitoring_service.get_realtime_metrics
            )()
            
            await self.send(text_data=json.dumps({
                'type': 'metrics_update',
                'data': metrics
            }))
            
        except Exception as e:
            logger.error(f"发送监控数据失败: {str(e)}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': f'获取监控数据失败: {str(e)}'
            }))
    
    async def send_health_data(self):
        """发送健康状态数据"""
        try:
            health_data = await database_sync_to_async(
                self.monitoring_service.get_system_health
            )()
            
            await self.send(text_data=json.dumps({
                'type': 'health_update',
                'data': health_data
            }))
            
        except Exception as e:
            logger.error(f"发送健康数据失败: {str(e)}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': f'获取健康数据失败: {str(e)}'
            }))
    
    async def send_historical_data(self, hours: int, metric_types: list):
        """发送历史数据"""
        try:
            historical_data = await database_sync_to_async(
                self.monitoring_service.get_historical_metrics
            )(hours, metric_types)
            
            await self.send(text_data=json.dumps({
                'type': 'history_update',
                'data': historical_data
            }))
            
        except Exception as e:
            logger.error(f"发送历史数据失败: {str(e)}")
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': f'获取历史数据失败: {str(e)}'
            }))
    
    # 群组消息处理方法
    async def monitoring_alert(self, event):
        """处理监控告警消息"""
        await self.send(text_data=json.dumps({
            'type': 'alert',
            'data': event['alert_data']
        }))
    
    async def monitoring_broadcast(self, event):
        """处理监控广播消息"""
        await self.send(text_data=json.dumps({
            'type': 'broadcast',
            'data': event['message']
        }))


class AlertConsumer(AsyncWebsocketConsumer):
    """告警WebSocket消费者"""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.room_group_name = 'alerts_room'
    
    async def connect(self):
        """WebSocket连接"""
        # 检查用户权限
        user = self.scope.get('user', AnonymousUser())
        
        if user.is_anonymous or not user.is_staff:
            logger.warning(f"未授权的告警连接尝试: {user}")
            await self.close()
            return
        
        # 加入告警房间
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        
        await self.accept()
        
        logger.info(f"告警WebSocket连接建立: {user.username}")
    
    async def disconnect(self, close_code):
        """WebSocket断开连接"""
        # 离开告警房间
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
        
        logger.info(f"告警WebSocket连接断开: {close_code}")
    
    async def receive(self, text_data):
        """接收WebSocket消息"""
        try:
            data = json.loads(text_data)
            message_type = data.get('type')
            
            if message_type == 'acknowledge_alert':
                # 确认告警
                alert_id = data.get('alert_id')
                await self.acknowledge_alert(alert_id)
            
            elif message_type == 'get_active_alerts':
                # 获取活跃告警
                await self.send_active_alerts()
            
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': '无效的JSON格式'
            }))
        except Exception as e:
            logger.error(f"处理告警WebSocket消息失败: {str(e)}")
    
    async def acknowledge_alert(self, alert_id: str):
        """确认告警"""
        try:
            # 这里可以添加告警确认逻辑
            # 例如：更新数据库中的告警状态
            
            await self.send(text_data=json.dumps({
                'type': 'alert_acknowledged',
                'alert_id': alert_id
            }))
            
        except Exception as e:
            logger.error(f"确认告警失败: {str(e)}")
    
    async def send_active_alerts(self):
        """发送活跃告警"""
        try:
            # 获取活跃告警（这里可以从数据库或缓存获取）
            active_alerts = []  # 模拟数据
            
            await self.send(text_data=json.dumps({
                'type': 'active_alerts',
                'data': active_alerts
            }))
            
        except Exception as e:
            logger.error(f"发送活跃告警失败: {str(e)}")
    
    # 群组消息处理方法
    async def new_alert(self, event):
        """处理新告警消息"""
        await self.send(text_data=json.dumps({
            'type': 'new_alert',
            'data': event['alert_data']
        }))
    
    async def alert_resolved(self, event):
        """处理告警解决消息"""
        await self.send(text_data=json.dumps({
            'type': 'alert_resolved',
            'data': event['alert_data']
        }))
