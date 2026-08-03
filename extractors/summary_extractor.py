"""
摘要提取器

从Markdown内容生成摘要（150-200字）
"""
import json
import re
from typing import Optional
from dataclasses import dataclass

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from parsers.core.llm import LLMClient
from parsers.core.logger import get_logger
from config.content_prompts import SUMMARY_PROMPT

logger = get_logger("summary_extractor")


@dataclass
class SummaryExtractionResult:
    """摘要提取结果"""
    # ===== 无默认值字段（必须在前面） =====
    success: bool
    summary: str

    # ===== 有默认值字段（必须在后面） =====
    raw_response: Optional[str] = None
    error: Optional[str] = None


class SummaryExtractor:
    """摘要提取器"""

    def __init__(self, llm_client: Optional[LLMClient] = None):
        """
        初始化摘要提取器

        Args:
            llm_client: LLM客户端，如果为None则创建新实例
        """
        self.llm_client = llm_client or LLMClient()
        logger.debug("摘要提取器初始化完成")

    def extract(self, content: str, filename: str = "unknown") -> SummaryExtractionResult:
        """
        提取摘要

        Args:
            content: Markdown内容
            filename: 文件名（用于提示词）

        Returns:
            摘要提取结果
        """
        if not content or not content.strip():
            return SummaryExtractionResult(
                success=False,
                summary="",
                error="内容为空"
            )

        # 截取内容（限制长度）
        max_length = 20000
        if len(content) > max_length:
            content = content[:max_length]
            logger.debug(f"内容已截取到 {max_length} 字符")

        # 构建提示词
        prompt = SUMMARY_PROMPT.format(content=content)

        try:
            # 调用LLM
            response = self.llm_client.chat([{"role": "user", "content": prompt}])

            if not response.success:
                logger.error(f"摘要提取失败: {response.error}")
                return SummaryExtractionResult(
                    success=False,
                    summary="",
                    error=response.error
                )

            # 清理响应
            summary = response.content.strip()

            # 移除可能的标记
            summary = summary.replace("```", "").replace("摘要：", "").replace("摘要:", "")
            summary = summary.strip()

            if not summary:
                logger.warning("摘要提取结果为空")
                return SummaryExtractionResult(
                    success=False,
                    summary="",
                    raw_response=response.content,
                    error="摘要提取结果为空"
                )

            logger.debug(f"摘要提取成功，长度: {len(summary)}字符")
            logger.debug(f"摘要内容: {summary}")

            return SummaryExtractionResult(
                success=True,
                summary=summary,
                raw_response=response.content
            )

        except Exception as e:
            logger.error(f"摘要提取异常: {e}")
            return SummaryExtractionResult(
                success=False,
                summary="",
                error=str(e)
            )
