"""
内容提取模块

包含摘要提取、核心观点提取、核心内容提取等功能
"""
from .summary_extractor import SummaryExtractor
from .viewpoint_extractor import ViewpointExtractor
from .core_content_extractor import CoreContentExtractor, ContentFormatter

__all__ = [
    'SummaryExtractor',
    'ViewpointExtractor',
    'CoreContentExtractor',
    'ContentFormatter',
]
