"""
同步大模型客户端

支持多模态视觉解析能力，使用多线程并发调用
"""
import time
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests

# 使用根目录的配置和提示词
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config import get_config_instance

def get_config_manager():
    """兼容接口"""
    return get_config_instance()

from .logger import get_logger

logger = get_logger("llm")


@dataclass
class VisualParseResponse:
    """视觉解析响应结果"""
    content: str
    success: bool
    error: Optional[str] = None

    def __str__(self) -> str:
        return self.content if self.content else (self.error or "")


class LLMClient:
    """同步LLM客户端 - 支持多线程并发"""

    def __init__(self, executor: Optional[ThreadPoolExecutor] = None, model_name: Optional[str] = None):
        """
        初始化LLM客户端

        Args:
            executor: 线程池执行器
            model_name: 模型名称（默认使用配置中的CURRENT_MODEL）
        """
        self.config = get_config_manager()

        # 获取模型配置
        model_config = self.config.model_config

        self.model_name = model_name or model_config.get("model", "")
        self.url = model_config.get("url", "")
        self.model = model_config.get("model", "")
        self.api_key = model_config.get("api_key", "")
        self.timeout = model_config.get("timeout", 60)
        self.max_tokens = model_config.get("max_tokens", 8192)
        self.temperature = model_config.get("temperature", 0.0)
        self.enable_thinking = model_config.get("enable_thinking", False)

        # 线程池
        self.executor = executor

        # 构建请求头
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        # 构建API端点 - 直接使用配置的URL（不需要额外拼接 /chat/completions）
        self.api_url = self.url

        logger.debug(f"初始化LLM客户端: {self.model}")

    def chat(
        self,
        messages: List[Dict[str, Any]],
        **kwargs
    ) -> VisualParseResponse:
        """
        发起聊天请求

        Args:
            messages: 消息列表 [{"role": "user", "content": "..."}]
            **kwargs: 额外参数（temperature, max_tokens等）

        Returns:
            VisualParseResponse对象
        """
        retry_config = self.config.retry_config
        max_retries = retry_config.get("max_retries", 3)
        base_delay = retry_config.get("base_delay", 1.0)
        max_delay = retry_config.get("max_delay", 10.0)

        last_error = None

        for attempt in range(max_retries + 1):
            if attempt > 0:
                delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
                logger.debug(f"重试第{attempt}次，等待{delay:.1f}秒...")
                time.sleep(delay)

            try:
                response = requests.post(
                    self.api_url,
                    headers=self.headers,
                    json={
                        "model": self.model,
                        "messages": messages,
                        "temperature": kwargs.get("temperature", self.temperature),
                        "max_tokens": kwargs.get("max_tokens", self.max_tokens),
                        "enable_thinking": kwargs.get("enable_thinking", self.enable_thinking),
                        **{k: v for k, v in kwargs.items() if k not in ["temperature", "max_tokens", "enable_thinking"]}
                    },
                    timeout=self.timeout
                )

                if response.status_code != 200:
                    last_error = f"HTTP {response.status_code}: {response.text}"
                    logger.debug(f"请求失败({attempt + 1}/{max_retries + 1}): {last_error}")
                    continue

                result = response.json()
                content = result["choices"][0]["message"]["content"]

                logger.debug(f"响应内容长度: {len(content)}字符")
                return VisualParseResponse(content=content, success=True)

            except requests.exceptions.Timeout:
                last_error = "请求超时"
                logger.debug(f"请求超时 (attempt {attempt + 1}/{max_retries + 1})")

            except requests.exceptions.RequestException as e:
                last_error = f"网络错误: {str(e)}"
                logger.debug(f"网络错误 (attempt {attempt + 1}/{max_retries + 1}): {e}")

            except Exception as e:
                last_error = f"未知错误: {str(e)}"
                logger.debug(f"未知LLM错误 (attempt {attempt + 1}/{max_retries + 1}): {e}")

        # 所有重试都失败
        return VisualParseResponse(
            content="",
            success=False,
            error=last_error
        )

    def parse_image(
        self,
        image_base64: str,
        prompt: Optional[str] = None
    ) -> VisualParseResponse:
        """
        用多模态能力解析图片

        Args:
            image_base64: 图片的base64编码
            prompt: 解析提示词

        Returns:
            VisualParseResponse对象
        """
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

        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{image_base64}"
                        }
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ]
            }
        ]

        return self.chat(messages)
