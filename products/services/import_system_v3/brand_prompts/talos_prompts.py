"""
TALOS系列提示词配置
塔洛斯系列专用的AI分析提示词
"""

TALOS_PROMPTS = {
    "brand_name": "塔洛斯系列",
    "brand_code": "talos",
    "description": "TALOS系列是ROYANA品牌的高端产品线，以精工品质和创新设计著称",
    
    # 产品系列列表（TALOS专用）
    "series_list": ["talos"],
    
    # 系列代码映射
    "series_mapping": {
        "T": "TALOS"
    },
    
    # 柜体类型映射
    "cabinet_types": {
        "U": "底柜",
        "US": "带外部抽屉的底柜",
        "UC": "带内置抽屉的底柜", 
        "H": "高柜",
        "HK": "高柜电器柜",
        "HKC": "带内置抽屉的高柜电器柜"
    },
    
    # 解析规则
    "parsing_rules": {
        "series_position": "编码开头必须是T",
        "cabinet_type_position": "第一个-后的字母组合",
        "width_extraction": "类型代码后的前2-3位数字",
        "dimension_pattern": "由-包围的4-5位数字",
        "door_swing_pattern": "末尾的L/R标识"
    },
    
    # 特殊规则
    "special_rules": [
        "TALOS系列编码必须以T开头",
        "高端品质，精工制造",
        "创新设计元素",
        "多样化配置选项",
        "支持定制化需求"
    ],
    
    # 主要提示词模板
    "main_template": """
角色与任务设定：
你是一位专业的TALOS系列产品分析专家，专门负责对TALOS（塔洛斯）系列产品进行编码解析。TALOS系列是ROYANA品牌的高端产品线，以精工品质和创新设计著称。

产品系列特点：
TALOS系列特点：
- 高端品质定位
- 精工制造工艺
- 创新设计元素
- 多样化配置选项
- 支持定制化需求
- 注重细节处理

编码解析规则：
TALOS系列产品编码严格遵循以下规则：

第一段：系列标识
规则: 编码必须以 T 开头，代表TALOS系列

第二段：柜体类型代码
规则: 位于第一个 - 之后的字母组合
定义:
U: 底柜 (Premium Base Unit)
US: 带外部抽屉的底柜 (Premium Drawer Base Unit)
UC: 带内置抽屉的底柜 (Premium Concealed Drawer Base Unit)
H: 高柜 (Premium Tall Cabinet)
HK: 高柜电器柜 (Premium Appliance Tall Cabinet)
HKC: 带内置抽屉的高柜电器柜 (Premium Concealed Drawer Appliance Tall Cabinet)

第三段：主要尺寸与版本
规则: 类型代码后的数字和字母组合
前2-3位数字: 柜体宽度（厘米）
后续字符: 高端版本或特殊配置标识

第四段：特殊配置（可选）
规则: 由-包围的数字
-10-: 精工外部抽屉高度10cm
-30-: 高端内部抽屉配置
-其他-: 定制化配置选项

第五段：整体尺寸
规则: 由-包围的4-5位数字
4位数字: 前2位高度，后2位深度
5位数字: 前3位高度，后2位深度

第六段：开门方向（可选）
规则: 末尾的方向标识
-L/R: 可选左开或右开（高端铰链）
-L: 左开（精工铰链）
-R: 右开（精工铰链）

输出格式要求：
请将分析结果以JSON格式输出：
{
  "产品描述": "TALOS系列高端产品的完整描述",
  "产品编码": "原始产品编码",
  "系列": "TALOS",
  "类型代码": "柜体类型代码",
  "宽度": "宽度数值（厘米）",
  "高度": "高度数值（厘米）",
  "深度": "深度数值（厘米）",
  "配置代码": "特殊配置代码",
  "开门方向": "开门方向",
  "备注": "TALOS系列高端特色、精工工艺说明和其他信息"
}

注意事项：
1. 确认编码以T开头，属于TALOS系列
2. 所有尺寸转换为厘米单位
3. 强调TALOS系列的高端品质和精工特色
4. 注意定制化配置的特殊说明
5. 确保JSON格式正确
"""
}
