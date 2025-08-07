# 重构代码模板库

## 🏗️ **统一服务模板**

### **基础统一服务类模板**
```python
"""
统一服务模板 - 标准实现
适用于整合多个重复函数的场景
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import redirect
from django.contrib import messages

logger = logging.getLogger(__name__)


class Unified{ServiceName}Service:
    """
    统一{功能名称}服务
    
    整合多个重复的{功能名称}函数：
    1. function1 - 功能描述1
    2. function2 - 功能描述2
    3. function3 - 功能描述3
    4. function4 - 功能描述4
    """
    
    # 服务类型配置 - 根据实际需求调整
    SERVICE_TYPES = {
        'basic': {
            'requires_feature_a': False,
            'requires_feature_b': False,
            'requires_feature_c': False,
            'supports_advanced': False,
            'input_format': 'form',
            'output_format': 'redirect',
            'service_class': BasicService
        },
        'complete': {
            'requires_feature_a': True,
            'requires_feature_b': True,
            'requires_feature_c': True,
            'supports_advanced': False,
            'input_format': 'json',
            'output_format': 'json',
            'service_class': BasicService
        },
        'api': {
            'requires_feature_a': False,
            'requires_feature_b': False,
            'requires_feature_c': False,
            'supports_advanced': False,
            'input_format': 'json',
            'output_format': 'json',
            'service_class': BasicService
        },
        'enhanced': {
            'requires_feature_a': False,
            'requires_feature_b': False,
            'requires_feature_c': False,
            'supports_advanced': True,
            'input_format': 'form',
            'output_format': 'redirect',
            'service_class': EnhancedService
        }
    }
    
    def __init__(self):
        self.logger = logger
    
    def unified_process(self, 
                       target_id: int,
                       user: User,
                       service_type: str,
                       data: Dict[str, Any],
                       request=None,
                       options: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        统一的处理接口
        
        Args:
            target_id: 目标对象ID
            user: 操作用户
            service_type: 服务类型 ('basic', 'complete', 'api', 'enhanced')
            data: 输入数据
            request: HTTP请求对象 (用于重定向)
            options: 额外选项
            
        Returns:
            统一的响应格式
        """
        start_time = timezone.now()
        options = options or {}
        
        try:
            # 验证服务类型
            if service_type not in self.SERVICE_TYPES:
                return self._error_response(
                    f'无效的服务类型: {service_type}',
                    service_type
                )
            
            config = self.SERVICE_TYPES[service_type]
            
            # 权限检查
            permission_result = self._check_permissions(target_id, user, config)
            if not permission_result['success']:
                return permission_result
            
            target_object = permission_result['target_object']
            
            # 数据验证和标准化
            validated_data = self._validate_and_normalize_data(data, config)
            if 'error' in validated_data:
                return self._error_response(validated_data['error'], service_type)
            
            # 执行核心处理
            with transaction.atomic():
                result = self._execute_processing(
                    target_object, user, validated_data, config, options
                )
                
                # 计算处理时间
                processing_time = (timezone.now() - start_time).total_seconds()
                result['processing_time'] = processing_time
                
                # 格式化响应
                return self._format_response(result, config, request)
                
        except Exception as e:
            self.logger.error(f"处理失败: target_id={target_id}, type={service_type}, error={str(e)}")
            return self._error_response(str(e), service_type)
    
    def _check_permissions(self, target_id: int, user: User, config: Dict[str, Any]) -> Dict[str, Any]:
        """检查权限 - 根据实际模型调整"""
        try:
            # 替换为实际的模型类
            target_object = TargetModel.objects.select_related('related_field').get(
                id=target_id, is_active=True
            )
            
            # 基础权限检查 - 根据实际业务逻辑调整
            if not user.is_superuser and target_object.assigned_to_id != user.id:
                return {
                    'success': False,
                    'error': '无权限操作此对象'
                }
            
            # 增强权限检查 - 根据需要调整
            if config.get('supports_advanced') and not user.has_perm('app.change_model'):
                return {
                    'success': False,
                    'error': '无权限进行高级操作'
                }
            
            return {
                'success': True,
                'target_object': target_object
            }
            
        except TargetModel.DoesNotExist:
            return {
                'success': False,
                'error': '目标对象不存在'
            }
    
    def _validate_and_normalize_data(self, data: Dict[str, Any], config: Dict[str, Any]) -> Dict[str, Any]:
        """验证和标准化数据 - 根据实际字段调整"""
        normalized = {}
        
        # 验证必需字段 - 根据实际业务调整
        required_field = data.get('required_field')
        if not required_field:
            return {'error': '缺少必需字段'}
        
        # 标准化字段值 - 根据实际业务调整
        valid_values = ['value1', 'value2', 'value3']
        if config.get('supports_advanced'):
            valid_values.append('advanced_value')
        
        if required_field not in valid_values:
            return {'error': f'无效的字段值: {required_field}'}
        
        normalized['required_field'] = required_field
        normalized['optional_field'] = data.get('optional_field', '')
        
        # 处理数值字段
        numeric_field = data.get('numeric_field')
        if numeric_field:
            try:
                normalized['numeric_field'] = float(numeric_field)
            except (ValueError, TypeError):
                normalized['numeric_field'] = None
        else:
            normalized['numeric_field'] = None
        
        # 完整服务类型的额外数据
        if config.get('requires_feature_a'):
            normalized['feature_a_config'] = data.get('feature_a_config', {})
        
        if config.get('requires_feature_b'):
            normalized['feature_b_config'] = data.get('feature_b_config', {})
        
        if config.get('requires_feature_c'):
            normalized['feature_c_config'] = data.get('feature_c_config', {})
        
        # 增强类型的额外数据
        if config.get('supports_advanced'):
            normalized['advanced_data'] = data.get('advanced_data', '')
        
        return normalized
    
    def _execute_processing(self, 
                          target_object,
                          user: User,
                          data: Dict[str, Any],
                          config: Dict[str, Any],
                          options: Dict[str, Any]) -> Dict[str, Any]:
        """执行核心处理逻辑 - 根据实际业务调整"""
        result = {
            'success': True,
            'target_id': target_object.id,
            'processed_field': data['required_field'],
            'steps_completed': []
        }
        
        # 步骤1: 基础处理
        service_class = config['service_class']
        service = service_class()
        
        basic_result = service.basic_process(
            target_id=target_object.id,
            user=user,
            processed_field=data['required_field'],
            optional_data=data.get('optional_field', ''),
            numeric_value=data['numeric_field']
        )
        
        if not basic_result['success']:
            result['success'] = False
            result['error'] = basic_result['error']
            return result
        
        result['steps_completed'].append('basic_processing_completed')
        result['message'] = basic_result['message']
        
        # 步骤2: 功能A处理 (仅complete类型)
        if config.get('requires_feature_a') and data.get('feature_a_config', {}).get('enabled'):
            feature_a_result = self._execute_feature_a(target_object.id, data['feature_a_config'], user)
            result['feature_a_result'] = feature_a_result
            if feature_a_result['success']:
                result['steps_completed'].append('feature_a_processed')
        
        # 步骤3: 功能B处理 (仅complete类型)
        if config.get('requires_feature_b') and data.get('feature_b_config', {}).get('enabled'):
            feature_b_result = self._execute_feature_b(target_object.id, data, user)
            result['feature_b_result'] = feature_b_result
            if feature_b_result['success']:
                result['steps_completed'].append('feature_b_processed')
        
        # 步骤4: 功能C处理 (仅complete类型)
        if config.get('requires_feature_c') and data.get('feature_c_config', {}).get('enabled', True):
            feature_c_result = self._execute_feature_c(target_object.id, data.get('optional_field', ''), user)
            result['feature_c_result'] = feature_c_result
            if feature_c_result['success']:
                result['steps_completed'].append('feature_c_processed')
        
        # 步骤5: 高级功能处理 (仅enhanced类型)
        if config.get('supports_advanced') and data.get('advanced_data'):
            self._record_advanced_data(target_object.id, user, data['advanced_data'])
            result['steps_completed'].append('advanced_data_recorded')
        
        return result
    
    def _execute_feature_a(self, target_id: int, config: Dict[str, Any], user: User) -> Dict[str, Any]:
        """执行功能A - 根据实际功能调整"""
        try:
            # 实际的功能A逻辑
            return {'success': True, 'message': '功能A执行成功'}
        except Exception as e:
            self.logger.error(f"功能A执行失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def _execute_feature_b(self, target_id: int, data: Dict[str, Any], user: User) -> Dict[str, Any]:
        """执行功能B - 根据实际功能调整"""
        try:
            # 实际的功能B逻辑
            return {'success': True, 'message': '功能B执行成功'}
        except Exception as e:
            self.logger.error(f"功能B执行失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def _execute_feature_c(self, target_id: int, optional_data: str, user: User) -> Dict[str, Any]:
        """执行功能C - 根据实际功能调整"""
        try:
            # 实际的功能C逻辑
            return {'success': True, 'message': '功能C执行成功'}
        except Exception as e:
            self.logger.error(f"功能C执行失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def _record_advanced_data(self, target_id: int, user: User, advanced_data: str):
        """记录高级数据 - 根据实际需求调整"""
        self.logger.info(f"高级数据已记录: target_id={target_id}, user={user.username}")
    
    def _format_response(self, result: Dict[str, Any], config: Dict[str, Any], request=None) -> Dict[str, Any]:
        """格式化响应"""
        if config['output_format'] == 'json':
            return result
        elif config['output_format'] == 'redirect' and request:
            # 为重定向类型添加消息处理
            if result['success']:
                if hasattr(request, '_messages'):
                    messages.success(request, result.get('message', '处理成功'))
            else:
                if hasattr(request, '_messages'):
                    messages.error(request, result.get('error', '处理失败'))
            
            # 返回重定向信息
            result['redirect_url'] = self._get_redirect_url(result, config)
        
        return result
    
    def _get_redirect_url(self, result: Dict[str, Any], config: Dict[str, Any]) -> str:
        """获取重定向URL - 根据实际路由调整"""
        if result['success']:
            if config.get('supports_advanced'):
                return '/admin/app/model/'  # 增强界面返回列表
            else:
                return '/admin/app/model/'  # 基础界面返回列表
        else:
            return f'/admin/app/model/{result["target_id"]}/'  # 失败返回详情页
    
    def _error_response(self, error_message: str, service_type: str) -> Dict[str, Any]:
        """生成错误响应"""
        config = self.SERVICE_TYPES.get(service_type, {'output_format': 'json'})
        
        return {
            'success': False,
            'error': error_message,
            'output_format': config['output_format']
        }
```

