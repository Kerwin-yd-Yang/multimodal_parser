"""
配置模块

统一管理所有配置相关文件
"""
from .config import get_config_instance, get_config, get_current_environment, set_environment, EnvironmentConfig

__all__ = [
    'get_config_instance',
    'get_config',
    'get_current_environment',
    'set_environment',
    'EnvironmentConfig',
]
