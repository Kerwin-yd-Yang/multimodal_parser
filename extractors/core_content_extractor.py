"""
核心内容提取器

从研报内容中提取核心内容，按研究主体逐个分析，包括总结和研究逻辑
"""
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed

import sys
from pathlib import Path as CorePath
sys.path.insert(0, str(CorePath(__file__).parent.parent))

from parsers.core.llm import LLMClient
from parsers.core.logger import get_logger
from config.prompts import CORE_CONTENT_PROMPT, GENERAL_CORE_CONTENT_PROMPT, HIGHLIGHT_EXTRACTION_PROMPT

logger = get_logger("content_extractor")


@dataclass
class ContentExtractionResult:
    """核心内容提取结果"""
    success: bool
    filename: str
    subjects: List[Dict[str, str]]
    raw_response: Optional[str] = None
    error: Optional[str] = None
    highlights: Optional[str] = None

    @property
    def subjects_count(self) -> int:
        """获取研究主体数量"""
        return len(self.subjects)


class CoreContentExtractor:
    """核心内容提取器 - 按研究主体逐个分析"""

    def __init__(self, llm_client: Optional[LLMClient] = None):
        """
        初始化提取器

        Args:
            llm_client: LLM客户端，如果为None则创建新实例
        """
        self.llm_client = llm_client or LLMClient()
        logger.debug("核心内容提取器初始化完成")

    def _extract_one_subject(
        self,
        subject_name: str,
        content: str,
        max_len: int
    ) -> Optional[Dict[str, str]]:
        """
        为单个研究主体提取核心内容

        Args:
            subject_name: 研究主体名称
            content: 研报全文
            max_len: 最大内容长度

        Returns:
            该主体的核心内容字典，失败返回None
        """
        try:
            prompt = CORE_CONTENT_PROMPT.format(
                research_subject=subject_name,
                content=content[:max_len]
            )
            response = self.llm_client.chat([{"role": "user", "content": prompt}])

            if not response.success:
                logger.warning(f"  [{subject_name}] LLM调用失败: {response.error}")
                return None

            parsed = self._parse_core_content_response(
                response.content,
                subject_name=subject_name
            )
            if parsed:
                logger.debug(f"  [{subject_name}] 核心内容提取成功")
                return parsed[0]
            else:
                logger.warning(f"  [{subject_name}] 解析为空")
                return None

        except Exception as e:
            logger.error(f"  [{subject_name}] 提取异常: {e}")
            return None

    def extract(
        self,
        content: str,
        filename: str = "unknown",
        research_subjects_list: Optional[List[Dict[str, str]]] = None,
        extract_highlights: bool = True,
        max_length: Optional[int] = None
    ) -> ContentExtractionResult:
        """
        从内容中提取核心内容（按研究主体逐个分析）

        Args:
            content: 研报内容
            filename: 文件名
            research_subjects_list: 研究主体列表，逐个分析
            extract_highlights: 是否提取研究亮点
            max_length: 最大内容长度

        Returns:
            提取结果
        """
        if not content or not content.strip():
            return ContentExtractionResult(
                success=False,
                filename=filename,
                subjects=[],
                error="内容为空"
            )

        max_len = max_length or 20000

        # 提取研究主体名称列表
        subject_names = []
        if research_subjects_list:
            subject_names = [rs.get("研究主体", "") for rs in research_subjects_list if rs.get("研究主体")]
            # 去重保持顺序
            seen = set()
            subject_names = [s for s in subject_names if not (s in seen or seen.add(s))]

        if not subject_names:
            # 没有研究主体列表，用通用提取提示词
            logger.debug(f"核心内容提取: {filename}（无研究主体列表，通用提取）")
            try:
                prompt = GENERAL_CORE_CONTENT_PROMPT.format(content=content[:max_len])
                response = self.llm_client.chat([{"role": "user", "content": prompt}])
                if response.success:
                    subjects = self._parse_core_content_response(response.content)
                else:
                    return ContentExtractionResult(
                        success=False, filename=filename, subjects=[],
                        raw_response=response.content, error=response.error
                    )
            except Exception as e:
                return ContentExtractionResult(
                    success=False, filename=filename, subjects=[], error=str(e)
                )
        else:
            # 逐个研究主体并发分析
            logger.debug(f"核心内容提取: {filename}，{len(subject_names)}个研究主体逐个分析")
            subjects = []

            with ThreadPoolExecutor(max_workers=min(len(subject_names), 5)) as executor:
                futures = {
                    executor.submit(
                        self._extract_one_subject, name, content, max_len
                    ): name
                    for name in subject_names
                }
                for future in as_completed(futures):
                    name = futures[future]
                    try:
                        result = future.result()
                        if result:
                            subjects.append(result)
                    except Exception as e:
                        logger.error(f"  [{name}] 线程异常: {e}")

            # 按原始顺序排序
            name_order = {name: i for i, name in enumerate(subject_names)}
            subjects.sort(key=lambda s: name_order.get(s.get("研究主体", ""), 999))

        if not subjects:
            logger.warning("核心内容提取结果为空")
            return ContentExtractionResult(
                success=False,
                filename=filename,
                subjects=[],
                error="未能提取到有效的核心内容"
            )

        logger.debug(f"核心内容提取成功，共{len(subjects)}个研究主体")
        for i, subject in enumerate(subjects, 1):
            logger.debug(f"  主体{i}: {subject.get('研究主体', '')} (总结{len(subject.get('总结', ''))}字, 逻辑{len(subject.get('主要研究逻辑', ''))}字)")

        # 提取研究亮点
        highlights = None
        if extract_highlights and subjects:
            logger.debug("开始提取研究亮点...")
            raw_texts = "\n".join([
                f"【{s.get('研究主体', '')}】{s.get('总结', '')}"
                for s in subjects
            ])
            highlights = self._extract_highlights(content, raw_texts)
            if highlights:
                logger.debug(f"研究亮点提取成功: {len(highlights)}字符")
            else:
                logger.debug("研究亮点提取结果为空")

        return ContentExtractionResult(
            success=True,
            filename=filename,
            subjects=subjects,
            highlights=highlights
        )

    def _parse_core_content_response(
        self,
        response: str,
        subject_name: str = ""
    ) -> List[Dict[str, str]]:
        """
        解析核心内容响应（适配【xxx】格式的提示词输出）

        提示词要求输出格式如：
            【行情复盘】...内容...
            【基差仓单】...内容...
            【逻辑分析】...内容...
            【交易策略】...内容...
            【风险提示】...内容...

        Args:
            response: LLM响应文本
            subject_name: 当前分析的研究主体名称

        Returns:
            核心内容列表，含一个元素（研究主体 + 总结 + 主要研究逻辑）
        """
        import re

        try:
            cleaned = response.strip()
            cleaned = re.sub(r'```\w*\s*', '', cleaned)
            cleaned = re.sub(r'```\s*', '', cleaned)
            # 清理LLM输出的编号列表标记（如 "1.【", "2.【" 等，含跨行情况如 "5.\n【"）
            cleaned = re.sub(r'\d+\.\s*\n?(?=【)', '', cleaned)

            # 提取所有【xxx】段落
            parts = re.split(r'【(.+?)】', cleaned)

            if len(parts) <= 1:
                # 没有【】格式，将整个响应作为纯文本
                logger.debug("核心内容响应中没有【】段落，当作纯文本处理")
                return [{
                    "研究主体": subject_name,
                    "总结": cleaned[:400],
                    "主要研究逻辑": ""
                }]

            # parts[0] 是第一个【之前的文字（通常为空或序言），跳过
            # 之后交替: section_name, section_content
            sections = []
            skip_words = {"无", "暂无", "无相关内容", "无分析", "无数据", "无亮点", "没有", "无。", "暂无。"}
            skip_patterns = ["文中未", "原文未", "无相关", "报告未", "无明确", "未提供", "未涉及", "未说明", "未包含"]
            for i in range(1, len(parts), 2):
                title = parts[i].strip()
                body = parts[i + 1].strip() if i + 1 < len(parts) else ""
                # 清理body末尾残留的编号（如 "无\n4." → "无"）
                body = re.sub(r'\n\d+\.\s*$', '', body).strip()
                if not title or not body:
                    continue
                # 精确匹配 skip_words
                if body in skip_words:
                    continue
                # 模糊匹配 skip_patterns（body 包含这些关键词即为无效内容）
                if any(p in body for p in skip_patterns):
                    continue
                sections.append((title, body))

            if not sections:
                logger.debug("核心内容解析后无有效段落")
                return []

            # 按提示词的分类归入"总结"（事实/数据类）和"主要研究逻辑"（分析/策略类）
            summary_titles = {'行情复盘', '基差仓单', '重要资讯', '行情回顾', '核心结论', '数据印证'}
            logic_titles = {'逻辑分析', '交易策略', '风险提示', '关键驱动'}

            summary_parts = []
            logic_parts = []

            for title, body in sections:
                line = f"【{title}】{body}"
                if title in summary_titles:
                    summary_parts.append(line)
                elif title in logic_titles:
                    logic_parts.append(line)
                else:
                    # 未归类的都放入总结
                    summary_parts.append(line)

            result = {
                "研究主体": subject_name,
                "总结": "\n".join(summary_parts)[:500],
                "主要研究逻辑": "\n".join(logic_parts)[:500],
            }

            # 限制总长度
            total = len(result["总结"]) + len(result["主要研究逻辑"])
            if total > 800:
                excess = total - 800
                if len(result["主要研究逻辑"]) > len(result["总结"]):
                    result["主要研究逻辑"] = result["主要研究逻辑"][:-(excess + 1)] + "…"
                else:
                    result["总结"] = result["总结"][:-(excess + 1)] + "…"

            return [result]

        except Exception as e:
            logger.error(f"解析核心内容响应异常: {e}")
            logger.debug(f"响应内容: {response[:500]}...")
            return []

    @staticmethod
    def _subject_match(subject: str, allowed: str) -> bool:
        """
        判断两个研究主体名称是否匹配（用于模糊匹配）

        Args:
            subject: 提取的研究主体名称
            allowed: 允许的研究主体名称

        Returns:
            是否匹配
        """
        if not subject or not allowed:
            return False

        # 去除常见的前缀后缀
        clean_subject = subject.replace('沪', '').replace('期货', '').replace('主力', '').strip()
        clean_allowed = allowed.replace('沪', '').replace('期货', '').replace('主力', '').strip()

        # 检查是否包含核心词
        if clean_subject in clean_allowed or clean_allowed in clean_subject:
            return True

        return False

    def _extract_highlights(self, content: str, core_content: str) -> str:
        """
        提取研究亮点

        Args:
            content: 原始内容
            core_content: 已提取的核心内容

        Returns:
            研究亮点文本
        """
        import re

        # 截取内容（避免过长）
        if len(content) > 15000:
            content = content[:15000]
        if len(core_content) > 3000:
            core_content = core_content[:3000]

        prompt = HIGHLIGHT_EXTRACTION_PROMPT.format(
            content=content,
            core_content=core_content
        )

        try:
            response = self.llm_client.chat([{"role": "user", "content": prompt}])

            if not response.success:
                logger.error(f"研究亮点提取失败: {response.error}")
                return ""

            # 清理响应
            highlights = response.content.strip()

            # 去除思考过程标签
            think_match = re.search(r'<\|thinking\|>[\s\S]*?<\|/thinking\|>', highlights)
            if think_match:
                highlights = highlights.replace(think_match.group(), "").strip()

            # 去除代码块标记
            highlights = re.sub(r'^```[^\n]*\n?', '', highlights, flags=re.MULTILINE)
            highlights = re.sub(r'\n?```$', '', highlights)
            highlights = highlights.strip()

            # 去除Markdown格式符号
            highlights = re.sub(r'\*\*([^*]+)\*\*', r'\1', highlights)
            highlights = re.sub(r'\*([^*]+)\*', r'\1', highlights)
            highlights = re.sub(r'`([^`]+)`', r'\1', highlights)

            # 去除中英文、数字之间的空格
            highlights = re.sub(r'([a-zA-Z0-9])\s+([一-龥])', r'\1\2', highlights)
            highlights = re.sub(r'([一-龥])\s+([a-zA-Z0-9])', r'\1\2', highlights)

            # 去除方括号及其包裹的占位符内容
            highlights = re.sub(r'\[[^\]]*\]', '', highlights)

            # 如果只有"无"、"无亮点"、"没有"等字样，返回空字符串
            if highlights in ["无", "无亮点", "没有", "无相关内容", "无分析", "无数据", "无事实"]:
                return ""

            # 去除多余空行
            lines = [line.strip() for line in highlights.split('\n') if line.strip()]
            return '\n'.join(lines)

        except Exception as e:
            logger.error(f"提取研究亮点异常: {e}")
            return ""


class ContentFormatter:
    """核心内容格式化器"""

    @staticmethod
    def format_to_text(subjects: List[Dict[str, str]]) -> str:
        """
        格式化为核心内容文本

        Args:
            subjects: 研究主体列表

        Returns:
            格式化后的文本
        """
        lines = []

        for i, subject in enumerate(subjects, 1):
            if len(subjects) > 1:
                lines.append(f"【研究主体 {i}】")

            lines.append(f"研究主体：{subject.get('研究主体', '')}")
            lines.append(f"总结：{subject.get('总结', '')}")
            lines.append(f"主要研究逻辑：{subject.get('主要研究逻辑', '')}")

            if i < len(subjects):
                lines.append("")

        return '\n'.join(lines)