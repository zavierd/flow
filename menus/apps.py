from django.apps import AppConfig


class MenusConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'menus'
    verbose_name = '菜单管理'

    def ready(self):
        """应用准备就绪时的初始化操作"""
        # 导入信号处理器
        try:
            from . import signals
        except ImportError:
            pass

        # 初始化SimpleUI动态配置
        self._initialize_simpleui_config()

    def _initialize_simpleui_config(self):
        """初始化SimpleUI动态配置"""
        try:
            from .simpleui_integration import simpleui_manager
            simpleui_manager.refresh_config()

            from django.conf import settings
            if getattr(settings, 'DEBUG', False):
                print("SimpleUI动态配置初始化完成")

        except Exception as e:
            from django.conf import settings
            if getattr(settings, 'DEBUG', False):
                print(f"SimpleUI动态配置初始化失败: {e}")