## 🔄 **包装器函数模板**

### **基础包装器模板**
```python
"""
包装器函数模板 - 保持原有接口不变
适用于重构现有函数而不破坏调用方
"""

from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.shortcuts import redirect
from django.contrib import messages
import json
import logging

from .services.unified_service import Unified{ServiceName}Service

logger = logging.getLogger(__name__)


@login_required  # 保持原有装饰器
@require_POST    # 保持原有装饰器
def original_function_name(request, target_id):
    """
    原始函数名 - 重构版本

    重构说明：现在使用统一服务，保持向后兼容
    原始功能：[描述原始功能]
    """
    try:
        # 解析请求数据（保持原有格式）
        if request.content_type == 'application/json':
            data = json.loads(request.body)
        else:
            # 表单数据解析 - 根据实际字段调整
            data = {
                'required_field': request.POST.get('required_field'),
                'optional_field': request.POST.get('optional_field', ''),
                'numeric_field': request.POST.get('numeric_field'),
                # 处理修正数据
                'corrected_data': {}
            }

            # 收集修正数据 - 根据实际需求调整
            if data['required_field'] == 'modify':
                for key in request.POST:
                    if key.startswith('corrected_'):
                        field_name = key.replace('corrected_', '')
                        data['corrected_data'][field_name] = request.POST[key]

        # 使用统一服务
        unified_service = Unified{ServiceName}Service()
        result = unified_service.unified_process(
            target_id=target_id,
            user=request.user,
            service_type='basic',  # 根据函数类型调整
            data=data,
            request=request
        )

        # 处理响应（保持原有格式）
        if result.get('redirect_url'):
            return redirect(result['redirect_url'])
        elif result['success']:
            return redirect('app:model:list')  # 根据实际路由调整
        else:
            return redirect('app:model:detail', target_id=target_id)

    except Exception as e:
        logger.error(f"函数执行失败: {str(e)}")
        messages.error(request, f'操作失败: {str(e)}')
        return redirect('app:model:detail', target_id=target_id)


# ===== 原始实现备份 =====
def original_function_name_original(request, target_id):
    """
    原始实现 - 备份版本

    如果新实现有问题，可以快速回滚到这个版本
    只需将函数名改回 original_function_name 即可
    """
    # 完整的原始实现代码保留在这里
    # 包括所有原始的业务逻辑、错误处理、权限检查等
    pass
```

