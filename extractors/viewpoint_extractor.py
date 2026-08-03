"""
核心观点提取器

从Markdown内容提取研究主体、主体观点和品种情绪
"""
import json
import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from parsers.core.llm import LLMClient
from parsers.core.logger import get_logger
from config.content_prompts import VIEWPOINT_EXTRACTION_PROMPT
from utils.viewpoint_simplifier import ViewpointSimplifier

logger = get_logger("viewpoint_extractor")


@dataclass
class ViewpointExtractionResult:
    """观点提取结果"""
    # ===== 无默认值字段（必须在前面） =====
    success: bool
    filename: str
    viewpoints: List[Dict[str, str]]

    # ===== 有默认值字段（必须在后面） =====
    raw_response: Optional[str] = None
    error: Optional[str] = None
    raw_viewpoints: List[Dict[str, str]] = None  # 原始提取结果（未后处理）
    # 后处理统计
    filtered_count: int = 0
    split_count: int = 0
    unified_count: int = 0
    dedup_count: int = 0
    normalized_count: int = 0  # 情绪标准化数量
    simplified_count: int = 0  # 观点精简数量

    @property
    def count(self) -> int:
        """获取研究主体数量"""
        return len(self.viewpoints)


class ViewpointExtractor:
    """核心观点提取器"""

    def __init__(self, llm_client: Optional[LLMClient] = None):
        """
        初始化观点提取器

        Args:
            llm_client: LLM客户端，如果为None则创建新实例
        """
        self.llm_client = llm_client or LLMClient()
        logger.debug("核心观点提取器初始化完成")

    def extract(
        self,
        content: str,
        filename: str = "unknown",
        enable_post_process: bool = True,
        enable_filter: bool = True,
        enable_split: bool = True,
        enable_unify: bool = True,
        enable_dedup: bool = True,
        enable_tag_match: bool = True,
        enable_emotion_normalize: bool = True,
        enable_simplify: bool = True
    ) -> ViewpointExtractionResult:
        """
        提取核心观点

        Args:
            content: Markdown内容
            filename: 文件名
            enable_post_process: 是否启用后处理
            enable_filter: 是否启用过滤无效主体
            enable_split: 是否启用拆分复合主体
            enable_unify: 是否启用品种名称统一
            enable_dedup: 是否启用品种去重
            enable_tag_match: 是否启用tag_id匹配
            enable_emotion_normalize: 是否启用情绪标准化
            enable_simplify: 是否启用观点精简

        Returns:
            观点提取结果
        """
        if not content or not content.strip():
            return ViewpointExtractionResult(
                success=False,
                filename=filename,
                viewpoints=[],
                raw_viewpoints=[],
                error="内容为空"
            )

        # 截取内容（限制长度）
        max_length = 20000
        if len(content) > max_length:
            content = content[:max_length]
            logger.debug(f"内容已截取到 {max_length} 字符")

        # 构建提示词
        prompt = VIEWPOINT_EXTRACTION_PROMPT.format(
            filename=filename,
            content=content
        )

        try:
            # 调用LLM
            response = self.llm_client.chat([{"role": "user", "content": prompt}])

            if not response.success:
                logger.error(f"核心观点提取失败: {response.error}")
                return ViewpointExtractionResult(
                    success=False,
                    filename=filename,
                    viewpoints=[],
                    raw_viewpoints=[],
                    raw_response=response.content,
                    error=response.error
                )

            # 解析响应
            raw_viewpoints = self._parse_viewpoints_response(response.content)

            if not raw_viewpoints:
                logger.warning("核心观点提取结果为空")
                return ViewpointExtractionResult(
                    success=False,
                    filename=filename,
                    viewpoints=[],
                    raw_viewpoints=[],
                    raw_response=response.content,
                    error="未能提取到有效的核心观点"
                )

            logger.debug(f"核心观点提取成功，原始{len(raw_viewpoints)}个研究主体")

            # 后处理
            if enable_post_process:
                from utils.post_processor import PostProcessor
                post_processor = PostProcessor()
                post_result = post_processor.process_viewpoints(
                    raw_viewpoints,
                    enable_filter=enable_filter,
                    enable_split=enable_split,
                    enable_unify=enable_unify,
                    enable_dedup=enable_dedup,
                    enable_tag_match=enable_tag_match,
                    enable_emotion_normalize=enable_emotion_normalize
                )

                logger.debug(f"后处理完成，最终{len(post_result.viewpoints)}个研究主体")
                logger.debug(f"  过滤: {post_result.filtered_count}")
                logger.debug(f"  拆分: {post_result.split_count}")
                logger.debug(f"  统一: {post_result.unified_count}")
                logger.debug(f"  去重: {post_result.dedup_count}")

                # 观点精简
                simplified_count = 0
                if enable_simplify:
                    logger.debug("开始观点精简...")
                    simplifier = ViewpointSimplifier()

                    for vp in post_result.viewpoints:
                        original_view = vp.get("主体观点", "")
                        subject = vp.get("研究主体", "")

                        if original_view:
                            simplify_result = simplifier.simplify(original_view, subject)

                            if simplify_result.success:
                                vp["主体观点_原始"] = original_view
                                vp["主体观点"] = simplify_result.simplified
                                simplified_count += 1
                                logger.debug(f"  观点精简: {original_view[:30]}... -> {simplify_result.simplified}")
                            else:
                                logger.debug(f"  观点精简失败: {subject} - {simplify_result.error}")

                    logger.debug(f"观点精简完成，精简{simplified_count}个观点")

                return ViewpointExtractionResult(
                    success=True,
                    filename=filename,
                    viewpoints=post_result.viewpoints,
                    raw_viewpoints=raw_viewpoints,
                    raw_response=response.content,
                    filtered_count=post_result.filtered_count,
                    split_count=post_result.split_count,
                    unified_count=post_result.unified_count,
                    dedup_count=post_result.dedup_count,
                    normalized_count=getattr(post_result, 'normalized_count', 0),
                    simplified_count=simplified_count
                )
            else:
                # 不进行后处理
                return ViewpointExtractionResult(
                    success=True,
                    filename=filename,
                    viewpoints=raw_viewpoints,
                    raw_viewpoints=raw_viewpoints,
                    raw_response=response.content
                )

        except Exception as e:
            logger.error(f"核心观点提取异常: {e}")
            logger.exception("详细错误信息")
            return ViewpointExtractionResult(
                success=False,
                filename=filename,
                viewpoints=[],
                raw_viewpoints=[],
                error=str(e)
            )

    def _parse_viewpoints_response(self, response: str) -> List[Dict[str, str]]:
        """
        解析LLM响应，提取核心观点

        Args:
            response: LLM响应文本

        Returns:
            核心观点列表
        """
        try:
            # 清理响应
            cleaned = response.strip()

            # 移除可能的代码块标记
            cleaned = re.sub(r'```json\s*', '', cleaned)
            cleaned = re.sub(r'```\s*', '', cleaned)

            # 提取JSON
            json_start = cleaned.find('[')
            json_end = cleaned.rfind(']') + 1

            if json_start == -1 or json_end == 0:
                logger.warning("未找到JSON数组结构")
                return []

            json_str = cleaned[json_start:json_end]

            # 解析JSON
            data = json.loads(json_str)

            if not isinstance(data, list):
                logger.warning(f"响应不是数组类型: {type(data)}")
                return []

            # 验证并规范化数据
            viewpoints = []
            for item in data:
                if not isinstance(item, dict):
                    continue

                viewpoint = {
                    "研究主体": item.get("研究主体", "").strip(),
                    "主体观点": item.get("主体观点", "").strip(),
                    "品种情绪": item.get("品种情绪", "").strip()
                }

                # 验证必填字段
                if viewpoint["研究主体"] and viewpoint["主体观点"]:
                    viewpoints.append(viewpoint)

            return viewpoints

        except json.JSONDecodeError as e:
            logger.error(f"JSON解析失败: {e}")
            logger.debug(f"响应内容: {response[:500]}...")
            return []
        except Exception as e:
            logger.error(f"响应解析异常: {e}")
            return []
