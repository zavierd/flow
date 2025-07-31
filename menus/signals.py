"""
菜单缓存信号处理器
当菜单或权限发生变化时自动清除相关缓存
"""

from django.db.models.signals import post_save, post_delete, m2m_changed
from django.dispatch import receiver
from django.contrib.auth.models import User, Group
from django.conf import settings

from .models import Menu, MenuPermission
from .cache import MenuCacheManager


@receiver(post_save, sender=Menu)
def menu_post_save_handler(sender, instance, created, **kwargs):
    """
    菜单保存后的信号处理
    清除相关缓存
    """
    try:
        # 清除菜单相关缓存
        MenuCacheManager.invalidate_menu_cache(instance.id)

        # 如果菜单状态发生变化，清除所有用户的菜单缓存
        if not created:
            # 对于更新操作，清除所有菜单缓存以确保一致性
            MenuCacheManager.clear_all_menu_cache()

        # 清除SimpleUI菜单缓存
        _clear_simpleui_menu_cache()

        # 更新SimpleUI动态配置
        _update_simpleui_dynamic_config()

        if getattr(settings, 'DEBUG', False):
            action = "创建" if created else "更新"
            print(f"菜单 '{instance.name}' 已{action}，缓存已清除，SimpleUI配置已更新")

    except Exception as e:
        if getattr(settings, 'DEBUG', False):
            print(f"Error in menu post_save signal: {e}")


@receiver(post_delete, sender=Menu)
def menu_post_delete_handler(sender, instance, **kwargs):
    """
    菜单删除后的信号处理
    清除相关缓存
    """
    try:
        # 菜单删除后清除所有相关缓存
        MenuCacheManager.clear_all_menu_cache()

        # 清除SimpleUI菜单缓存
        _clear_simpleui_menu_cache()

        # 更新SimpleUI动态配置
        _update_simpleui_dynamic_config()

        if getattr(settings, 'DEBUG', False):
            print(f"菜单 '{instance.name}' 已删除，所有缓存已清除，Jazzmin配置已更新")

    except Exception as e:
        if getattr(settings, 'DEBUG', False):
            print(f"Error in menu post_delete signal: {e}")


@receiver(post_save, sender=MenuPermission)
def menu_permission_post_save_handler(sender, instance, created, **kwargs):
    """
    菜单权限保存后的信号处理
    清除相关用户的缓存
    """
    try:
        # 清除相关用户的缓存
        if instance.user:
            MenuCacheManager.invalidate_user_cache(instance.user.id)

        # 清除相关用户组的所有用户缓存
        if instance.group:
            users_in_group = User.objects.filter(groups=instance.group, is_active=True)
            for user in users_in_group:
                MenuCacheManager.invalidate_user_cache(user.id)

        # 清除相关角色的所有用户缓存
        if instance.role:
            try:
                from user_management.models import UserProfile
                user_profiles = UserProfile.objects.filter(roles=instance.role)
                for profile in user_profiles:
                    MenuCacheManager.invalidate_user_cache(profile.user.id)
            except ImportError:
                pass

        # 清除菜单相关缓存
        MenuCacheManager.invalidate_menu_cache(instance.menu.id)

        if getattr(settings, 'DEBUG', False):
            action = "创建" if created else "更新"
            target = instance.user or instance.group or instance.role
            print(f"菜单权限已{action}，{target} 的缓存已清除")

    except Exception as e:
        if getattr(settings, 'DEBUG', False):
            print(f"Error in menu permission post_save signal: {e}")


