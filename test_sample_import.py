#!/usr/bin/env python3
"""
测试样本册导入功能
"""

import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

def test_sample_import_service():
    """测试样本册导入服务"""
    print("🔍 测试样本册导入服务...")
    
    try:
        from products.services.ai_data_import_service_v3 import AIDataImportServiceV3
        from products.models import ImportTask
        from django.contrib.auth.models import User
        
        # 获取或创建测试用户
        user, created = User.objects.get_or_create(
            username='test_user',
            defaults={'email': 'test@example.com'}
        )
        
        # 创建导入任务
        task = AIDataImportServiceV3.create_import_task(
            name='test_sample_import',
            user=user,
            brand_code='royana'
        )
        print(f"  ✅ 创建导入任务成功: {task.id}")
        
        # 测试数据
        test_data = '''|Description|code|Ⅰ|Ⅱ|Ⅲ|Ⅳ|Ⅴ|Remarks|
|--|--|--|--|--|--|--|--|
|自弹单门墙柜<br>1 door wall unit<br>H. 1200 D. 350|<br>L-W30-120-L/R<br>L-W45-120-L/R<br>L-W50-120-L/R<br>L-W60-120-L/R|5,680<br>6,570<br>6,850<br>7,640|6,040<br>6,980<br>7,290<br>8,130|6,380<br>7,490<br>7,860<br>8,800|7,290<br>8,570<br>9,000<br>10,080|<br>二块可调节隔板<br>最大称重≤40kg|
|自弹单门墙柜（带LED）<br>1 door wall unit with LED<br>H. 1200 D. 350|<br>L-W30L-120-L/R<br>L-W45L-120-L/R<br>L-W50L-120-L/R<br>L-W60L-120-L/R|6,620<br>7,800<br>8,390<br>9,180|6,980<br>8,220<br>8,830<br>9,670|7,320<br>8,720<br>9,400<br>10,340|8,230<br>9,800<br>10,530<br>11,610|<br>二块可调节隔板<br>最大称重≤40kg|'''
        
        # 初始化导入服务
        import_service = AIDataImportServiceV3(task, 'royana')
        print("  ✅ 导入服务初始化成功")
        
        # 执行导入
        result = import_service.process_sample_data_import(test_data)
        
        print(f"  📊 导入结果:")
        print(f"    成功: {result.get('success', False)}")
        print(f"    消息: {result.get('message', 'N/A')}")
        print(f"    错误: {result.get('error', 'N/A')}")
        
        if 'stats' in result:
            stats = result['stats']
            print(f"    统计: 总行数={stats.get('total_rows', 0)}, 成功={stats.get('imported_rows', 0)}, 失败={stats.get('error_rows', 0)}")
        
        # 清理测试数据
        task.delete()
        
        return result.get('success', False)
        
    except Exception as e:
        print(f"  ❌ 样本册导入服务测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_multiline_data_processing():
    """测试多行数据处理"""
    print("\n🔄 测试多行数据处理...")
    
    try:
        from products.services.import_system_v3.multiline_data_processor import multiline_processor
        
        # 测试数据
        test_data = '''|Description|code|Ⅰ|Ⅱ|Ⅲ|Ⅳ|Ⅴ|Remarks|
|--|--|--|--|--|--|--|--|
|自弹单门墙柜<br>1 door wall unit<br>H. 1200 D. 350|<br>L-W30-120-L/R<br>L-W45-120-L/R<br>L-W50-120-L/R<br>L-W60-120-L/R|5,680<br>6,570<br>6,850<br>7,640|6,040<br>6,980<br>7,290<br>8,130|6,380<br>7,490<br>7,860<br>8,800|7,290<br>8,570<br>9,000<br>10,080|<br>二块可调节隔板<br>最大称重≤40kg|'''
        
        # 处理多行数据
        result = multiline_processor.process_multiline_table(test_data)
        
        print(f"  ✅ 多行数据处理成功")
        print(f"  📊 处理结果: {len(result)} 行数据")
        
        if result:
            print(f"  📋 第一行数据示例:")
            first_row = result[0]
            for key, value in first_row.items():
                print(f"    {key}: {value}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ 多行数据处理测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_data_transformer():
    """测试数据转换器"""
    print("\n🔧 测试数据转换器...")
    
    try:
        from products.services.import_system_v3.data_transformer import DataTransformer
        
        transformer = DataTransformer()
        
        # 测试数据
        test_data = '''|Description|code|Ⅰ|Ⅱ|Ⅲ|Ⅳ|Ⅴ|Remarks|
|--|--|--|--|--|--|--|--|
|自弹单门墙柜<br>1 door wall unit<br>H. 1200 D. 350|<br>L-W30-120-L/R<br>L-W45-120-L/R<br>L-W50-120-L/R<br>L-W60-120-L/R|5,680<br>6,570<br>6,850<br>7,640|6,040<br>6,980<br>7,290<br>8,130|6,380<br>7,490<br>7,860<br>8,800|7,290<br>8,570<br>9,000<br>10,080|<br>二块可调节隔板<br>最大称重≤40kg|'''
        
        # 解析样本数据
        parsed_data = transformer.parse_sample_data(test_data)
        print(f"  ✅ 数据解析成功: {len(parsed_data)} 行")
        
        # 标准化字段名称
        normalized_data = transformer.normalize_field_names(parsed_data)
        print(f"  ✅ 字段名称标准化成功: {len(normalized_data)} 行")
        
        # 验证必填字段
        validated_data = transformer.validate_required_fields(normalized_data)
        print(f"  ✅ 字段验证成功: {len(validated_data)} 行")
        
        if validated_data:
            print(f"  📋 验证后的数据示例:")
            first_row = validated_data[0]
            for key, value in first_row.items():
                print(f"    {key}: {value}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ 数据转换器测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("🔧 样本册导入功能测试\n")
    
    tests = [
        ("数据转换器", test_data_transformer),
        ("多行数据处理", test_multiline_data_processing),
        ("样本册导入服务", test_sample_import_service),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"{'='*50}")
        print(f"测试: {test_name}")
        print(f"{'='*50}")
        
        if test_func():
            passed += 1
            print(f"✅ {test_name} 测试通过")
        else:
            print(f"❌ {test_name} 测试失败")
    
    print(f"\n{'='*60}")
    print(f"测试结果: {passed}/{total} 通过")
    print(f"{'='*60}")
    
    if passed == total:
        print("\n🎉 样本册导入功能正常！")
        print("\n🌐 访问地址:")
        print("  • 样本册导入: http://localhost/admin/products/importtask/sample-import/")
        
        return True
    else:
        print(f"\n❌ 还有 {total - passed} 个测试失败")
        return False

if __name__ == "__main__":
    success = main()
    if success:
        print("\n🚀 样本册导入功能测试完成！")
    else:
        print("\n🔧 需要进一步调试")
