"""
JSON解析工具

用于解析LLM返回的JSON数据
"""
import json
import re
from typing import List, Dict, Any, Optional

from parsers.core.logger import get_logger

logger = get_logger("json_parser")


def extract_json_array(text: str) -> Optional[List[Dict[str, Any]]]:
    """
    从文本中提取JSON数组

    Args:
        text: 包含JSON的文本

    Returns:
        解析后的JSON数组，失败返回None
    """
    try:
        cleaned = text.strip()

        # 移除可能的代码块标记
        cleaned = re.sub(r'```json\s*', '', cleaned)
        cleaned = re.sub(r'```\s*', '', cleaned)

        # 查找JSON数组的起始和结束
        json_start = cleaned.find('[')
        json_end = cleaned.rfind(']') + 1

        if json_start == -1 or json_end == 0:
            logger.warning("未找到JSON数组结构")
            return None

        json_str = cleaned[json_start:json_end]

        # 解析JSON
        data = json.loads(json_str)

        if not isinstance(data, list):
            logger.warning(f"响应不是数组类型: {type(data)}")
            return None

        return data

    except json.JSONDecodeError as e:
        logger.error(f"JSON解析失败: {e}")
        logger.debug(f"响应内容: {text[:500]}...")
        return None
    except Exception as e:
        logger.error(f"JSON提取异常: {e}")
        return None