### **API包装器模板**
```python
@login_required
@require_POST
@csrf_exempt  # API接口通常需要
def api_function_name(request, target_id):
    """API函数名 - 重构版本"""
    try:
        data = json.loads(request.body)

        # 使用统一服务
        unified_service = Unified{ServiceName}Service()
        result = unified_service.unified_process(
            target_id=target_id,
            user=request.user,
            service_type='api',
            data=data,
            request=request
        )

        return JsonResponse(result)

    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON数据'
        }, status=400)
    except Exception as e:
        logger.error(f"API执行失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# ===== 原始实现备份 =====
def api_function_name_original(request, target_id):
    """原始API实现 - 备份版本"""
    # 原始API实现代码...
    pass
```

### **完整功能包装器模板**
```python
@staff_member_required
@require_http_methods(["POST"])
def complete_function_name(request, target_id):
    """
    完整功能函数 - 重构版本
    包括所有高级功能和扩展处理

    重构说明：现在使用统一服务，保持向后兼容
    """
    try:
        # 解析请求数据
        data = json.loads(request.body)

        # 使用统一服务
        unified_service = Unified{ServiceName}Service()
        result = unified_service.unified_process(
            target_id=target_id,
            user=request.user,
            service_type='complete',
            data=data,
            request=request
        )

        # 返回JSON响应
        return JsonResponse(result)

    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON数据'
        }, status=400)
    except Exception as e:
        logger.error(f"完整功能执行失败: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# ===== 原始实现备份 =====
def complete_function_name_original(request, target_id):
    """原始完整功能实现 - 备份版本"""
    # 原始完整实现代码...
    pass
```

