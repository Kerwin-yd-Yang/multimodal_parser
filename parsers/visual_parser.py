"""

视觉解析引擎

使用大模型多模态能力对图片进行解析，生成Markdown内容
使用多线程并发调用
"""
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import get_config_instance
from parsers.core.llm import LLMClient
from parsers.core.logger import get_logger

logger = get_logger("visual_parser")


class VisualParserEngine:
    """多模态视觉解析引擎 - 使用多线程并发"""

    def __init__(self, llm_client: Optional[LLMClient] = None):
        """
        初始化视觉解析引擎

        Args:
            llm_client: LLM客户端，如果为None则创建新实例
        """
        self.config = get_config_instance()
        self.llm_client = llm_client or LLMClient()
        self.concurrency = self.config.concurrency_config.get("visual_concurrency", 15)

    def parse_image(
        self,
        image_info: Dict[str, Any],
        prompt: Optional[str] = None
    ) -> str:
        """
        用多模态模型解析单张图片

        Args:
            image_info: 图片信息字典，包含base64、width、height等
            prompt: 解析提示词（可选，有默认值）

        Returns:
            Markdown文本
        """
        page = image_info.get("page", "?")
        base64_data = image_info.get("base64", "")

        if not base64_data:
            logger.warning(f"页面{page}: 图片base64为空")
            return ""

        logger.debug(f"开始多模态解析页面{page}...")

        # 使用原始项目的默认提示词（来自 final_20260604/生产环境）
        if prompt is None:
            prompt = """你是一位专业的研报数据提取专家。
请仔细读取这张图片中的所有文字、表格和图表，并用**纯 Markdown 格式**输出。

输出要求：
- 使用合适的标题层级（# ## ###）
- 文字段落清晰分段，尽量保留原文意思
- 重点处理柱状图、折线图等图表：
  - 将图表完整转为 Markdown 表格
  - 表格应包含：品种/类别、具体数值（带单位）、同比或环比变化（带百分比、正负号或↑↓）
- 保留图表标题、图例和脚注
- **只输出纯 Markdown，不要添加任何解释文字、代码块标记或说明**
- 如果图片只包含简单的章节标题或页面分隔符，请明确输出相应内容

**重要：请直接输出 Markdown 内容，不要进行任何思考过程或解释。**"""

        try:
            message = {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{base64_data}"}
                    }
                ]
            }
            response = self.llm_client.chat([message])

            if response.success:
                logger.debug(f"页面{page}: 解析成功，{len(response.content)}字符")
                return response.content
            else:
                logger.error(f"页面{page}: 解析失败 - {response.error}")
                return ""

        except Exception as e:
            logger.error(f"页面{page}: 解析异常 - {e}")
            return ""

    def parse_images(
        self,
        images: List[Dict[str, Any]],
        prompt: Optional[str] = None
    ) -> List[str]:
        """
        多线程并发解析多张图片

        Args:
            images: 图片信息列表
            prompt: 解析提示词

        Returns:
            Markdown文本列表
        """
        logger.debug(f"开始并发视觉解析，共{len(images)}张图片，并发数: {self.concurrency}")

        # 创建线程池
        with ThreadPoolExecutor(max_workers=self.concurrency) as executor:
            # 提交所有任务
            future_to_index = {
                executor.submit(self.parse_image, img, prompt): i
                for i, img in enumerate(images, 1)
            }

            # 按原始顺序收集结果
            results = [None] * len(images)

            # 处理完成的任务
            for future in as_completed(future_to_index):
                index = future_to_index[future]
                try:
                    result = future.result()
                    results[index - 1] = result
                    if result:
                        logger.debug(f"图片{index}: {len(result)}字符")
                    else:
                        logger.warning(f"图片{index}: 解析失败")
                except Exception as e:
                    logger.error(f"图片{index}: 解析异常: {e}")
                    results[index - 1] = ""

        # 统计成功数量
        success_count = sum(1 for r in results if r)
        logger.debug(f"视觉解析完成，成功{success_count}/{len(images)}")

        return results

    def parse_and_merge(
        self,
        images: List[Dict[str, Any]],
        prompt: Optional[str] = None
    ) -> str:
        """
        视觉解析并合并结果

        Args:
            images: 图片信息列表
            prompt: 解析提示词

        Returns:
            合并后的Markdown文本
        """
        if not images:
            return ""

        results = self.parse_images(images, prompt)

        # 合并结果
        merged = "\n\n".join(filter(None, results))
        logger.debug(f"合并后总计: {len(merged)}字符")

        return merged