"""
AI数据导入服务 3.0版本
支持品牌选择和AI智能分析的新一代导入服务
"""

import logging
from typing import Dict, List, Optional, Any
from django.contrib.auth.models import User

from products.models import ImportTask
from .import_system_v3 import ImportOrchestratorV3

logger = logging.getLogger(__name__)

class AIDataImportServiceV3:
    """
    AI数据导入服务 3.0版本
    
    Features:
    - 品牌选择支持
    - 样本册数据处理
    - AI智能分析
    - 标准化导入流程
    - 完善的错误处理
    """
    
    # 支持的品牌列表
    SUPPORTED_BRANDS = {
        'royana': '罗亚纳整木定制',
        'novo': '诺沃系列',
        'talos': '塔洛斯系列', 
        'luna': '月亮女神系列',
        'hera': '赫拉系列',
    }
    
    def __init__(self, task: ImportTask, brand_code: str = 'royana'):
        """
        初始化导入服务
        
        Args:
            task: 导入任务
            brand_code: 品牌代码
        """
        self.task = task
        self.brand_code = brand_code.lower()
        
        # 验证品牌代码
        if self.brand_code not in self.SUPPORTED_BRANDS:
            logger.warning(f"不支持的品牌代码: {brand_code}，使用默认品牌'royana'")
            self.brand_code = 'royana'
        
        self.brand_name = self.SUPPORTED_BRANDS[self.brand_code]
        
        # 初始化编排器
        self.orchestrator = ImportOrchestratorV3(task, self.brand_code)
        
        logger.info(f"AI数据导入服务V3初始化完成 - 品牌: {self.brand_name}")
    
    def process_sample_data_import(self, raw_data: str) -> Dict[str, Any]:
        """
        处理样本册数据导入
        
        Args:
            raw_data: 原始样本册数据（支持Markdown表格格式）
            
        Returns:
            导入结果字典
        """
        logger.info(f"开始处理样本册数据导入 - 品牌: {self.brand_name}")
        
        try:
            # 更新任务状态
            self._update_task_status('processing', '正在处理样本册数据...')
            
            # 验证输入数据
            self._validate_input_data(raw_data)
            
            # 执行导入流程
            result = self.orchestrator.process_sample_data_import(raw_data)
            
            # 记录导入结果
            self._log_import_result(result)
            
            return result
            
        except Exception as e:
            logger.error(f"样本册数据导入失败: {e}")
            self._update_task_status('failed', str(e))
            return {
                'success': False,
                'error': str(e),
                'brand_code': self.brand_code,
                'brand_name': self.brand_name
            }
    
    def _validate_input_data(self, raw_data: str):
        """验证输入数据"""
        if not raw_data or not raw_data.strip():
            raise ValueError("输入数据不能为空")
        
        # 检查数据格式
        if len(raw_data.strip()) < 10:
            raise ValueError("输入数据过短，请检查数据格式")
        
        # 检查是否包含基本的表格结构
        if '|' not in raw_data and ',' not in raw_data:
            raise ValueError("无法识别的数据格式，请使用Markdown表格或CSV格式")
        
        logger.debug("输入数据验证通过")
    
    def _update_task_status(self, status: str, message: str = None):
        """更新任务状态"""
        try:
            self.task.status = status
            if message:
                self.task.status_message = message
            self.task.save()
            logger.debug(f"任务状态更新: {status} - {message}")
        except Exception as e:
            logger.error(f"更新任务状态失败: {e}")
    
    def _log_import_result(self, result: Dict[str, Any]):
        """记录导入结果"""
        if result.get('success'):
            stats = result.get('stats', {})
            logger.info(f"导入成功 - 总行数: {stats.get('total_rows', 0)}, "
                       f"成功: {stats.get('imported_rows', 0)}, "
                       f"失败: {stats.get('error_rows', 0)}")
        else:
            logger.error(f"导入失败 - 错误: {result.get('error', '未知错误')}")
    
    def get_supported_brands(self) -> Dict[str, str]:
        """获取支持的品牌列表"""
        return self.SUPPORTED_BRANDS.copy()
    
    def get_brand_info(self) -> Dict[str, Any]:
        """获取当前品牌信息"""
        return self.orchestrator.get_brand_info()
    
    def get_sample_template(self) -> str:
        """获取样本数据模板"""
        return self.orchestrator.get_sample_template()
    
    @classmethod
    def create_import_task(cls, name: str, user: User, brand_code: str = 'royana') -> ImportTask:
        """
        创建导入任务

        Args:
            name: 任务名称
            user: 创建用户
            brand_code: 品牌代码

        Returns:
            创建的导入任务
        """
        task = ImportTask.objects.create(
            name=name,
            task_type='mixed',  # 使用现有的任务类型
            created_by=user,
            status='pending',
            result_summary={
                'brand_code': brand_code,
                'version': '3.0',
                'import_type': 'sample_data_v3'
            }
        )

        logger.info(f"创建导入任务: {task.id} - {name} (品牌: {brand_code})")
        return task
    
    @classmethod
    def get_import_history(cls, user: User, brand_code: str = None) -> List[ImportTask]:
        """
        获取导入历史

        Args:
            user: 用户
            brand_code: 品牌代码过滤（可选）

        Returns:
            导入任务列表
        """
        queryset = ImportTask.objects.filter(
            created_by=user,
            result_summary__import_type='sample_data_v3'
        ).order_by('-created_at')

        if brand_code:
            queryset = queryset.filter(result_summary__brand_code=brand_code)

        return list(queryset)
    
    def get_import_statistics(self) -> Dict[str, Any]:
        """获取导入统计信息"""
        return {
            'task_id': str(self.task.id),
            'task_name': self.task.name,
            'brand_code': self.brand_code,
            'brand_name': self.brand_name,
            'status': self.task.status,
            'created_at': self.task.created_at.isoformat(),
            'updated_at': self.task.updated_at.isoformat(),
            'created_by': self.task.created_by.username if self.task.created_by else None
        }
