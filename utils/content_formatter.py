"""
内容格式化模块

处理各种类型的content文本，去除HTML、广告等脏数据，提取干净纯文本
支持：HTML广告格式、纯文本格式、富文本HTML格式
"""
import re
from typing import Optional

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from parsers.core.logger import get_logger

logger = get_logger("content_formatter")


class ContentFormatter:
    """内容格式化器 - 将不同格式的content转换为统一的干净纯文本"""

    @staticmethod
    def detect_content_type(content: str) -> str:
        """
        检测内容类型

        Args:
            content: 原始content内容

        Returns:
            内容类型: 'html_ad' / 'rich_html' / 'text' / 'empty'
        """
        if not content or content.strip() == '':
            return 'empty'

        # 检测HTML广告格式（特定样式+PDF链接）
        if '<p style="line-height: 16px;">' in content and '.pdf' in content:
            return 'html_ad'

        # 检测富文本HTML格式（微信文章等）
        if '<div id="js_article"' in content or 'rich_media' in content:
            return 'rich_html'

        # 检测普通HTML格式
        if re.search(r'<[^>]+>', content):
            return 'html'

        return 'text'

    @staticmethod
    def format_html_ad(content: str) -> str:
        """
        格式化HTML广告内容（含PDF附件标题）

        Args:
            content: HTML广告格式content

        Returns:
            格式化后的纯文本
        """
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(content, 'html.parser')

            # 提取PDF标题作为标题
            pdf_title = None
            for a_tag in soup.find_all('a', href=True):
                href = a_tag.get('href', '')
                if '.pdf' in href:
                    title = a_tag.get_text(strip=True)
                    if title:
                        pdf_title = title
                        break

            # 提取文本内容
            text_content = soup.get_text(separator='\n', strip=True)

            # 清理多余空行
            lines = [line.strip() for line in text_content.split('\n') if line.strip()]
            cleaned_text = '\n'.join(lines)

            # 组合结果
            if pdf_title and cleaned_text:
                return f"# {pdf_title}\n\n{cleaned_text}"
            elif cleaned_text:
                return cleaned_text
            else:
                return content

        except ImportError:
            logger.warning("BeautifulSoup未安装，使用简单清理")
            # 回退：简单清理HTML标签
            cleaned = re.sub(r'<[^>]+>', '\n', content)
            lines = [line.strip() for line in cleaned.split('\n') if line.strip()]
            return '\n'.join(lines)
        except Exception as e:
            logger.error(f"HTML广告格式化失败: {e}")
            return content

    @staticmethod
    def format_html(content: str) -> str:
        """
        格式化普通HTML内容

        Args:
            content: HTML格式content

        Returns:
            格式化后的纯文本
        """
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(content, 'html.parser')

            # 提取标题（h1-h6）
            titles = []
            for tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                for title_tag in soup.find_all(tag):
                    title_text = title_tag.get_text(strip=True)
                    if title_text:
                        level = tag
                        titles.append(f"{level} {title_text}")

            # 提取段落文本
            paragraphs = []
            for p in soup.find_all('p'):
                p_text = p.get_text(strip=True)
                if p_text:
                    paragraphs.append(p_text)

            # 提取列表项
            list_items = []
            for li in soup.find_all('li'):
                li_text = li.get_text(strip=True)
                if li_text:
                    list_items.append(f"- {li_text}")

            # 组合内容
            result_parts = []

            # 先添加标题
            if titles:
                result_parts.extend(titles[:3])  # 最多保留3个标题

            # 添加段落（过滤太短的）
            for p in paragraphs:
                if len(p) > 10:  # 过滤太短的段落
                    result_parts.append(p)

            # 添加列表
            if list_items:
                result_parts.append("")
                result_parts.extend(list_items)

            return '\n\n'.join(result_parts) if result_parts else content

        except ImportError:
            logger.warning("BeautifulSoup未安装，使用简单清理")
            cleaned = re.sub(r'<[^>]+>', '\n', content)
            lines = [line.strip() for line in cleaned.split('\n') if line.strip() and len(line) > 5]
            return '\n\n'.join(lines)
        except Exception as e:
            logger.error(f"HTML格式化失败: {e}")
            return content

    @staticmethod
    def format_rich_html(content: str) -> str:
        """
        格式化富文本HTML内容（微信文章等）

        Args:
            content: 富文本HTML content

        Returns:
            格式化后的纯文本
        """
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(content, 'html.parser')

            # 提取标题
            title = None
            for tag in ['h1', 'h2', 'h3']:
                title_tag = soup.find(tag)
                if title_tag:
                    title = title_tag.get_text(strip=True)
                    break

            # 提取正文内容
            text_content = soup.get_text(separator='\n', strip=True)

            # 清理内容：过滤太短的行，合并多余空行
            lines = []
            for line in text_content.split('\n'):
                line = line.strip()
                # 过滤：必须有一定长度且不是纯符号
                if line and len(line) > 2 and not re.match(r'^[^\w一-鿿]+$', line):
                    lines.append(line)

            # 组合结果
            if title and lines:
                return f"# {title}\n\n" + '\n\n'.join(lines)
            elif lines:
                return '\n\n'.join(lines)
            else:
                return content

        except ImportError:
            logger.warning("BeautifulSoup未安装，使用简单清理")
            cleaned = re.sub(r'<[^>]+>', '\n', content)
            lines = [line.strip() for line in cleaned.split('\n') if line.strip() and len(line) > 2]
            return '\n\n'.join(lines)
        except Exception as e:
            logger.error(f"富HTML格式化失败: {e}")
            return content

    @staticmethod
    def format_text_content(content: str) -> str:
        """
        格式化纯文本内容

        Args:
            content: 纯文本格式content

        Returns:
            格式化后的纯文本
        """
        # 替换HTML换行标签和实体
        content = re.sub(r'<br\s*/?>', '\n', content)
        content = re.sub(r'&nbsp;', ' ', content)
        content = re.sub(r'&quot;', '"', content)
        content = re.sub(r'&apos;', "'", content)
        content = re.sub(r'&lt;', '<', content)
        content = re.sub(r'&gt;', '>', content)
        content = re.sub(r'&amp;', '&', content)

        # 清理多余的空行
        lines = []
        prev_empty = False

        for line in content.split('\n'):
            line = line.strip()
            if not line:
                if not prev_empty:
                    lines.append('')
                    prev_empty = True
            else:
                lines.append(line)
                prev_empty = False

        return '\n'.join(lines)

    @staticmethod
    def format_content(content: str, content_type: Optional[str] = None) -> str:
        """
        格式化内容（自动检测或指定类型）

        Args:
            content: 原始content
            content_type: 内容类型，为None时自动检测

        Returns:
            格式化后的干净纯文本
        """
        if not content or content.strip() == '':
            return ""

        # 自动检测类型（如果未指定）
        if content_type is None:
            content_type = ContentFormatter.detect_content_type(content)

        logger.debug(f"内容类型: {content_type}, 原长度: {len(content)}字符")

        # 根据类型调用对应方法
        if content_type == 'html_ad':
            result = ContentFormatter.format_html_ad(content)
        elif content_type == 'html':
            result = ContentFormatter.format_html(content)
        elif content_type == 'rich_html':
            result = ContentFormatter.format_rich_html(content)
        elif content_type == 'text':
            result = ContentFormatter.format_text_content(content)
        else:
            # 未知类型，简单清理
            result = ContentFormatter.format_text_content(content)

        logger.debug(f"格式化后长度: {len(result)}字符")
        return result


# 便捷函数
def clean_content(content: str, content_type: Optional[str] = None) -> str:
    """
    清理内容的便捷函数

    Args:
        content: 原始content
        content_type: 内容类型（可选）

    Returns:
        清理后的干净文本
    """
    return ContentFormatter.format_content(content, content_type)


def detect_type(content: str) -> str:
    """
    检测内容类型的便捷函数

    Args:
        content: 原始content

    Returns:
        内容类型
    """
    return ContentFormatter.detect_content_type(content)


__all__ = [
    'ContentFormatter',
    'clean_content',
    'detect_type',
]
