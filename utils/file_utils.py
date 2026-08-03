"""
文件工具函数
"""
import base64
import logging
from pathlib import Path
from typing import Tuple, Optional

logger = logging.getLogger(__name__)

def image_to_base64(image_path: Path) -> str:
    """
    将图片文件转换为base64字符串

    Args:
        image_path: 图片路径

    Returns:
        base64编码的字符串
    """
    with open(image_path, "rb") as f:
        img_data = f.read()
    return base64.b64encode(img_data).decode("utf-8")


def get_image_size(image_path: Path) -> Tuple[int, int]:
    """
    获取图片尺寸

    Args:
        image_path: 图片路径

    Returns:
        (width, height) 元组
    """
    try:
        from PIL import Image

        with Image.open(image_path) as img:
            return img.size
    except ImportError:
        # 如果没有PIL，返回默认值
        logger.warning("未安装PIL/Pillow，无法准确获取图片尺寸")
        return (800, 600)


def text_to_image_base64(
    text: str,
    width: int = 800,
    height: int = 600,
    bg_color: str = "white",
    text_color: str = "black"
) -> str:
    """
    将文本转换为图片的base64

    Args:
        text: 文本内容
        width: 图片宽度
        height: 图片高度
        bg_color: 背景颜色
        text_color: 文字颜色

    Returns:
        base64编码的PNG图片
    """
    try:
        from PIL import Image, ImageDraw, ImageFont
        import io

        # 创建空白图片
        img = Image.new("RGB", (width, height), bg_color)
        draw = ImageDraw.Draw(img)

        # 尝试使用系统字体
        try:
            font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 16)
        except:
            font = ImageFont.load_default()

        # 在图上绘制文本（简化处理）
        y = 20
        for line in text.split("\n")[:50]:  # 限制行数
            draw.text((10, y), line, fill=text_color, font=font)
            y += 20
            if y > height - 20:
                break

        # 转为base64
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("utf-8")

    except ImportError:
        # 没有PIL，返回空
        logger.warning("未安装PIL/Pillow，无法将文本转换为图片")
        return ""


def ensure_dir(path: Path) -> Path:
    """
    确保目录存在

    Args:
        path: 目录路径

    Returns:
        路径本身
    """
    path.mkdir(parents=True, exist_ok=True)
    return path


def cleanup_files(pattern: str, directory: Optional[Path] = None) -> int:
    """
    清理匹配模式的文件

    Args:
        pattern: 文件匹配模式（如 "*.tmp"）
        directory: 目录，默认为当前目录

    Returns:
        删除的文件数量
    """
    dir_path = directory or Path(".")
    count = 0

    for file in dir_path.glob(pattern):
        try:
            file.unlink()
            count += 1
        except Exception:
            pass

    return count


def get_file_size_human(file_path: Path) -> str:
    """
    获取文件大小（人类可读格式）

    Args:
        file_path: 文件路径

    Returns:
        格式化的大小字符串（如 "1.5 MB"）
    """
    if not file_path.exists():
        return "不存在"

    size = file_path.stat().st_size
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024.0:
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} TB"


def is_text_file(file_path: Path) -> bool:
    """
    判断是否为文本文件

    Args:
        file_path: 文件路径

    Returns:
        是否为文本文件
    """
    try:
        with open(file_path, "rb") as f:
            chunk = f.read(1024)
        # 检查是否为可打印字符
        text_chars = bytes({7, 8, 9, 10, 12, 13, 27} | set(range(0x20, 0x100)) - {0x7f})
        return len(chunk) > 0 and all(byte in text_chars for byte in chunk)
    except Exception:
        return False