### **增强功能包装器模板**
```python
@login_required
@require_POST
@permission_required('app.change_model', raise_exception=True)
def enhanced_function_name(request, target_id):
    """增强功能函数 - 重构版本"""
    try:
        # 获取表单数据
        required_field = request.POST.get('required_field')
        optional_field = request.POST.get('optional_field', '')
        numeric_field = request.POST.get('numeric_field')
        advanced_data = request.POST.get('advanced_data', '')

        # 验证必需字段
        if not required_field or required_field not in ['value1', 'value2', 'value3', 'advanced_value']:
            messages.error(request, '请选择有效的选项')
            return redirect('app:model:detail', target_id=target_id)

        # 处理修正数据
        corrected_data = {}
        if required_field == 'modify':
            for key in request.POST:
                if key.startswith('corrected_'):
                    field_name = key.replace('corrected_', '')
                    corrected_data[field_name] = request.POST[key]

        # 准备统一服务的数据格式
        data = {
            'required_field': required_field,
            'optional_field': optional_field,
            'numeric_field': numeric_field,
            'corrected_data': corrected_data,
            'advanced_data': advanced_data
        }

        # 使用统一服务
        unified_service = Unified{ServiceName}Service()
        result = unified_service.unified_process(
            target_id=target_id,
            user=request.user,
            service_type='enhanced',
            data=data,
            request=request
        )

        if result['success']:
            # 记录高级功能使用 (保持原有功能)
            try:
                from app.models import AdvancedLog

                AdvancedLog.objects.create(
                    target_id=target_id,
                    user=request.user,
                    action_type='enhanced_processing',
                    action_data={
                        'advanced_data': advanced_data,
                        'optional_field': optional_field
                    }
                )
            except Exception as e:
                logger.warning(f"记录高级日志失败: {e}")

            messages.success(request, result.get('message', '处理成功'))

            # 根据处理结果跳转到不同页面
            if required_field == 'advanced_value':
                messages.info(request, '已使用高级功能处理')

            return redirect('app:enhanced_interface')
        else:
            messages.error(request, result.get('error', '处理失败'))
            return redirect('app:enhanced_detail', target_id=target_id)

    except Exception as e:
        logger.error(f"增强功能执行失败: {str(e)}")
        messages.error(request, f'操作失败: {str(e)}')
        return redirect('app:enhanced_detail', target_id=target_id)


# ===== 原始实现备份 =====
def enhanced_function_name_original(request, target_id):
    """原始增强功能实现 - 备份版本"""
    # 原始增强实现代码...
    pass
```

