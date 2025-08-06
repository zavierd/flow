"""
产品数据存储服务

将审核通过的数据格式化并存储到SPU/SKU数据库
创建日期：2025-01-08
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.models import User
from decimal import Decimal

from products.models import (
    SPU, SKU, Category, Brand, Attribute, AttributeValue,
    ReviewQueue, ImportRowData, ProductImage
)

logger = logging.getLogger(__name__)


class ProductDataStorageService:
    """产品数据存储服务类"""
    
    def __init__(self):
        self.logger = logger
    
    def store_reviewed_product(self, 
                             review_id: int,
                             corrected_data: Dict[str, Any],
                             user: User) -> Dict[str, Any]:
        """
        存储审核通过的产品数据
        
        Args:
            review_id: 审核ID
            corrected_data: 纠正后的数据
            user: 审核用户
            
        Returns:
            存储结果
        """
        try:
            with transaction.atomic():
                # 获取审核记录
                review = ReviewQueue.objects.select_related(
                    'row_data', 'row_data__task'
                ).get(id=review_id)
                
                # 解析纠正后的数据
                parsed_data = self._parse_corrected_data(corrected_data, review)
                
                # 创建或更新SPU
                spu_result = self._create_or_update_spu(parsed_data, user)
                
                # 创建或更新SKU
                sku_result = self._create_or_update_sku(parsed_data, spu_result['spu_object'], user)
                
                # 更新审核状态
                review.row_data.status = 'imported'
                # 创建可序列化的final_mapping（转换所有UUID为字符串）
                serializable_parsed_data = self._make_serializable(parsed_data)
                review.row_data.final_mapping = serializable_parsed_data
                review.row_data.save()
                
                # 记录存储结果 - 确保所有数据都可JSON序列化
                storage_result = {
                    'success': True,
                    'review_id': review_id,
                    'spu_result': self._make_serializable(spu_result),  # 序列化SPU结果
                    'sku_result': self._make_serializable(sku_result),  # 序列化SKU结果
                    'spu_id': spu_result['spu']['id'],  # 现在是字典，使用字符串键
                    'sku_id': sku_result['sku']['id'],  # 现在是字典，使用字符串键
                    'spu_created': spu_result['created'],
                    'sku_created': sku_result['created'],
                    'stored_at': timezone.now().isoformat(),
                    'stored_by': user.username
                }
                
                # 更新行数据的最终映射和导入产品ID
                review.row_data.imported_product_id = sku_result['sku']['id']  # 现在是字典
                # 使用可序列化的数据
                review.row_data.final_data = serializable_parsed_data
                review.row_data.save()
                
                logger.info(f"产品数据存储成功: 审核ID {review_id}, SPU ID {spu_result['spu']['id']}, SKU ID {sku_result['sku']['id']}")
                logger.info(f"SPU: {spu_result['spu']['name']} ({'新建' if spu_result['created'] else '更新'})")
                logger.info(f"SKU: {sku_result['sku']['name']} ({'新建' if sku_result['created'] else '更新'})")
                
                return storage_result
                
        except Exception as e:
            import traceback
            error_details = traceback.format_exc()
            logger.error(f"产品数据存储失败: {e}")
            logger.error(f"详细错误信息: {error_details}")
            
            # 将错误信息打印到控制台，便于调试
            print(f"🚨 ProductDataStorageService 存储失败:")
            print(f"   错误: {e}")
            print(f"   详细信息: {error_details}")
            print(f"   审核ID: {review_id}")
            
            # 同时写入错误日志文件
            try:
                with open('/Users/zavier/Desktop/Flow/storage_error.log', 'a', encoding='utf-8') as f:
                    f.write(f"\n=== 存储错误 {review_id} ===\n")
                    f.write(f"时间: {datetime.now()}\n")
                    f.write(f"错误: {e}\n")
                    f.write(f"详细信息: {error_details}\n")
                    f.write("=" * 50 + "\n")
            except:
                pass
            
            return {
                'success': False,
                'error': str(e),
                'error_details': error_details,
                'review_id': review_id,
                'step_failed': 'storage_process'
            }
    
    def _parse_corrected_data(self, corrected_data: Dict[str, Any], review: ReviewQueue) -> Dict[str, Any]:
        """解析纠正后的数据"""
        try:
            # 获取原始数据和AI分析结果
            original_data = review.row_data.raw_data or {}

            # 🔧 修复：从正确的路径获取AI分析结果
            ai_analysis_raw = review.row_data.ai_analysis or {}
            ai_analysis_result = ai_analysis_raw.get('ai_analysis_result', {})
            ai_analysis = ai_analysis_result.get('_ai_analysis_result', {})

            # 添加调试日志
            logger.info(f"🔧 解析纠正数据 - 审核ID: {review.id}")
            logger.info(f"📦 纠正数据: {corrected_data}")
            logger.info(f"🤖 AI分析结果: {ai_analysis}")
            logger.info(f"📄 原始数据: {original_data}")
            logger.info(f"🔍 AI分析原始数据: {ai_analysis_raw}")
            logger.info(f"🎯 AI分析结果路径: {ai_analysis_result}")
            
            # 合并数据：优先使用纠正数据，其次AI分析，最后原始数据
            # 🔧 修复：使用正确的字段名映射
            # 注意：AI分析中"产品名称"对应"产品描述"字段
            parsed = {
                'spu': {
                    'name': (corrected_data.get('产品名称') or
                            ai_analysis.get('产品描述') or  # 🔧 修复：AI中是"产品描述"
                            original_data.get('Description') or  # 🔧 修复：原始数据中是"Description"
                            '未知产品'),
                    'code': (corrected_data.get('产品编码') or
                            ai_analysis.get('产品编码') or
                            original_data.get('code') or  # 🔧 修复：原始数据中是"code"
                            f'AUTO_{review.id}'),
                    'brand_name': (corrected_data.get('产品系列') or
                                  ai_analysis.get('系列') or  # 🔧 修复：AI中是"系列"
                                  '未分类'),
                    'category_name': (corrected_data.get('类型代码') or
                                     ai_analysis.get('类型代码') or
                                     '未分类'),
                    'description': (corrected_data.get('产品名称') or  # 用户输入的产品名称作为描述
                                   ai_analysis.get('产品描述') or
                                   original_data.get('Description') or
                                   '无描述'),
                    'specifications': {
                        'series': corrected_data.get('产品系列') or ai_analysis.get('系列', ''),
                        'type_code': corrected_data.get('类型代码') or ai_analysis.get('类型代码', ''),
                        'original_code': original_data.get('code', ''),  # 🔧 修复：原始数据中是"code"
                        'ai_confidence': ai_analysis_raw.get('confidence_score', 0.95),  # 🔧 修复：从原始AI数据获取置信度
                        'source': 'enhanced_review_system',
                        'review_id': review.id
                    }
                },
                'sku': {
                    'name': (corrected_data.get('产品名称') or
                            ai_analysis.get('产品描述') or  # 🔧 修复：AI中是"产品描述"
                            original_data.get('Description') or  # 🔧 修复：原始数据中是"Description"
                            '未知产品'),
                    'dimensions': self._parse_dimensions(corrected_data, ai_analysis, original_data),
                    'attributes': self._parse_attributes(corrected_data, ai_analysis, original_data),
                    'pricing': self._parse_pricing(corrected_data, ai_analysis, original_data)
                },
                'metadata': {
                    'import_task_id': str(review.row_data.task.id),  # 转换UUID为字符串
                    'review_id': str(review.id),  # 转换UUID为字符串
                    'corrected_fields': list(corrected_data.keys()),
                    'correction_count': len(corrected_data),
                    'reviewer': review.assigned_to.username if review.assigned_to else 'system',
                    'review_time': timezone.now().isoformat()
                }
            }
            
            return parsed
            
        except Exception as e:
            logger.error(f"解析纠正数据失败: {e}")
            raise
    
    def _parse_dimensions(self, corrected_data: Dict, ai_analysis: Dict, original_data: Dict) -> Dict[str, Any]:
        """解析尺寸信息"""
        dimensions = {
            'width': 0,
            'height': 0,
            'depth': 0,
            'unit': 'cm'
        }
        
        # 尝试从各个数据源解析尺寸
        for source in [corrected_data, ai_analysis, original_data]:
            if '宽度' in source:
                try:
                    dimensions['width'] = float(source['宽度'])
                except (ValueError, TypeError):
                    pass
            if '高度' in source:
                try:
                    dimensions['height'] = float(source['高度'])
                except (ValueError, TypeError):
                    pass
            if '深度' in source:
                try:
                    dimensions['depth'] = float(source['深度'])
                except (ValueError, TypeError):
                    pass
        
        return dimensions
    
    def _parse_attributes(self, corrected_data: Dict, ai_analysis: Dict, original_data: Dict) -> Dict[str, Any]:
        """解析属性信息"""
        attributes = {}
        
        # 开门方向
        door_direction = (corrected_data.get('开门方向') or 
                         ai_analysis.get('开门方向') or 
                         original_data.get('开门方向', ''))
        if door_direction:
            attributes['door_direction'] = door_direction
        
        # 备注信息
        remarks = (corrected_data.get('备注') or 
                  ai_analysis.get('备注') or 
                  original_data.get('备注', ''))
        if remarks:
            attributes['remarks'] = remarks
        
        return attributes
    
    def _parse_pricing(self, corrected_data: Dict, ai_analysis: Dict, original_data: Dict) -> Dict[str, Any]:
        """解析价格信息"""
        pricing = {
            'tier_2': 0,
            'tier_3': 0,
            'tier_4': 0,
            'tier_5': 0,
            'currency': 'CNY'
        }

        # 🔧 修复：解析原始数据中的罗马数字价格字段
        # 原始数据中的价格字段：Ⅱ, Ⅲ, Ⅳ, Ⅴ
        roman_to_tier = {
            'Ⅱ': 'tier_2',
            'Ⅲ': 'tier_3',
            'Ⅳ': 'tier_4',
            'Ⅴ': 'tier_5'
        }

        # 从原始数据解析价格
        for roman_num, tier in roman_to_tier.items():
            if roman_num in original_data:
                try:
                    price_str = str(original_data[roman_num]).replace(',', '').replace('/', '0')
                    if price_str and price_str != '0':
                        pricing[tier] = float(price_str)
                except (ValueError, TypeError):
                    pass

        # 尝试从其他数据源解析价格（如果有的话）
        for tier in ['tier_2', 'tier_3', 'tier_4', 'tier_5']:
            if pricing[tier] == 0:  # 如果还没有找到价格
                for source in [corrected_data, ai_analysis]:
                    price_key = f'{tier}_price'
                    if price_key in source:
                        try:
                            pricing[tier] = float(source[price_key])
                            break
                        except (ValueError, TypeError):
                            pass

        return pricing
    
    def _create_or_update_spu(self, parsed_data: Dict[str, Any], user: User) -> Dict[str, Any]:
        """创建或更新SPU"""
        try:
            spu_data = parsed_data['spu']
            logger.debug(f"创建SPU - 数据: {spu_data}")
            print(f"🔧 开始创建/更新SPU，数据: {spu_data}")
            
            # 获取或创建品牌
            brand = self._get_or_create_brand(spu_data['brand_name'])
            logger.debug(f"品牌: {brand}")
            print(f"🏷️ 品牌: {brand}")
            
            # 获取或创建分类
            category = self._get_or_create_category(spu_data['category_name'])
            logger.debug(f"分类: {category}")
            print(f"📂 分类: {category}")
            
            # 检查SPU是否已存在
            print(f"🔍 查找SPU，编码: {spu_data['code']}")
            spu, created = SPU.objects.get_or_create(
                code=spu_data['code'],
                defaults={
                    'name': spu_data['name'],
                    'brand': brand,
                    'category': category,
                    'description': spu_data['description'],
                    'specifications': spu_data['specifications'],
                    'is_active': True
                }
            )
            print(f"✅ SPU {'创建' if created else '找到'}: {spu}")
            
            if not created:
                # 更新现有SPU
                spu.name = spu_data['name']
                spu.brand = brand
                spu.category = category
                spu.description = spu_data['description']
                spu.specifications = spu_data['specifications']
                spu.save()
            
            logger.debug(f"SPU {'创建' if created else '更新'}成功: {spu.id}")
            return {
            'spu': {
                'id': str(spu.id),  # 转换UUID为字符串
                'name': spu.name,
                'code': spu.code,
                'brand_name': spu.brand.name if spu.brand else None,
                'category_name': spu.category.name if spu.category else None
            }, 
            'spu_object': spu,  # 同时返回实际的SPU对象
            'created': created
        }
            
        except Exception as e:
            logger.error(f"SPU创建失败: {e}")
            logger.error(f"SPU数据: {spu_data}")
            raise Exception(f"SPU创建失败: {str(e)}")
    
    def _create_or_update_sku(self, parsed_data: Dict[str, Any], spu: SPU, user: User) -> Dict[str, Any]:
        """创建或更新SKU"""
        try:
            sku_data = parsed_data['sku']
            logger.debug(f"创建SKU - 数据: {sku_data}")

            # 生成SKU编码（基于SPU编码和尺寸）
            dimensions = sku_data['dimensions']
            sku_code = f"{spu.code}-{dimensions['width']}x{dimensions['height']}x{dimensions['depth']}"
            logger.debug(f"生成SKU编码: {sku_code}")

            # 从attributes中提取备注信息
            attributes = sku_data.get('attributes', {})
            remarks = attributes.get('remarks', '')

            # 从pricing中提取价格信息
            pricing = sku_data.get('pricing', {})
            price = pricing.get('tier_2', 0)  # 使用tier_2作为默认价格
            logger.debug(f"价格信息: {price}")

            # 检查SKU是否已存在
            sku, created = SKU.objects.get_or_create(
                code=sku_code,
                spu=spu,
                defaults={
                    'name': sku_data['name'],
                    'brand': spu.brand,  # 使用SPU的品牌
                    'price': price,
                    'remarks': remarks,
                    'is_active': True
                }
            )

            if not created:
                # 更新现有SKU
                sku.name = sku_data['name']
                sku.price = price
                sku.remarks = remarks
                sku.save()

            # 设置SKU的属性值（使用关系表）
            self._set_sku_attributes(sku, dimensions, attributes)

            logger.debug(f"SKU {'创建' if created else '更新'}成功: {sku.id}")
            return {
            'sku': {
                'id': str(sku.id),  # 转换UUID为字符串
                'name': sku.name,
                'code': sku.code,
                'spu_id': str(sku.spu.id),
                'price': float(sku.price) if sku.price else 0.0
            }, 
            'created': created
        }
            
        except Exception as e:
            logger.error(f"SKU创建失败: {e}")
            logger.error(f"SKU数据: {sku_data}")
            logger.error(f"SPU: {spu}")
            raise Exception(f"SKU创建失败: {str(e)}")

    def _set_sku_attributes(self, sku: SKU, dimensions: Dict[str, Any], attributes: Dict[str, Any]):
        """设置SKU的属性值（使用关系表存储）"""
        try:
            from products.models import Attribute, AttributeValue, SKUAttributeValue

            # 设置尺寸属性
            dimension_attrs = {
                'width': dimensions.get('width'),
                'height': dimensions.get('height'),
                'depth': dimensions.get('depth')
            }

            for attr_name, value in dimension_attrs.items():
                if value:
                    self._create_sku_attribute_value(sku, attr_name, str(value))

            # 设置其他属性
            if attributes.get('door_direction'):
                self._create_sku_attribute_value(sku, 'door_direction', attributes['door_direction'])

        except Exception as e:
            logger.warning(f"设置SKU属性失败: {e}")
            # 不抛出异常，允许SKU创建成功，属性可以后续手动设置

    def _create_sku_attribute_value(self, sku: SKU, attribute_name: str, value: str):
        """创建SKU属性值"""
        try:
            from products.models import Attribute, AttributeValue, SKUAttributeValue

            # 获取或创建属性
            attribute, created = Attribute.objects.get_or_create(
                code=attribute_name,
                defaults={
                    'name': attribute_name,
                    'type': 'text',
                    'is_required': False,
                    'is_active': True
                }
            )

            # 删除现有的属性值（如果存在）
            SKUAttributeValue.objects.filter(sku=sku, attribute=attribute).delete()

            # 创建新的属性值
            SKUAttributeValue.objects.create(
                sku=sku,
                attribute=attribute,
                custom_value=value
            )

        except Exception as e:
            logger.warning(f"创建SKU属性值失败 {attribute_name}={value}: {e}")

    def _get_or_create_brand(self, brand_name: str) -> Brand:
        """获取或创建品牌"""
        if not brand_name:
            brand_name = '未分类'
        
        brand, created = Brand.objects.get_or_create(
            name=brand_name,
            defaults={
                'description': f'自动创建的品牌: {brand_name}',
                'is_active': True
            }
        )
        
        return brand
    
    def _get_or_create_category(self, category_name: str) -> Category:
        """获取或创建分类"""
        if not category_name:
            category_name = '未分类'
        
        category, created = Category.objects.get_or_create(
            name=category_name,
            defaults={
                'description': f'自动创建的分类: {category_name}',
                'is_active': True
            }
        )
        
        return category
    
    def _make_serializable(self, data):
        """递归转换数据中的所有UUID和Django模型对象为可序列化的格式"""
        import uuid
        from django.db import models
        
        if isinstance(data, dict):
            return {key: self._make_serializable(value) for key, value in data.items()}
        elif isinstance(data, list):
            return [self._make_serializable(item) for item in data]
        elif isinstance(data, uuid.UUID):
            return str(data)
        elif isinstance(data, models.Model):
            # Django模型对象转换为字典
            return {
                'id': str(data.id) if hasattr(data, 'id') else None,
                'name': str(data.name) if hasattr(data, 'name') else str(data),
                '__model__': data.__class__.__name__
            }
        else:
            return data
    
    def batch_store_products(self, 
                           review_ids: List[int],
                           user: User) -> Dict[str, Any]:
        """批量存储产品数据"""
        results = {
            'success_count': 0,
            'failed_count': 0,
            'success_items': [],
            'failed_items': [],
            'total_count': len(review_ids)
        }
        
        for review_id in review_ids:
            try:
                # 获取审核记录的纠正数据
                review = ReviewQueue.objects.get(id=review_id)
                corrected_data = review.user_suggestions or {}
                
                # 存储产品数据
                result = self.store_reviewed_product(review_id, corrected_data, user)
                
                if result['success']:
                    results['success_count'] += 1
                    results['success_items'].append(result)
                else:
                    results['failed_count'] += 1
                    results['failed_items'].append(result)
                    
            except Exception as e:
                logger.error(f"批量存储产品 {review_id} 失败: {e}")
                results['failed_count'] += 1
                results['failed_items'].append({
                    'review_id': review_id,
                    'error': str(e)
                })
        
        logger.info(f"批量存储完成: 成功 {results['success_count']}, 失败 {results['failed_count']}")
        
        return results
