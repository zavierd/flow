from django.apps import AppConfig


class UserManagementConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'user_management'
    verbose_name = '用户权限管理'

    def ready(self):
        """应用准备就绪时的初始化"""
        # 导入信号处理器
        try:
            import user_management.signals
        except ImportError:
            pass
    verbose_name = '用户权限管理'

    def ready(self):
        """应用准备就绪时的初始化操作"""
        pass