## 🧪 **测试脚本模板**

### **MCP功能测试模板**
```python
#!/usr/bin/env python3
"""
统一服务功能测试脚本 - 标准模板
"""

import os
import sys
import django
import json
from datetime import datetime

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project.settings')
django.setup()

from django.contrib.auth.models import User
from app.models import TargetModel
from app.services.unified_service import Unified{ServiceName}Service


class Unified{ServiceName}ServiceTester:
    """统一服务测试器"""

    def __init__(self):
        self.service = Unified{ServiceName}Service()
        self.test_results = []

    def log_test(self, test_name, success, message, details=None):
        """记录测试结果"""
        result = {
            'test_name': test_name,
            'success': success,
            'message': message,
            'details': details,
            'timestamp': datetime.now().isoformat()
        }
        self.test_results.append(result)

        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        if details:
            print(f"   详情: {details}")

    def setup_test_data(self):
        """准备测试数据"""
        try:
            # 获取测试用户
            self.test_user = User.objects.filter(is_superuser=True).first()
            if not self.test_user:
                self.test_user = User.objects.create_superuser(
                    username='test_admin',
                    email='test@example.com',
                    password='testpass123'
                )

            # 获取测试目标对象
            self.test_target = TargetModel.objects.filter(
                is_active=True,
                status__in=['pending', 'assigned', 'in_progress']
            ).first()

            if not self.test_target:
                raise Exception("没有可用的测试数据")

            self.log_test(
                "数据准备",
                True,
                f"成功准备测试数据 - 用户: {self.test_user.username}, 目标ID: {self.test_target.id}"
            )
            return True

        except Exception as e:
            self.log_test("数据准备", False, f"准备测试数据失败: {str(e)}")
            return False

    def test_basic_processing(self):
        """测试基础处理"""
        try:
            data = {
                'required_field': 'value1',
                'optional_field': '测试基础处理',
                'numeric_field': 8.5,
                'corrected_data': {}
            }

            result = self.service.unified_process(
                target_id=self.test_target.id,
                user=self.test_user,
                service_type='basic',
                data=data
            )

            success = result.get('success', False)
            message = result.get('message', result.get('error', '未知错误'))

            self.log_test(
                "基础处理",
                success,
                message,
                f"服务类型: basic, 字段值: value1"
            )

            return success

        except Exception as e:
            self.log_test("基础处理", False, f"测试失败: {str(e)}")
            return False

    def test_api_processing(self):
        """测试API处理"""
        try:
            data = {
                'required_field': 'value2',
                'optional_field': '测试API处理',
                'numeric_field': 7.0,
                'corrected_data': {
                    'field1': '测试值1',
                    'field2': 'TEST-001'
                }
            }

            result = self.service.unified_process(
                target_id=self.test_target.id,
                user=self.test_user,
                service_type='api',
                data=data
            )

            success = result.get('success', False)
            message = result.get('message', result.get('error', '未知错误'))

            self.log_test(
                "API处理",
                success,
                message,
                f"服务类型: api, 字段值: value2"
            )

            return success

        except Exception as e:
            self.log_test("API处理", False, f"测试失败: {str(e)}")
            return False

    def test_enhanced_processing(self):
        """测试增强处理"""
        try:
            data = {
                'required_field': 'advanced_value',
                'optional_field': '测试增强处理',
                'numeric_field': 6.0,
                'corrected_data': {},
                'advanced_data': '需要高级功能处理'
            }

            result = self.service.unified_process(
                target_id=self.test_target.id,
                user=self.test_user,
                service_type='enhanced',
                data=data
            )

            success = result.get('success', False)
            message = result.get('message', result.get('error', '未知错误'))

            self.log_test(
                "增强处理",
                success,
                message,
                f"服务类型: enhanced, 字段值: advanced_value"
            )

            return success

        except Exception as e:
            self.log_test("增强处理", False, f"测试失败: {str(e)}")
            return False

    def test_complete_processing(self):
        """测试完整处理"""
        try:
            data = {
                'required_field': 'value1',
                'optional_field': '测试完整处理',
                'numeric_field': 9.0,
                'corrected_data': {
                    'field1': '完整测试值',
                    'field2': 'COMPLETE-001',
                    'field3': '测试分类'
                },
                'feature_a_config': {'enabled': False},  # 测试时不启用
                'feature_b_config': {'enabled': False},  # 测试时不启用
                'feature_c_config': {'enabled': False}   # 测试时不启用
            }

            result = self.service.unified_process(
                target_id=self.test_target.id,
                user=self.test_user,
                service_type='complete',
                data=data
            )

            success = result.get('success', False)
            message = result.get('message', result.get('error', '未知错误'))

            self.log_test(
                "完整处理",
                success,
                message,
                f"服务类型: complete, 字段值: value1"
            )

            return success

        except Exception as e:
            self.log_test("完整处理", False, f"测试失败: {str(e)}")
            return False

    def test_error_handling(self):
        """测试错误处理"""
        try:
            # 测试无效的服务类型
            result1 = self.service.unified_process(
                target_id=self.test_target.id,
                user=self.test_user,
                service_type='invalid_type',
                data={'required_field': 'value1'}
            )

            # 测试无效的字段值
            result2 = self.service.unified_process(
                target_id=self.test_target.id,
                user=self.test_user,
                service_type='basic',
                data={'required_field': 'invalid_value'}
            )

            # 测试不存在的目标ID
            result3 = self.service.unified_process(
                target_id=99999,
                user=self.test_user,
                service_type='basic',
                data={'required_field': 'value1'}
            )

            error_tests = [
                (result1, "无效服务类型"),
                (result2, "无效字段值"),
                (result3, "不存在的目标ID")
            ]

            all_handled = True
            for result, test_desc in error_tests:
                if result.get('success', True):  # 应该失败
                    all_handled = False
                    break

            self.log_test(
                "错误处理",
                all_handled,
                "错误处理正常" if all_handled else "错误处理异常",
                f"测试了3种错误情况"
            )

            return all_handled

        except Exception as e:
            self.log_test("错误处理", False, f"测试失败: {str(e)}")
            return False

    def run_all_tests(self):
        """运行所有测试"""
        print("🔍 开始统一服务功能测试...")
        print("=" * 60)

        # 准备测试数据
        if not self.setup_test_data():
            return False

        # 运行各项测试
        tests = [
            self.test_basic_processing,
            self.test_api_processing,
            self.test_enhanced_processing,
            self.test_complete_processing,
            self.test_error_handling
        ]

        passed = 0
        total = len(tests)

        for test in tests:
            if test():
                passed += 1

        print("=" * 60)
        print(f"📊 测试结果: {passed}/{total} 通过")

        if passed == total:
            print("🎉 所有测试通过！统一服务工作正常")
            return True
        else:
            print(f"⚠️  有 {total - passed} 个测试失败，需要检查")
            return False

    def save_test_report(self):
        """保存测试报告"""
        report = {
            'test_time': datetime.now().isoformat(),
            'total_tests': len(self.test_results),
            'passed_tests': sum(1 for r in self.test_results if r['success']),
            'failed_tests': sum(1 for r in self.test_results if not r['success']),
            'test_details': self.test_results
        }

        with open('unified_service_test_report.json', 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        print(f"📋 测试报告已保存到: unified_service_test_report.json")


if __name__ == '__main__':
    tester = Unified{ServiceName}ServiceTester()
    success = tester.run_all_tests()
    tester.save_test_report()

    sys.exit(0 if success else 1)
```

