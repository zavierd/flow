"""
产品模型权限控制示例
展示如何在产品模型中应用细粒度权限控制
"""

from django.db import models
from user_management.permissions import (
    FieldPermissionMixin, 
    DataFilterPermissionMixin,
    PermissionManager
)


class ProductWithPermissions(FieldPermissionMixin, DataFilterPermissionMixin, models.Model):
    """
    带权限控制的产品模型示例
    展示如何集成细粒度权限控制
    """
    
    name = models.CharField(max_length=200, verbose_name="产品名称")
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="价格")
    cost = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="成本")
    description = models.TextField(verbose_name="产品描述")
    internal_notes = models.TextField(blank=True, verbose_name="内部备注")
    
    # 使用权限管理器
    objects = PermissionManager()
    
    # 定义字段权限配置
    FIELD_PERMISSIONS = {
        'price': {
            'view': ['products.view_pricing'],
            'edit': ['products.change_pricing'],
        },
        'cost': {
            'view': ['products.view_cost', 'products.manage_product'],
            'edit': ['products.change_cost', 'products.manage_product'],
        },
        'internal_notes': {
            'view': ['products.view_internal_notes', 'products.manage_product'],
            'edit': ['products.change_internal_notes', 'products.manage_product'],
        }
    }
    
    class Meta:
        verbose_name = "产品（权限示例）"
        verbose_name_plural = "产品（权限示例）"
        permissions = [
            ('view_pricing', '查看价格信息'),
            ('change_pricing', '修改价格信息'),
            ('view_cost', '查看成本信息'),
            ('change_cost', '修改成本信息'),
            ('view_internal_notes', '查看内部备注'),
            ('change_internal_notes', '修改内部备注'),
            ('manage_product', '管理产品'),
        ]
    
    def __str__(self):
        return self.name
    
    def to_dict_for_user(self, user):
        """根据用户权限返回字典数据"""
        data = {
            'id': self.id,
            'name': self.name,
            'description': self.description,
        }
        
        # 根据权限添加敏感字段
        if self.has_field_permission(user, 'price', 'view'):
            data['price'] = str(self.price)
        
        if self.has_field_permission(user, 'cost', 'view'):
            data['cost'] = str(self.cost)
        
        if self.has_field_permission(user, 'internal_notes', 'view'):
            data['internal_notes'] = self.internal_notes
        
        return data


# 使用示例
def example_usage():
    """
    权限控制使用示例
    """
    from django.contrib.auth.models import User
    from user_management.permissions import ObjectPermissionManager
    
    # 创建测试用户
    sales_user = User.objects.create_user('sales_user', 'sales@example.com', 'password')
    manager_user = User.objects.create_user('manager_user', 'manager@example.com', 'password')
    
    # 创建测试产品
    product = ProductWithPermissions.objects.create(
        name="测试产品",
        price=100.00,
        cost=60.00,
        description="这是一个测试产品",
        internal_notes="内部备注：需要特别关注"
    )
    
    # 为销售用户分配查看价格权限
    ObjectPermissionManager.assign_object_permission(
        sales_user, 'view_pricing', product
    )
    
    # 为管理员分配管理权限
    ObjectPermissionManager.assign_object_permission(
        manager_user, 'manage_product', product
    )
    
    # 测试权限
    print("=== 权限测试结果 ===")
    
    # 销售用户数据
    sales_data = product.to_dict_for_user(sales_user)
    print(f"销售用户看到的数据: {sales_data}")
    
    # 管理员用户数据
    manager_data = product.to_dict_for_user(manager_user)
    print(f"管理员用户看到的数据: {manager_data}")
    
    # 字段权限检查
    print(f"销售用户能查看价格: {product.has_field_permission(sales_user, 'price', 'view')}")
    print(f"销售用户能查看成本: {product.has_field_permission(sales_user, 'cost', 'view')}")
    print(f"管理员能查看成本: {product.has_field_permission(manager_user, 'cost', 'view')}")
    
    # 对象权限检查
    print(f"销售用户有产品查看权限: {ObjectPermissionManager.has_object_permission(sales_user, 'view_pricing', product)}")
    print(f"管理员有产品管理权限: {ObjectPermissionManager.has_object_permission(manager_user, 'manage_product', product)}")


# API视图权限控制示例
from rest_framework import viewsets, serializers
from rest_framework.decorators import action
from rest_framework.response import Response
from user_management.permissions import APIPermissionMixin, require_permission


class ProductPermissionSerializer(serializers.ModelSerializer):
    """产品权限序列化器"""
    
    class Meta:
        model = ProductWithPermissions
        fields = '__all__'
    
    def to_representation(self, instance):
        """根据用户权限过滤字段"""
        data = super().to_representation(instance)
        user = self.context['request'].user
        
        # 根据字段权限过滤数据
        if not instance.has_field_permission(user, 'price', 'view'):
            data.pop('price', None)
        
        if not instance.has_field_permission(user, 'cost', 'view'):
            data.pop('cost', None)
        
        if not instance.has_field_permission(user, 'internal_notes', 'view'):
            data.pop('internal_notes', None)
        
        return data


class ProductPermissionViewSet(APIPermissionMixin, viewsets.ModelViewSet):
    """产品权限视图集"""
    
    queryset = ProductWithPermissions.objects.all()
    serializer_class = ProductPermissionSerializer
    
    def get_queryset(self):
        """根据用户权限过滤查询集"""
        queryset = super().get_queryset()
        return self.filter_queryset_by_permissions(queryset)
    
    @action(detail=True, methods=['get'])
    @require_permission('products.view_pricing')
    def pricing_info(self, request, pk=None):
        """获取价格信息（需要特定权限）"""
        product = self.get_object()
        return Response({
            'id': product.id,
            'name': product.name,
            'price': product.price,
            'cost': product.cost if product.has_field_permission(request.user, 'cost', 'view') else None
        })
    
    @action(detail=True, methods=['post'])
    @require_permission('products.change_pricing')
    def update_pricing(self, request, pk=None):
        """更新价格信息（需要特定权限）"""
        product = self.get_object()
        
        if 'price' in request.data:
            product.price = request.data['price']
        
        if 'cost' in request.data and product.has_field_permission(request.user, 'cost', 'edit'):
            product.cost = request.data['cost']
        
        product.save()
        
        serializer = self.get_serializer(product)
        return Response(serializer.data)


# 管理命令示例
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = '测试产品权限控制功能'
    
    def handle(self, *args, **options):
        self.stdout.write('开始测试产品权限控制...')
        
        try:
            example_usage()
            self.stdout.write(self.style.SUCCESS('权限控制测试完成！'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'测试失败: {e}'))
