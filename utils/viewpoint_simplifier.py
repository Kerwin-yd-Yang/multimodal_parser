"""
观点精简器

将冗长的主体观点精简为简洁表述（通常≤15字）
"""
import re
from dataclasses import dataclass
from typing import List, Optional

import sys
from pathlib import Path as CorePath
sys.path.insert(0, str(CorePath(__file__).parent.parent))

from parsers.core.llm import LLMClient
from parsers.core.logger import get_logger
from config.content_prompts import SIMPLIFY_PROMPT

logger = get_logger("viewpoint_simplifier")


# 最大精简长度
MAX_SIMPLIFIED_LENGTH = 15


def remove_subject_from_viewpoint(viewpoint: str, research_subject: str) -> str:
    """
    从精简观点中移除研究主体名称

    处理多种模式：
    - "巴拉巴拉xx巴拉巴拉" → "巴拉巴拉巴拉巴拉"
    - "xx巴拉巴拉" → "巴拉巴拉"
    - "xx: 巴拉巴拉" → "巴拉巴拉"
    - "xx：巴拉巴拉" → "巴拉巴拉"（中文冒号）
    - "预计巴拉巴拉" → "巴拉巴拉"（去除"预计"）

    Args:
        viewpoint: 精简后的观点文本
        research_subject: 研究主体名称

    Returns:
        移除研究主体后的观点文本
    """
    if not research_subject or not viewpoint:
        return viewpoint

    subject = research_subject.strip()

    # 模式1: 开头的研究主体 + 冒号（中文或英文） + 空格
    # 例如: "铜: 价格上涨" → "价格上涨"
    pattern1 = re.compile(r'^{}[:：]\s*'.format(re.escape(subject)), re.UNICODE)
    result = pattern1.sub('', viewpoint)

    # 模式2: 开头的研究主体（精确匹配）
    # 例如: "铜价格上涨" → "价格上涨"
    if result == viewpoint:  # 如果模式1没有匹配
        pattern2 = re.compile(r'^{}'.format(re.escape(subject)), re.UNICODE)
        result = pattern2.sub('', result)

    # 模式3: 任意位置的研究主体（精确匹配，作为独立词）
    # 需要确保匹配的是完整的词，避免误删子串
    if result == viewpoint:
        # 使用词边界，但中文需要特殊处理
        pattern3 = re.compile(
            r'(^|\s|，|。|、|；|；){}(\s|，|。|、|；|；|$)'.format(re.escape(subject)),
            re.UNICODE
        )
        result = pattern3.sub(r'\1', result)

    # 模式4: 去除开头的"预计"或"预计"（保留"预计"后的冒号）
    # 例如: "预计震荡偏强" → "震荡偏强", "预计：震荡偏强" → "震荡偏强"
    pattern4 = re.compile(r'^预计[:：]?\s*', re.UNICODE)
    result = pattern4.sub('', result)

    # 模式5: 去除"预计，"或"预计, "（处理"预计"后带逗号的情况）
    # 例如: "预计，短时间内..." → "短时间内...", "预计, 短时间内..." → "短时间内..."
    pattern5 = re.compile(r'^预计[，,]\s*', re.UNICODE)
    result = pattern5.sub('', result)

    # 清理开头可能残留的标点或空格
    result = re.sub(r'^[:：，、。;\s]+', '', result)
    result = result.strip()

    return result


@dataclass
class SimplificationResult:
    """精简结果"""
    success: bool
    original: str
    simplified: str
    raw_response: Optional[str] = None
    error: Optional[str] = None


class ViewpointSimplifier:
    """观点精简器"""

    def __init__(self, llm_client: Optional[LLMClient] = None):
        """
        初始化精简器

        Args:
            llm_client: LLM客户端，如果为None则创建新实例
        """
        self.llm_client = llm_client or LLMClient()
        logger.debug("观点精简器初始化完成")

    def simplify(self, viewpoint: str, research_subject: str = "") -> SimplificationResult:
        """
        精简观点

        Args:
            viewpoint: 原始观点
            research_subject: 研究主体名称（用于确定精简范围）

        Returns:
            精简结果
        """
        if not viewpoint or not viewpoint.strip():
            return SimplificationResult(
                success=False,
                original=viewpoint,
                simplified="",
                error="输入为空"
            )

        # 构建提示词
        prompt = SIMPLIFY_PROMPT.format(
            research_subject=research_subject or "当前品种",
            viewpoint=viewpoint
        )

        try:
            # 调用LLM
            response = self.llm_client.chat([{"role": "user", "content": prompt}])

            if not response.success:
                logger.error(f"精简观点失败: {response.error}")
                return SimplificationResult(
                    success=False,
                    original=viewpoint,
                    simplified="",
                    raw_response=response.content,
                    error=response.error
                )

            # 清理响应
            simplified = response.content.strip()

            # 移除可能的代码块标记
            simplified = re.sub(r'^```[^\n]*\n?', '', simplified)
            simplified = re.sub(r'\n?```$', '', simplified)
            simplified = simplified.strip()

            # 移除精简结果中可能包含的研究主体名称
            simplified = remove_subject_from_viewpoint(simplified, research_subject)

            # 确保不超过最大长度
            if len(simplified) > MAX_SIMPLIFIED_LENGTH:
                simplified = simplified[:MAX_SIMPLIFIED_LENGTH]
                logger.debug(f"精简结果超长，截断到{MAX_SIMPLIFIED_LENGTH}字")

            if not simplified:
                logger.warning(f"精简结果为空: {viewpoint}")
                return SimplificationResult(
                    success=False,
                    original=viewpoint,
                    simplified="",
                    raw_response=response.content,
                    error="精简结果为空"
                )

            return SimplificationResult(
                success=True,
                original=viewpoint,
                simplified=simplified,
                raw_response=response.content
            )

        except Exception as e:
            logger.error(f"精简观点异常: {e}")
            logger.exception("详细错误信息")
            return SimplificationResult(
                success=False,
                original=viewpoint,
                simplified="",
                error=str(e)
            )

    def batch_simplify(
        self,
        viewpoints: List[tuple[str, str]]
    ) -> List[SimplificationResult]:
        """
        批量精简观点

        Args:
            viewpoints: (观点, 研究主体) 元组列表

        Returns:
            精简结果列表
        """
        results = []

        for vp, subject in viewpoints:
            result = self.simplify(vp, subject)
            results.append(result)

        return results