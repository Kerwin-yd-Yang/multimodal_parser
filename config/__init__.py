"""
配置模块

统一管理所有配置相关文件
"""
from .config import get_config_instance, get_config, get_current_environment, set_environment, EnvironmentConfig
from .prompts import (
    COMPOUND_SUBJECT_EXTRACTION_PROMPT,
    VIEWPOINT_EXTRACTION_PROMPT,
    CORE_CONTENT_PROMPT,
    GENERAL_CORE_CONTENT_PROMPT,
    HIGHLIGHT_EXTRACTION_PROMPT,
    SUMMARY_PROMPT,
    SIMPLIFY_PROMPT,
    DEDUP_PROMPT,
    VIEWPOINT_REFINE_PROMPT,
)

__all__ = [
    'get_config_instance',
    'get_config',
    'get_current_environment',
    'set_environment',
    'EnvironmentConfig',
    'COMPOUND_SUBJECT_EXTRACTION_PROMPT',
    'VIEWPOINT_EXTRACTION_PROMPT',
    'CORE_CONTENT_PROMPT',
    'GENERAL_CORE_CONTENT_PROMPT',
    'HIGHLIGHT_EXTRACTION_PROMPT',
    'SUMMARY_PROMPT',
    'SIMPLIFY_PROMPT',
    'DEDUP_PROMPT',
    'VIEWPOINT_REFINE_PROMPT',
]
