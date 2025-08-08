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

                # 🔧 修复：先保存当前的纠正数据到审核记录
                review.user_suggestions = corrected_data
                review.save()

                # 解析纠正后的数据
                parsed_data = self._parse_corrected_data(corrected_data, review)

                # 创建或更新SPU
                spu_result = self._create_or_update_spu(parsed_data, user)

                # 🔧 修复：为每个价位级别创建独立的SKU
                sku_results = self._create_skus_for_all_tiers(parsed_data, spu_result['spu_object'], user)

                # 更新审核状态
                review.row_data.status = 'imported'
                # 创建可序列化的final_mapping（转换所有UUID为字符串）
                serializable_parsed_data = self._make_serializable(parsed_data)
                review.row_data.final_mapping = serializable_parsed_data
                review.row_data.save()

                # 记录存储结果 - 🔧 修复：支持多个SKU
                storage_result = {
                    'success': True,
                    'review_id': review_id,
                    'spu_result': self._make_serializable(spu_result),
                    'sku_results': [self._make_serializable(result) for result in sku_results],
                    'spu_id': spu_result['spu']['id'],
                    'sku_ids': [result['sku']['id'] for result in sku_results],
                    'spu_created': spu_result['created'],
                    'skus_created': len([r for r in sku_results if r['created']]),
                    'total_skus': len(sku_results),
                    'stored_at': timezone.now().isoformat(),
                    'stored_by': user.username,
                    # 🔧 向后兼容：保留原有字段
                    'sku_result': self._make_serializable(sku_results[0]) if sku_results else None,
                    'sku_id': sku_results[0]['sku']['id'] if sku_results else None,
                    'sku_created': sku_results[0]['created'] if sku_results else False
                }
                
                # 更新行数据的最终映射和导入产品ID
                review.row_data.imported_product_id = sku_results[0]['sku']['id'] if sku_results else None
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
            # 🔧 修复：使用正确的字段名映射并确保所有值都是字符串
            # 注意：AI分析中"产品名称"对应"产品描述"字段

            # 🔧 添加字符串转换函数，确保所有值都是字符串
            def safe_str(value, default=''):
                """安全地将值转换为字符串"""
                if value is None:
                    return default
                if isinstance(value, (dict, list)):
                    logger.warning(f"发现对象类型的值: {type(value)} - {value}")
                    return str(value) if value else default
                return str(value)

            parsed = {
                'spu': {
                    'name': safe_str(corrected_data.get('产品名称') or
                                   ai_analysis.get('产品描述') or  # 🔧 修复：AI中是"产品描述"
                                   original_data.get('Description'), '未知产品'),
                    # 🔧 修复：SPU编码基于系列，格式：{系列}-{类型}
                    'code': self._generate_spu_code_by_series(corrected_data, ai_analysis),
                    'brand_name': safe_str(corrected_data.get('产品系列') or
                                         ai_analysis.get('系列'), '未分类'),  # 🔧 用户输入：产品系列，AI：系列
                    'category_name': safe_str(corrected_data.get('类型代码') or
                                             ai_analysis.get('类型代码'), '未分类'),
                    'description': safe_str(corrected_data.get('产品名称') or  # 用户输入的产品名称作为描述
                                          ai_analysis.get('产品描述') or
                                          original_data.get('Description'), '无描述'),
                    'specifications': {
                        'series': safe_str(corrected_data.get('产品系列') or ai_analysis.get('系列', '')),
                        'type_code': safe_str(corrected_data.get('类型代码') or ai_analysis.get('类型代码', '')),
                        'original_code': safe_str(original_data.get('code', '')),  # 🔧 修复：原始数据中是"code"
                        'ai_confidence': ai_analysis_raw.get('confidence_score', 0.95),  # 🔧 修复：从原始AI数据获取置信度
                        'source': 'enhanced_review_system',
                        'review_id': review.id
                    }
                },
                'sku': {
                    'name': safe_str(corrected_data.get('产品名称') or
                                   ai_analysis.get('产品描述') or  # 🔧 修复：AI中是"产品描述"
                                   original_data.get('Description'), '未知产品'),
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

        # 🔧 使用safe_str确保所有属性值都是字符串
        def safe_str(value, default=''):
            """安全地将值转换为字符串"""
            if value is None:
                return default
            if isinstance(value, (dict, list)):
                logger.warning(f"属性中发现对象类型的值: {type(value)} - {value}")
                return str(value) if value else default
            return str(value)

        # 开门方向
        door_direction = safe_str(corrected_data.get('开门方向') or
                                ai_analysis.get('开门方向') or
                                original_data.get('开门方向', ''))
        if door_direction:
            attributes['door_direction'] = door_direction

        # 备注信息
        remarks = safe_str(corrected_data.get('备注') or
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

            # 🔧 修复：生成SKU编码（原始导入编码+价位级别）
            pricing = sku_data.get('pricing', {})

            # 获取原始导入的产品编码
            original_code = parsed_data['spu']['specifications']['original_code']

            # 🔧 关键修复：如果有多个价位，创建多个SKU
            # 这里先处理第一个有效价位，其他价位在后续处理
            primary_tier = self._get_first_valid_tier(pricing)

            # SKU编码格式：{原始导入编码}-{价位级别}
            sku_code = f"{original_code}-{primary_tier}"
            logger.debug(f"生成SKU编码: {sku_code} (原始编码: {original_code}, 价位: {primary_tier})")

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

            # 🔧 修复：设置SKU的属性值，包括用户纠正的所有数据
            self._set_sku_attributes_comprehensive(sku, parsed_data)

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
        """设置SKU的属性值（使用关系表存储）- 🔧 修复：使用中文字段名确保所见即所得"""
        try:
            from products.models import Attribute, AttributeValue, SKUAttributeValue

            # 🔧 修复：使用中文字段名，确保与审核页面展示一致
            dimension_attrs = {
                '宽度': dimensions.get('width'),
                '高度': dimensions.get('height'),
                '深度': dimensions.get('depth')
            }

            for attr_name, value in dimension_attrs.items():
                if value:
                    self._create_sku_attribute_value(sku, attr_name, str(value))

            # 🔧 修复：使用中文字段名设置其他属性
            if attributes.get('door_direction'):
                self._create_sku_attribute_value(sku, '开门方向', attributes['door_direction'])

            if attributes.get('remarks'):
                self._create_sku_attribute_value(sku, '备注', attributes['remarks'])

        except Exception as e:
            logger.warning(f"设置SKU属性失败: {e}")
            # 不抛出异常，允许SKU创建成功，属性可以后续手动设置

    def _set_sku_attributes_comprehensive(self, sku: SKU, parsed_data: Dict[str, Any]):
        """综合设置SKU属性值 - 🔧 确保所见即所得，处理所有用户纠正的数据"""
        try:
            from products.models import Attribute, AttributeValue, SKUAttributeValue

            # 获取各部分数据
            dimensions = parsed_data.get('sku', {}).get('dimensions', {})
            attributes = parsed_data.get('sku', {}).get('attributes', {})
            metadata = parsed_data.get('metadata', {})

            # 🔧 关键修复：直接从用户纠正的字段中获取数据，确保所见即所得
            corrected_fields = metadata.get('corrected_fields', [])
            logger.info(f"🔧 用户纠正的字段: {corrected_fields}")

            # 🔧 修复：从原始纠正数据中获取用户输入的值
            # 这些数据在 _parse_corrected_data 方法中被处理，我们需要从原始输入中获取
            review_id = metadata.get('review_id')
            if review_id:
                # 从审核记录中获取用户的原始纠正数据
                from products.models import ReviewQueue
                try:
                    review = ReviewQueue.objects.get(id=review_id)
                    user_corrections = review.user_suggestions or {}
                    logger.info(f"🔧 用户原始纠正数据: {user_corrections}")

                    # 🔧 关键修复：使用用户纠正的数据，而不是解析后的数据
                    all_attributes = {}

                    # 处理所有用户纠正的字段
                    for field_name in corrected_fields:
                        if field_name in user_corrections:
                            value = user_corrections[field_name]
                            # 跳过基本字段（这些存储在SKU基本信息中）
                            if field_name not in ['产品名称', '产品编码']:
                                all_attributes[field_name] = str(value)
                                logger.info(f"✅ 用户纠正字段: {field_name} = {value}")

                    # 补充其他属性（如果用户没有纠正但有值的）
                    if not all_attributes.get('开门方向') and attributes.get('door_direction'):
                        all_attributes['开门方向'] = attributes['door_direction']
                    if not all_attributes.get('备注') and attributes.get('remarks'):
                        all_attributes['备注'] = attributes['remarks']

                    # SPU相关属性
                    spu_data = parsed_data.get('spu', {})
                    if not all_attributes.get('产品系列') and spu_data.get('specifications', {}).get('series'):
                        all_attributes['产品系列'] = spu_data['specifications']['series']
                    if not all_attributes.get('类型代码') and spu_data.get('specifications', {}).get('type_code'):
                        all_attributes['类型代码'] = spu_data['specifications']['type_code']

                except ReviewQueue.DoesNotExist:
                    logger.warning(f"审核记录 {review_id} 不存在，使用解析后的数据")
                    all_attributes = self._fallback_attribute_extraction(dimensions, attributes, parsed_data)
            else:
                logger.warning("没有审核ID，使用解析后的数据")
                all_attributes = self._fallback_attribute_extraction(dimensions, attributes, parsed_data)

            # 创建所有属性
            for attr_name, attr_value in all_attributes.items():
                if attr_value:  # 只保存有值的属性
                    self._create_sku_attribute_value(sku, attr_name, str(attr_value))
                    logger.info(f"✅ 创建SKU属性: {attr_name} = {attr_value}")

        except Exception as e:
            logger.error(f"综合设置SKU属性失败: {e}")
            import traceback
            logger.error(f"详细错误: {traceback.format_exc()}")
            # 不抛出异常，允许SKU创建成功

    def _fallback_attribute_extraction(self, dimensions: Dict, attributes: Dict, parsed_data: Dict) -> Dict[str, str]:
        """降级属性提取方法"""
        all_attributes = {}

        # 尺寸属性
        if dimensions.get('width'):
            all_attributes['宽度'] = str(dimensions['width'])
        if dimensions.get('height'):
            all_attributes['高度'] = str(dimensions['height'])
        if dimensions.get('depth'):
            all_attributes['深度'] = str(dimensions['depth'])

        # 其他属性
        if attributes.get('door_direction'):
            all_attributes['开门方向'] = attributes['door_direction']
        if attributes.get('remarks'):
            all_attributes['备注'] = attributes['remarks']

        # SPU相关属性
        spu_data = parsed_data.get('spu', {})
        if spu_data.get('specifications', {}).get('series'):
            all_attributes['产品系列'] = spu_data['specifications']['series']
        if spu_data.get('specifications', {}).get('type_code'):
            all_attributes['类型代码'] = spu_data['specifications']['type_code']

        return all_attributes

    def _create_sku_attribute_value(self, sku: SKU, attribute_name: str, value: str):
        """创建SKU属性值 - 🔧 修复：正确处理属性类型和属性值"""
        try:
            from products.models import Attribute, AttributeValue, SKUAttributeValue

            # 🔧 修复：根据属性名称确定正确的属性类型和单位
            attribute_config = self._get_attribute_config(attribute_name)

            # 🔧 修复：获取或创建属性，并确保类型正确
            attribute, created = Attribute.objects.get_or_create(
                code=attribute_name,  # 使用中文名称作为代码
                defaults={
                    'name': attribute_name,  # 使用中文名称
                    'type': attribute_config['type'],
                    'unit': attribute_config['unit'],
                    'is_required': False,
                    'is_active': True
                }
            )

            # 🔧 修复：如果属性已存在但类型不正确，更新类型
            if not created and (attribute.type != attribute_config['type'] or attribute.unit != attribute_config['unit']):
                attribute.type = attribute_config['type']
                attribute.unit = attribute_config['unit']
                attribute.save()
                logger.info(f"✅ 更新属性类型: {attribute_name} -> {attribute_config['type']}")

            # 🔧 修复：不删除现有属性值，每个审核记录都应该有独立的SKU
            # 由于现在每个审核记录都有唯一的SKU编码，不需要删除现有属性值
            # SKUAttributeValue.objects.filter(sku=sku, attribute=attribute).delete()

            # 🔧 修复：根据属性类型处理值
            processed_value = self._process_attribute_value(attribute_name, value, attribute_config)

            # 尝试创建或获取标准属性值
            attribute_value = None
            if attribute_config['create_standard_value']:
                attribute_value = self._get_or_create_attribute_value(attribute, processed_value)

            # 创建SKU属性值关联
            if attribute_value:
                # 使用标准属性值
                SKUAttributeValue.objects.create(
                    sku=sku,
                    attribute=attribute,
                    attribute_value=attribute_value,
                    custom_value=''
                )
            else:
                # 使用自定义值
                SKUAttributeValue.objects.create(
                    sku=sku,
                    attribute=attribute,
                    attribute_value=None,
                    custom_value=processed_value
                )

        except Exception as e:
            logger.warning(f"创建SKU属性值失败 {attribute_name}={value}: {e}")
            import traceback
            logger.warning(f"详细错误: {traceback.format_exc()}")

    def _get_attribute_config(self, attribute_name: str) -> Dict[str, Any]:
        """获取属性配置 - 🔧 根据属性名称确定类型、单位等"""
        # 属性配置映射
        attribute_configs = {
            # 尺寸属性 - 数字类型，带单位
            '宽度': {
                'type': 'number',
                'unit': 'cm',
                'create_standard_value': False,  # 尺寸通常是自定义值
                'validation': 'positive_number'
            },
            '高度': {
                'type': 'number',
                'unit': 'cm',
                'create_standard_value': False,
                'validation': 'positive_number'
            },
            '深度': {
                'type': 'number',
                'unit': 'cm',
                'create_standard_value': False,
                'validation': 'positive_number'
            },

            # 选择性属性 - 单选类型
            '开门方向': {
                'type': 'select',
                'unit': '',
                'create_standard_value': True,  # 创建标准选项
                'standard_values': ['L', 'R', 'L/R', '左开', '右开', '左右开']
            },
            '类型代码': {
                'type': 'select',
                'unit': '',
                'create_standard_value': True,
                'standard_values': ['H', 'B', 'W', 'T', 'D']  # 常见类型代码
            },

            # 文本属性
            '产品系列': {
                'type': 'select',
                'unit': '',
                'create_standard_value': True,
                'standard_values': ['塔洛斯', 'NOVO', 'CLASSIC', 'MODERN']
            },
            '备注': {
                'type': 'text',
                'unit': '',
                'create_standard_value': False,
                'validation': 'text'
            }
        }

        # 返回配置，如果没有找到则使用默认配置
        return attribute_configs.get(attribute_name, {
            'type': 'text',
            'unit': '',
            'create_standard_value': False,
            'validation': 'text'
        })

    def _process_attribute_value(self, attribute_name: str, value: str, config: Dict[str, Any]) -> str:
        """处理属性值 - 🔧 根据属性类型进行格式化和验证"""
        try:
            if config['type'] == 'number':
                # 数字类型：提取数字部分
                import re
                # 提取数字（支持小数）
                number_match = re.search(r'(\d+\.?\d*)', str(value))
                if number_match:
                    number_value = float(number_match.group(1))
                    # 对于尺寸，通常是整数
                    if attribute_name in ['宽度', '高度', '深度']:
                        return str(int(number_value))
                    return str(number_value)
                return '0'

            elif config['type'] == 'select':
                # 选择类型：标准化值
                value_str = str(value).strip()

                # 开门方向的特殊处理
                if attribute_name == '开门方向':
                    direction_mapping = {
                        'L': 'L', 'R': 'R', 'L/R': 'L/R',
                        '左': 'L', '右': 'R', '左右': 'L/R',
                        '左开': 'L', '右开': 'R', '左右开': 'L/R'
                    }
                    return direction_mapping.get(value_str, value_str)

                return value_str

            else:
                # 文本类型：直接返回
                return str(value).strip()

        except Exception as e:
            logger.warning(f"处理属性值失败 {attribute_name}={value}: {e}")
            return str(value)

    def _get_or_create_attribute_value(self, attribute: 'Attribute', value: str) -> 'AttributeValue':
        """获取或创建标准属性值"""
        try:
            from products.models import AttributeValue

            # 尝试获取现有的属性值
            try:
                return AttributeValue.objects.get(
                    attribute=attribute,
                    value=value,
                    is_active=True
                )
            except AttributeValue.DoesNotExist:
                # 创建新的属性值
                return AttributeValue.objects.create(
                    attribute=attribute,
                    value=value,
                    display_name=value,
                    is_active=True,
                    order=0
                )

        except Exception as e:
            logger.warning(f"创建属性值失败 {attribute.name}={value}: {e}")
            return None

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

    def _generate_spu_code_by_series(self, corrected_data: Dict[str, Any], ai_analysis: Dict[str, Any]) -> str:
        """生成SPU编码 - 🔧 基于系列而不是具体产品编码"""
        try:
            # 获取系列和类型信息
            series = corrected_data.get('产品系列') or ai_analysis.get('系列', '')
            type_code = corrected_data.get('类型代码') or ai_analysis.get('类型代码', '')

            # 系列名称映射（中文转英文简码）
            series_mapping = {
                '塔洛斯': 'TALOS',
                'NOVO': 'NOVO',
                'CLASSIC': 'CLASSIC',
                'MODERN': 'MODERN',
                '经典': 'CLASSIC',
                '现代': 'MODERN'
            }

            # 类型代码映射（扩展描述）
            type_mapping = {
                'H': 'TALL',      # 高柜
                'B': 'BASE',      # 地柜
                'W': 'WALL',      # 吊柜
                'T': 'TABLE',     # 台面
                'D': 'DRAWER',    # 抽屉
                'HF': 'TALL-FRIDGE'  # 内置冰箱高柜
            }

            # 生成系列编码
            series_code = series_mapping.get(series, series.upper() if series else 'UNKNOWN')
            type_desc = type_mapping.get(type_code, type_code if type_code else 'UNKNOWN')

            # SPU编码格式：{系列}-{类型}
            spu_code = f"{series_code}-{type_desc}"

            logger.info(f"🏷️ 生成SPU编码: {spu_code} (系列: {series}, 类型: {type_code})")
            return spu_code

        except Exception as e:
            logger.warning(f"SPU编码生成失败: {e}")
            # 降级方案：使用原始编码的前缀
            original_code = ai_analysis.get('产品编码', '')
            if original_code:
                # 提取前缀（如 T-H30A-20456-L/R -> T-H）
                parts = original_code.split('-')
                if len(parts) >= 2:
                    return f"{parts[0]}-{parts[1]}-SERIES"
            return f"AUTO-SERIES-{hash(str(corrected_data)) % 10000}"

    def _get_first_valid_tier(self, pricing: Dict[str, float]) -> str:
        """获取第一个有效价位级别 - 🔧 用于生成主SKU"""
        try:
            # 价位级别优先级（从高到低）
            tier_priority = ['tier_2', 'tier_3', 'tier_4', 'tier_5']

            # 找到第一个有效价格的级别
            for tier in tier_priority:
                if pricing.get(tier, 0) > 0:
                    # 转换为罗马数字格式
                    tier_roman = self._convert_tier_to_roman(tier)
                    logger.info(f"💰 确定主要价位: {tier_roman} (价格: {pricing[tier]})")
                    return tier_roman

            # 如果没有找到有效价格，使用默认
            logger.warning("没有找到有效价格，使用默认价位 Ⅱ")
            return "Ⅱ"

        except Exception as e:
            logger.warning(f"价位级别确定失败: {e}")
            return "Ⅱ"

    def _convert_tier_to_roman(self, tier: str) -> str:
        """将tier转换为罗马数字"""
        tier_mapping = {
            'tier_2': 'Ⅱ',
            'tier_3': 'Ⅲ',
            'tier_4': 'Ⅳ',
            'tier_5': 'Ⅴ'
        }
        return tier_mapping.get(tier, 'Ⅱ')

    def _get_all_valid_tiers(self, pricing: Dict[str, float]) -> List[str]:
        """获取所有有效价位级别 - 🔧 用于创建多个SKU"""
        valid_tiers = []
        tier_priority = ['tier_2', 'tier_3', 'tier_4', 'tier_5']

        for tier in tier_priority:
            if pricing.get(tier, 0) > 0:
                tier_roman = self._convert_tier_to_roman(tier)
                valid_tiers.append(tier_roman)

        return valid_tiers if valid_tiers else ['Ⅱ']  # 默认返回Ⅱ

    def _create_skus_for_all_tiers(self, parsed_data: Dict[str, Any], spu: SPU, user: User) -> List[Dict[str, Any]]:
        """为所有价位级别创建SKU - 🔧 实现多SKU创建"""
        try:
            sku_data = parsed_data['sku']
            pricing = sku_data.get('pricing', {})
            original_code = parsed_data['spu']['specifications']['original_code']

            # 获取所有有效价位级别
            valid_tiers = self._get_all_valid_tiers(pricing)
            sku_results = []

            logger.info(f"🔧 为产品 {original_code} 创建 {len(valid_tiers)} 个SKU: {valid_tiers}")

            for tier in valid_tiers:
                # 为每个价位级别创建独立的SKU
                tier_sku_data = sku_data.copy()

                # 设置该价位的价格
                tier_price = self._get_tier_price(pricing, tier)
                tier_sku_data['pricing'] = {self._roman_to_tier(tier): tier_price}

                # 生成SKU编码
                sku_code = f"{original_code}-{tier}"

                # 创建SKU
                sku_result = self._create_single_sku(tier_sku_data, sku_code, spu, user, parsed_data)
                sku_results.append(sku_result)

                logger.info(f"✅ 创建SKU: {sku_code} (价位: {tier}, 价格: {tier_price})")

            return sku_results

        except Exception as e:
            logger.error(f"创建多SKU失败: {e}")
            # 降级：创建单个SKU
            return [self._create_or_update_sku(parsed_data, spu, user)]

    def _get_tier_price(self, pricing: Dict[str, float], tier_roman: str) -> float:
        """根据罗马数字获取价位价格"""
        tier_key = self._roman_to_tier(tier_roman)
        return pricing.get(tier_key, 0.0)

    def _roman_to_tier(self, roman: str) -> str:
        """罗马数字转tier键"""
        roman_mapping = {
            'Ⅱ': 'tier_2',
            'Ⅲ': 'tier_3',
            'Ⅳ': 'tier_4',
            'Ⅴ': 'tier_5'
        }
        return roman_mapping.get(roman, 'tier_2')

    def _create_single_sku(self, sku_data: Dict[str, Any], sku_code: str, spu: SPU, user: User, parsed_data: Dict[str, Any]) -> Dict[str, Any]:
        """创建单个SKU - 🔧 从原有方法提取的核心逻辑"""
        try:
            from products.models import SKU

            # 从attributes中提取备注信息
            attributes = sku_data.get('attributes', {})
            remarks = attributes.get('remarks', '')

            # 计算价格（取第一个有效价格）
            pricing = sku_data.get('pricing', {})
            price = next((v for v in pricing.values() if v > 0), 0.0)

            # 🔧 修复：创建或更新SKU，包含brand字段
            sku, created = SKU.objects.get_or_create(
                code=sku_code,
                spu=spu,
                defaults={
                    'name': sku_data['name'],
                    'price': price,
                    'remarks': remarks,
                    'status': 'active',
                    'brand': spu.brand,  # 🔧 修复：设置brand字段
                    'created_by': user
                }
            )

            if not created:
                # 更新现有SKU
                sku.name = sku_data['name']
                sku.price = price
                sku.remarks = remarks
                sku.save()

            # 🔧 修复：设置SKU的属性值，包括用户纠正的所有数据
            self._set_sku_attributes_comprehensive(sku, parsed_data)

            return {
                'sku': self._serialize_sku(sku),
                'created': created,
                'message': f"SKU {'创建' if created else '更新'}成功: {sku_code}"
            }

        except Exception as e:
            logger.error(f"创建单个SKU失败 {sku_code}: {e}")
            raise Exception(f"SKU创建失败: {str(e)}")
