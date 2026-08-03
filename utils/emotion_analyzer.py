"""
情绪分析工具

用于提取、规范化和映射情绪标签
"""
import re
from typing import Optional


class SentienceAnalyzer:
    """情绪分析工具"""

    EMOTION_MAP = {
        "上涨": "1上涨",
        "偏好": "4震荡偏强",
        "上行": "1上涨",
        "走强": "4震荡偏强",
        "偏强": "4震荡偏强",
        "下跌": "2下跌",
        "偏弱": "5震荡偏弱",
        "下行": "2下跌",
        "下探": "2下跌",
        "走弱": "5震荡偏弱",
        "震荡": "3震荡运行",
        "持稳": "3震荡运行",
        "稳定": "3震荡运行",
        "盘整": "3震荡运行",
    }

    # 输出映射（中文代码 → 英文代码）
    OUTPUT_EMOTION_MAP = {
        "1上涨": "UP",
        "2下跌": "DOWN",
        "3震荡运行": "WORKING",
        "4震荡偏强": "WORKING_S",
        "5震荡偏弱": "WORKING_W",
    }

    # 数值映射（中文代码 → 纯数字）
    OUTPUT_EMOTION_CODE_MAP = {
        "1上涨": "1",
        "2下跌": "2",
        "3震荡运行": "3",
        "4震荡偏强": "4",
        "5震荡偏弱": "5",
    }

    @classmethod
    def extract_emotion(cls, text: str) -> str:
        """
        从文本中提取情绪标签

        Args:
            text: 文本内容

        Returns:
            情绪标签
        """
        text = text or ""

        # 检查是否包含已知的情绪关键词
        for keyword, tag in cls.EMOTION_MAP.items():
            if keyword in text:
                return tag

        # 默认返回震荡运行
        return "3震荡运行"

    @classmethod
    def normalize_emotion(cls, emotion: str) -> str:
        """
        规范化情绪标签

        Args:
            emotion: 原始情绪标签

        Returns:
            规范化后的情绪标签
        """
        emotion = emotion or ""

        # 如果已经是标准格式
        if any(x in emotion for x in ["1上", "2下", "3震", "4震", "5震"]):
            return emotion

        # 使用情绪分析提取
        return cls.extract_emotion(emotion)

    @classmethod
    def map_to_output_code(cls, emotion: str) -> str:
        """
        将情绪标签映射为输出代码（英文）

        Args:
            emotion: 标准化后的情绪标签（如"1上涨"）

        Returns:
            英文代码（如"UP"）
        """
        return cls.OUTPUT_EMOTION_MAP.get(emotion, emotion)

    @classmethod
    def map_to_output_code_number(cls, emotion: str) -> str:
        """
        将情绪标签映射为输出代码（纯数字）

        Args:
            emotion: 标准化后的情绪标签（如"1上涨"）

        Returns:
            数字代码（如"1"）
        """
        return cls.OUTPUT_EMOTION_CODE_MAP.get(emotion, emotion)

    @classmethod
    def strip_emotion_number(cls, emotion: str) -> str:
        """
        去除情绪标签中的数字前缀

        Args:
            emotion: 情绪标签（如"4震荡偏强"）

        Returns:
            去除数字后的情绪（如"震荡偏强"）
        """
        if not emotion:
            return emotion
        # 使用正则表达式去除开头的数字
        return re.sub(r'^\d+', '', emotion)

    @classmethod
    def normalize_and_map(
        cls,
        emotion: str,
        output_format: str = "code"
    ) -> tuple[str, str]:
        """
        规范化情绪标签并映射为输出格式

        Args:
            emotion: 原始情绪标签
            output_format: 输出格式 ("code"/"number"/"english")

        Returns:
            (规范化情绪, 映射后的输出)
        """
        normalized = cls.normalize_emotion(emotion)

        if output_format == "english":
            mapped = cls.map_to_output_code(normalized)
        elif output_format == "number":
            mapped = cls.map_to_output_code_number(normalized)
        else:  # code (default, use normalized format)
            mapped = normalized

        return normalized, mapped