## 📖 **模板使用说明**

### **使用步骤**

#### **1. 复制和定制统一服务模板**
```bash
# 1. 复制统一服务模板
cp .augment/rules/refactoring_code_templates.md your_app/services/unified_service.py

# 2. 替换模板变量
# {ServiceName} -> 实际服务名称 (如: ReviewSubmission)
# {功能名称} -> 实际功能名称 (如: 审核提交)
# TargetModel -> 实际模型类名 (如: ReviewQueue)
# BasicService -> 实际基础服务类名
# EnhancedService -> 实际增强服务类名

# 3. 调整配置
# SERVICE_TYPES -> 根据实际需求调整服务类型配置
# 权限检查逻辑 -> 根据实际业务调整
# 数据验证逻辑 -> 根据实际字段调整
# 核心处理逻辑 -> 根据实际功能调整
```

#### **2. 创建包装器函数**
```bash
# 1. 为每个需要重构的函数创建包装器
# 2. 保持原有函数签名和装饰器不变
# 3. 内部调用统一服务
# 4. 保留原始实现作为备份

# 示例：
# original_function_name() -> 重构后的函数
# original_function_name_original() -> 备份函数
```

#### **3. 创建测试脚本**
```bash
# 1. 复制测试模板
cp test_template.py test_unified_service.py

# 2. 调整测试数据和逻辑
# 3. 运行测试验证功能
python test_unified_service.py
```