@receiver(post_delete, sender=MenuPermission)
def menu_permission_post_delete_handler(sender, instance, **kwargs):
    """
    菜单权限删除后的信号处理
    清除相关用户的缓存
    """
    try:
        # 清除相关用户的缓存
        if instance.user:
            MenuCacheManager.invalidate_user_cache(instance.user.id)

        # 清除相关用户组的所有用户缓存
        if instance.group:
            users_in_group = User.objects.filter(groups=instance.group, is_active=True)
            for user in users_in_group:
                MenuCacheManager.invalidate_user_cache(user.id)

        # 清除相关角色的所有用户缓存
        if instance.role:
            try:
                from user_management.models import UserProfile
                user_profiles = UserProfile.objects.filter(roles=instance.role)
                for profile in user_profiles:
                    MenuCacheManager.invalidate_user_cache(profile.user.id)
            except ImportError:
                pass

        # 清除菜单相关缓存
        MenuCacheManager.invalidate_menu_cache(instance.menu.id)

        if getattr(settings, 'DEBUG', False):
            target = instance.user or instance.group or instance.role
            print(f"菜单权限已删除，{target} 的缓存已清除")

    except Exception as e:
        if getattr(settings, 'DEBUG', False):
            print(f"Error in menu permission post_delete signal: {e}")


@receiver(m2m_changed, sender=Menu.permissions.through)
def menu_permissions_changed_handler(sender, instance, action, pk_set, **kwargs):
    """
    菜单权限关系变化的信号处理
    """
    try:
        if action in ['post_add', 'post_remove', 'post_clear']:
            # 清除菜单缓存
            MenuCacheManager.invalidate_menu_cache(instance.id)

            # 由于权限变化可能影响多个用户，清除所有菜单缓存
            MenuCacheManager.clear_all_menu_cache()

            if getattr(settings, 'DEBUG', False):
                print(f"菜单 '{instance.name}' 的权限配置已变更，缓存已清除")

    except Exception as e:
        if getattr(settings, 'DEBUG', False):
            print(f"Error in menu permissions m2m_changed signal: {e}")


@receiver(m2m_changed, sender=Menu.groups.through)
def menu_groups_changed_handler(sender, instance, action, pk_set, **kwargs):
    """
    菜单用户组关系变化的信号处理
    """
    try:
        if action in ['post_add', 'post_remove', 'post_clear']:
            # 清除菜单缓存
            MenuCacheManager.invalidate_menu_cache(instance.id)

            # 清除相关用户组的用户缓存
            if pk_set:
                groups = Group.objects.filter(id__in=pk_set)
                for group in groups:
                    users_in_group = User.objects.filter(groups=group, is_active=True)
                    for user in users_in_group:
                        MenuCacheManager.invalidate_user_cache(user.id)

            if getattr(settings, 'DEBUG', False):
                print(f"菜单 '{instance.name}' 的用户组配置已变更，缓存已清除")

    except Exception as e:
        if getattr(settings, 'DEBUG', False):
            print(f"Error in menu groups m2m_changed signal: {e}")


def _clear_simpleui_menu_cache():
    """清除SimpleUI菜单缓存"""
    try:
        from .simpleui_integration import clear_simpleui_cache
        clear_simpleui_cache()
        if getattr(settings, 'DEBUG', False):
            print("SimpleUI菜单缓存已清除")
    except ImportError:
        # 如果导入失败，直接清除相关缓存键
        from django.core.cache import cache
        try:
            cache_keys = cache.keys('simpleui_config_*')
            if cache_keys:
                cache.delete_many(cache_keys)
                if getattr(settings, 'DEBUG', False):
                    print(f"已清除 {len(cache_keys)} 个SimpleUI菜单缓存键")
        except Exception as e:
            if getattr(settings, 'DEBUG', False):
                print(f"清除SimpleUI菜单缓存失败: {e}")


def _update_simpleui_dynamic_config():
    """更新SimpleUI动态配置"""
    try:
        from .simpleui_integration import simpleui_manager
        simpleui_manager.refresh_config()
        if getattr(settings, 'DEBUG', False):
            print("SimpleUI动态配置已更新")
    except ImportError as e:
        if getattr(settings, 'DEBUG', False):
            print(f"更新SimpleUI动态配置失败 - 导入错误: {e}")
    except Exception as e:
        if getattr(settings, 'DEBUG', False):
            print(f"更新SimpleUI动态配置失败: {e}")
