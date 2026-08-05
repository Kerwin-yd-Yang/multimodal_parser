"""
输出配置模块

复刻自生产环境的输出配置，控制API返回的出参字段

使用方法：
1. 将不想输出的字段设置为 False
2. 或者注释掉该字段
3. 重启服务即可生效
"""
import re

# ===== API出参配置 =====

# 第一层级：顶层字段
OUTPUT_CONFIG = {
    # 成功标识（建议保留）
    "success": True,

    # 报告ID
    "id": True,

    # 报告标题
    "title": True,

    # 报告名称（用于标识报告，默认使用title或id）
    "pdf_name": True,

    # 研究主体列表
    "research_subjects": True,

    # 摘要
    "summary": True,

    # 核心内容
    "core_content": True,

    # 研究亮点
    "highlights": True,

    # 来源名称
    "source_name": True,

    # 文章来源(1或2)
    "article_source": True,

    # 发布时间
    "publish_time": True,

    # 错误信息
    "error": True,

    # 处理时间
    "processing_time": True,

    # 以下字段为当前multimodal_parser特有，保留向后兼容
    "markdown": False,
    "file_type": True,

    # 后处理统计（multimodal_parser特有）
    "viewpoint_raw_count": False,
    "viewpoint_filtered_count": False,
    "viewpoint_split_count": False,
    "viewpoint_unified_count": False,
    "viewpoint_dedup_count": False,
    "viewpoint_normalized_count": False,
    "viewpoint_simplified_count": False,
}

# 研究主体列表内部字段配置
SUBJECT_FIELDS_CONFIG = {
    # 研究主体名称
    "research_subject": True,

    # 消歧后的研究主体（当前使用"研究主体_原始"）
    "research_subject_disambiguated": True,

    # 主体观点
    "main_viewpoint": True,

    # 精简观点
    "simplified_viewpoint": True,

    # 品种情绪
    "sentiment": True,

    # 品种情绪代码
    "sentiment_code": True,

    # 品种情绪数值
    "sentiment_value": True,

    # 标签ID
    "tag_id": True,

    # 名称根路径
    "name_root": True,
}


# ===== 字段说明 =====

"""
字段说明：

顶层字段：
- success: 是否成功处理
- pdf_name: 报告名称
- research_subjects: 研究主体列表（数组）
- summary: 研报摘要（150-200字）
- core_content: 核心内容汇总
- highlights: 研究亮点列表
- error: 错误信息（失败时）
- processing_time: 处理耗时（秒）

研究主体字段：
- research_subject: 提取的品种名称
- research_subject_disambiguated: 消歧后的标准名称
- main_viewpoint: 完整观点描述
- simplified_viewpoint: 精简观点（≤15字）
- sentiment: 情绪描述（震荡偏强等）
- sentiment_code: 情绪代码（UP/DOWN等）
- sentiment_value: 情绪数值（1-5）
- tag_id: 品种分类标签ID
- name_root: 品种分类路径
"""


def _strip_all_strings(obj):
    """
    递归去除所有字符串值中的空格，以及括号注释

    Args:
        obj: 任意类型的对象

    Returns:
        清理后的对象
    """
    if isinstance(obj, str):
        # 去除中文括号及其内容（如"（注：xxx）"）
        obj = re.sub(r'（[^）]*）', '', obj)
        # 去除所有空格：包括前后空格和内部空格
        return obj.replace(" ", "").replace("　", "")
    elif isinstance(obj, dict):
        return {k: _strip_all_strings(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_strip_all_strings(item) for item in obj]
    else:
        return obj


def filter_output(data: dict, config: dict = None) -> dict:
    """
    根据配置过滤输出数据

    Args:
        data: 原始数据
        config: 过滤配置（默认使用OUTPUT_CONFIG）

    Returns:
        过滤后的数据
    """
    if config is None:
        config = OUTPUT_CONFIG

    result = {}

    for key, value in data.items():
        if config.get(key, True):
            # 如果是研究主体列表，需要进一步过滤内部字段
            if key == "research_subjects" and isinstance(value, list):
                result[key] = filter_subjects(value)
            elif key == "research_subjects":
                result[key] = []
            else:
                # 允许所有值，包括空字符串和 None
                result[key] = value if value is not None else ""

    # 递归去除所有字符串值中的空格
    result = _strip_all_strings(result)

    return result


def filter_subjects(subjects: list) -> list:
    """
    过滤研究主体列表中的字段

    Args:
        subjects: 原始研究主体列表

    Returns:
        过滤后的研究主体列表
    """
    result = []

    for subject in subjects:
        filtered_subject = {}

        for key, value in subject.items():
            if SUBJECT_FIELDS_CONFIG.get(key, True):
                # 允许空字符串和 None，只要是False的值都保留
                filtered_subject[key] = value if value is not None else ""

        # 去除该研究主体所有字段值中的空格
        result.append(_strip_all_strings(filtered_subject))

    return result