### **定制指南**

#### **服务类型配置定制**
```python
# 根据实际需求调整服务类型
SERVICE_TYPES = {
    'your_type_1': {
        'requires_feature_x': True,
        'requires_feature_y': False,
        'input_format': 'form',
        'output_format': 'redirect',
        'service_class': YourService
    },
    'your_type_2': {
        'requires_feature_x': False,
        'requires_feature_y': True,
        'input_format': 'json',
        'output_format': 'json',
        'service_class': YourService
    }
}
```

#### **权限检查定制**
```python
def _check_permissions(self, target_id: int, user: User, config: Dict[str, Any]) -> Dict[str, Any]:
    """根据实际业务调整权限检查逻辑"""
    try:
        # 替换为实际的模型和字段
        target_object = YourModel.objects.get(id=target_id)

        # 调整权限检查逻辑
        if not user.has_perm('your_app.change_yourmodel'):
            return {'success': False, 'error': '无权限'}

        # 其他业务相关的权限检查
        if target_object.status != 'editable':
            return {'success': False, 'error': '对象不可编辑'}

        return {'success': True, 'target_object': target_object}
    except YourModel.DoesNotExist:
        return {'success': False, 'error': '对象不存在'}
```

#### **数据验证定制**
```python
def _validate_and_normalize_data(self, data: Dict[str, Any], config: Dict[str, Any]) -> Dict[str, Any]:
    """根据实际字段调整数据验证逻辑"""
    normalized = {}

    # 调整必需字段验证
    your_required_field = data.get('your_required_field')
    if not your_required_field:
        return {'error': '缺少必需字段'}

    # 调整字段值验证
    valid_values = ['your_value_1', 'your_value_2']
    if your_required_field not in valid_values:
        return {'error': f'无效的字段值: {your_required_field}'}

    # 其他字段处理...
    return normalized
```

### **最佳实践**

#### **1. 渐进式实施**
- 一次只重构一个函数
- 每个函数都要独立测试
- 保持原始实现作为备份
- 及时提交Git版本

#### **2. 测试驱动**
- 先写测试，再重构
- 每个服务类型都要测试
- 错误处理必须测试
- MCP联网测试验证

#### **3. 文档同步**
- 更新函数文档说明
- 记录重构决策和原因
- 维护API文档一致性
- 提供使用示例

#### **4. 监控和回滚**
- 监控重构后的性能
- 准备快速回滚方案
- 收集用户反馈
- 持续优化改进

---

**使用这些模板可以大大简化重构工作，确保重构的一致性和质量！** 🎯
