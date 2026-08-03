"""
日志模块
"""
import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional

# 使用config目录的配置
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from config import get_config_instance

def get_config_manager():
    """兼容接口"""
    return get_config_instance()

# 日志级别映射
LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}

# 格式化器
DETAILED_FORMAT = "%(asctime)s [%(levelname)s] [%(name)s] %(message)s"
SIMPLE_FORMAT = "[%(levelname)s] %(name)s - %(message)s"

# 已经创建的logger缓存
_loggers = {}


def _get_default_level() -> str:
    """从环境配置获取默认日志级别"""
    try:
        config = get_config_manager()
        return config.api_config.get("log_level", "info").upper()
    except Exception:
        return "INFO"


def get_logger(
    name: str = __name__,
    level: Optional[str] = None,
    log_file: Optional[str] = None,
    use_file: bool = True
) -> logging.Logger:
    """
    获取logger实例

    Args:
        name: logger名称
        level: 日志级别 (DEBUG/INFO/WARNING/ERROR/CRITICAL)
        log_file: 日志文件名（不含路径）
        use_file: 是否写入文件

    Returns:
        Logger实例
    """
    # 如果已存在，直接返回
    if name in _loggers:
        return _loggers[name]

    # 创建logger
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)  # 设置为最低级别，由handler控制

    # 清除已有的handler
    logger.handlers.clear()

    # 确定日志级别
    log_level_str = level or _get_default_level()
    log_level = LOG_LEVELS.get(log_level_str.upper(), logging.INFO)

    # 控制台handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_formatter = logging.Formatter(SIMPLE_FORMAT, datefmt="%H:%M:%S")
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

    # 文件handler
    if use_file:
        try:
            config = get_config_manager()
            logs_dir_str = config.path_config.get("logs_dir", "data/logs")
            logs_dir = Path(logs_dir_str) if isinstance(logs_dir_str, str) else logs_dir_str
            logs_dir.mkdir(parents=True, exist_ok=True)

            # 日志文件名
            if log_file is None:
                # 使用当前日期
                log_file = f"{datetime.now().strftime('%Y-%m-%d')}.log"
            elif not log_file.endswith('.log'):
                log_file = f"{log_file}.log"

            log_path = logs_dir / log_file

            # 文件handler
            file_handler = logging.FileHandler(log_path, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)  # 文件记录所有级别
            file_formatter = logging.Formatter(DETAILED_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")
            file_handler.setFormatter(file_formatter)
            logger.addHandler(file_handler)

        except Exception as e:
            # 文件logger创建失败不影响使用
            logger.warning(f"无法创建文件日志: {e}")

    # 缓存并返回
    _loggers[name] = logger
    return logger


def set_log_level(level: str) -> None:
    """
    设置全局日志级别

    Args:
        level: 日志级别 (DEBUG/INFO/WARNING/ERROR/CRITICAL)
    """
    log_level = LOG_LEVELS.get(level.upper(), logging.INFO)
    for logger in _loggers.values():
        logger.setLevel(log_level)
        for handler in logger.handlers:
            if isinstance(handler, logging.StreamHandler):
                handler.setLevel(log_level)


def clear_loggers() -> None:
    """清除所有logger（用于测试）"""
    global _loggers
    for logger in _loggers.values():
        logger.handlers.clear()
    _loggers.clear()


# 默认logger
default_logger = get_logger("multimodal_parser")
