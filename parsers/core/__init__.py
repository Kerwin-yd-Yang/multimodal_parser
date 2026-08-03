"""
核心模块
"""
# 使用config目录的配置
from config import get_config_instance as get_config_manager
from .llm import LLMClient
from .logger import get_logger, set_log_level, clear_loggers

ENVIRONMENT = "local"  # 默认环境

__all__ = [
    "get_config_manager",
    "LLMClient",
    "get_logger",
    "set_log_level",
    "clear_loggers",
    "ENVIRONMENT",
]
