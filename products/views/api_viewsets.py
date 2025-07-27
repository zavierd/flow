"""
Products API ViewSets
REST Framework API视图集合
"""

from django.db.models import Q, Count, Prefetch
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend

from .base import BaseViewSet, logger
from products.models import Category, Brand, Attribute, SPU, SKU
from products.serializers import (
    CategorySerializer, BrandSerializer, AttributeSerializer,
    SPUSerializer, SKUListSerializer, SKUDetailSerializer, FilterSerializer
)


class CategoryViewSet(BaseViewSet):
    """分类API ViewSet"""
    queryset = Category.objects.filter(is_active=True).order_by('order', 'name')
    serializer_class = CategorySerializer
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'order', 'created_at']
    ordering = ['order', 'name']

    def get_queryset(self):
        """优化查询，预加载相关数据"""
        queryset = super().get_queryset()
        
        # 如果需要包含子分类，使用prefetch_related
        if self.action in ['list', 'retrieve']:
            queryset = queryset.prefetch_related('children')
        
        return queryset

    @action(detail=True, methods=['get'])
    def children(self, request, pk=None):
        """获取子分类"""
        category = self.get_object()
        children = category.children.filter(is_active=True).order_by('sort_order', 'name')
        serializer = self.get_serializer(children, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def tree(self, request):
        """获取分类树结构"""
        # 只获取顶级分类
        root_categories = self.get_queryset().filter(parent__isnull=True)
        serializer = self.get_serializer(root_categories, many=True)
        return Response(serializer.data)


class BrandViewSet(BaseViewSet):
    """品牌API ViewSet"""
    queryset = Brand.objects.filter(is_active=True).order_by('name')
    serializer_class = BrandSerializer
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'created_at']
    ordering = ['name']

    @action(detail=True, methods=['get'])
    def products(self, request, pk=None):
        """获取品牌下的产品"""
        brand = self.get_object()
        skus = SKU.objects.filter(brand=brand, status='active').select_related('spu')
        # 这里可以添加分页和序列化
        return Response({'count': skus.count()})


class AttributeViewSet(BaseViewSet):
    """属性API ViewSet"""
    queryset = Attribute.objects.filter(is_active=True).order_by('name')
    serializer_class = AttributeSerializer
    search_fields = ['name', 'code']
    filterset_fields = ['type', 'is_required', 'is_filterable']
    ordering_fields = ['name', 'created_at']
    ordering = ['name']

    def get_queryset(self):
        """优化查询，预加载属性值"""
        queryset = super().get_queryset()
        
        if self.action in ['list', 'retrieve']:
            queryset = queryset.prefetch_related('values')
        
        return queryset

    @action(detail=True, methods=['get'])
    def values(self, request, pk=None):
        """获取属性的所有值"""
        attribute = self.get_object()
        values = attribute.values.filter(is_active=True).order_by('display_name')
        
        # 简单的值列表返回
        value_list = [{'id': v.id, 'value': v.value, 'display_name': v.display_name} 
                     for v in values]
        
        return Response(value_list)


class SPUViewSet(BaseViewSet):
    """SPU API ViewSet"""
    queryset = SPU.objects.filter(is_active=True).select_related('category', 'brand')
    serializer_class = SPUSerializer
    search_fields = ['name', 'code', 'description']
    filterset_fields = ['category', 'brand', 'status']
    ordering_fields = ['name', 'created_at']
    ordering = ['-created_at']

    def get_queryset(self):
        """优化查询"""
        queryset = super().get_queryset()
        
        if self.action in ['list']:
            # 列表页面只需要基本信息
            queryset = queryset.select_related('category', 'brand')
        elif self.action == 'retrieve':
            # 详情页面需要更多关联数据
            queryset = queryset.prefetch_related(
                'skus', 'attributes', 'pricing_rules'
            )
        
        return queryset

    @action(detail=True, methods=['get'])
    def skus(self, request, pk=None):
        """获取SPU下的所有SKU"""
        spu = self.get_object()
        skus = spu.skus.filter(status='active').select_related('brand')
        
        # 使用SKU序列化器
        from products.serializers import SKUListSerializer
        serializer = SKUListSerializer(skus, many=True)
        return Response(serializer.data)


class ProductViewSet(BaseViewSet):
    """产品(SKU) API ViewSet"""
    serializer_class = SKUListSerializer
    search_fields = ['name', 'code', 'spu__name']
    filterset_fields = ['brand', 'spu__category', 'status']
    ordering_fields = ['name', 'price', 'created_at']
    ordering = ['-created_at']

    def get_queryset(self):
        """动态查询集"""
        queryset = SKU.objects.filter(status='active')
        
        if self.action == 'list':
            queryset = queryset.select_related('spu', 'brand', 'spu__category')
        elif self.action == 'retrieve':
            queryset = queryset.select_related('spu', 'brand', 'spu__category').prefetch_related(
                'sku_attribute_values__attribute',
                'sku_attribute_values__attribute_value',
                'images'
            )
        
        return queryset

    def get_serializer_class(self):
        """根据action选择序列化器"""
        if self.action == 'retrieve':
            return SKUDetailSerializer
        return SKUListSerializer

    @action(detail=False, methods=['get'])
    def search(self, request):
        """高级搜索"""
        query = request.GET.get('q', '')
        category_id = request.GET.get('category')
        brand_id = request.GET.get('brand')
        min_price = request.GET.get('min_price')
        max_price = request.GET.get('max_price')

        queryset = self.get_queryset()

        # 文本搜索
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query) |
                Q(code__icontains=query) |
                Q(spu__name__icontains=query)
            )

        # 分类筛选
        if category_id:
            queryset = queryset.filter(spu__category_id=category_id)

        # 品牌筛选
        if brand_id:
            queryset = queryset.filter(brand_id=brand_id)

        # 价格范围筛选
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        if max_price:
            queryset = queryset.filter(price__lte=max_price)

        # 分页
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class FilterViewSet(BaseViewSet):
    """筛选器API ViewSet"""
    
    @action(detail=False, methods=['get'])
    def options(self, request):
        """获取筛选选项"""
        try:
            # 获取所有活跃的分类
            categories = Category.objects.filter(is_active=True).order_by('name')
            category_data = [{'id': c.id, 'name': c.name} for c in categories]

            # 获取所有活跃的品牌
            brands = Brand.objects.filter(is_active=True).order_by('name')
            brand_data = [{'id': b.id, 'name': b.name} for b in brands]

            # 获取价格范围
            from django.db import models
            price_range = SKU.objects.filter(status='active').aggregate(
                min_price=models.Min('price'),
                max_price=models.Max('price')
            )

            return Response({
                'categories': category_data,
                'brands': brand_data,
                'price_range': price_range
            })

        except Exception as e:
            logger.error(f"获取筛选选项失败: {e}")
            return Response({'error': '获取筛选选项失败'}, status=500)
