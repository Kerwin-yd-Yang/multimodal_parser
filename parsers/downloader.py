"""
文件下载器

支持从URL下载各种文件 - 同步版本配合多线程使用
"""
import time
import threading
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse, unquote
import re
import requests

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import get_config_instance
from parsers.core.logger import get_logger

logger = get_logger("downloader")


# 文件类型映射
FILE_TYPES: Dict[str, str] = {
    ".pdf": "pdf",
    ".docx": "word",
    ".doc": "word",
    ".pptx": "ppt",
    ".ppt": "ppt",
    ".xlsx": "excel",
    ".xls": "excel",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".gif": "image",
    ".bmp": "image",
    ".webp": "image",
    ".txt": "text",
}

# 可以直接提取文本的文件类型（不需要图片转换）
TEXT_EXTRACT_TYPES = {"text", "ppt", "word"}


@dataclass
class DownloadResult:
    """下载结果"""
    success: bool
    file_path: Optional[Path] = None
    filename: Optional[str] = None
    stem: Optional[str] = None  # 文件名不含扩展名
    file_type: Optional[str] = None
    text_content: Optional[str] = None
    error: Optional[str] = None
    size: int = 0


class FileDownloader:
    """文件下载器 - 同步配合多线程"""

    def __init__(self, executor: Optional[ThreadPoolExecutor] = None):
        """
        初始化下载器

        Args:
            executor: 线程池执行器（可选）
        """
        self.config = get_config_instance()
        self.executor = executor
        self.downloads_dir = Path(self.config.path_config.get("downloads_dir", "data/downloads"))
        self.downloads_dir.mkdir(parents=True, exist_ok=True)

    def _extract_ppt_text(self, file_path: Path) -> str:
        """
        从PPT文件中提取文本内容（chaspark_ai项目方式）

        Args:
            file_path: PPT文件路径

        Returns:
            提取的文本内容
        """
        try:
            from pptx import Presentation

            prs = Presentation(str(file_path))
            all_texts = []

            for slide_index in range(len(prs.slides)):
                slide = prs.slides[slide_index]
                slide_texts = []

                for shape in slide.shapes:
                    if shape.has_text_frame:
                        # 提取文本框内容
                        text = shape.text.strip()
                        if text:
                            slide_texts.append(text)

                # 将每页的文本组合
                if slide_texts:
                    all_texts.append(f"\n\n## 幻灯片 {slide_index + 1}\n\n")
                    all_texts.extend(slide_texts)

            return "\n".join(all_texts)

        except ImportError:
            logger.warning("python-pptx未安装，无法提取PPT文本")
            return ""
        except Exception as e:
            logger.error(f"提取PPT文本失败: {e}")
            return ""

    def _extract_word_text(self, file_path: Path) -> str:
        """
        从Word文件中提取文本内容（含表格）

        Args:
            file_path: Word文件路径

        Returns:
            提取的文本内容
        """
        try:
            import zipfile
            import xml.etree.ElementTree as ET

            with zipfile.ZipFile(file_path, 'r') as zip_ref:
                # 读取主文档
                try:
                    main_doc = zip_ref.read('word/document.xml')
                    root = ET.fromstring(main_doc)
                except KeyError:
                    logger.warning(f"无法在Word文件中找到有效内容: {file_path.name}")
                    return ""

                # Word XML 命名空间
                namespaces = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}

                # 找到 body 元素
                body = root.find('.//w:body', namespaces)
                if body is None:
                    body = root

                all_texts = []

                # 遍历 body 下的子元素，按照顺序处理段落和表格
                for child in body:
                    tag = child.tag
                    # 移除命名空间前缀
                    if tag.startswith('{'):
                        tag = tag.split('}')[-1]

                    if tag == 'p':
                        # 处理段落
                        text = self._extract_paragraph_text(child, namespaces)
                        if text and text.strip():
                            all_texts.append(text)

                    elif tag == 'tbl':
                        # 处理表格 - 转换为文本格式而不是Markdown
                        table_text = self._extract_table_to_text(child, namespaces)
                        if table_text and table_text.strip():
                            all_texts.append(table_text)

                return "\n\n".join(all_texts)

        except ImportError:
            logger.warning("缺少必要的库，无法提取Word文本")
            return ""
        except Exception as e:
            logger.error(f"提取Word文本失败: {e}")
            return ""

    def _extract_paragraph_text(self, paragraph, namespaces) -> str:
        """从段落中提取文本"""
        texts = []
        for t_node in paragraph.findall('.//w:t', namespaces):
            if t_node.text:
                texts.append(t_node.text)
        return ''.join(texts)

    def _extract_table_to_text(self, table, namespaces) -> str:
        """从表格中提取文本，返回文本格式（保留布局表格的结构）"""
        rows_data = []

        # 遍历表格行
        for tr in table.findall('w:tr', namespaces):
            row_cells = []
            # 遍历表格单元格
            for tc in tr.findall('w:tc', namespaces):
                cell_text = self._extract_paragraph_text(tc, namespaces)
                row_cells.append(cell_text.strip() if cell_text else '')

            # 只有行中有内容才添加
            if any(cell for cell in row_cells):
                rows_data.append(row_cells)

        if not rows_data:
            return ''

        # 检查是否是数据表格（有规律的行列）还是布局表格
        # 如果表格只有1列或2列，且第一列内容很短，可能是布局表格
        is_layout_table = False
        if len(rows_data) > 0 and len(rows_data[0]) <= 2:
            # 检查第一列的内容长度
            if len(rows_data[0]) >= 1:
                first_cell_len = len(rows_data[0][0])
                # 如果第一列很短（<10字符）且第二列很长，可能是布局
                if len(rows_data[0]) >= 2:
                    second_cell_len = len(rows_data[0][1])
                    if first_cell_len < 20 and second_cell_len > first_cell_len * 2:
                        is_layout_table = True

        # 如果是布局表格，直接连接所有文本
        if is_layout_table:
            combined = []
            for row in rows_data:
                for cell in row:
                    if cell:
                        combined.append(cell)
            return " ".join(combined)

        # 数据表格：转为简单的文本格式
        lines = []
        for row in rows_data:
            # 清理单元格内容，用空格分隔
            cleaned_row = " | ".join([cell.replace('\n', ' ').replace('\r', '') for cell in row if cell])
            lines.append(cleaned_row)

        return "\n".join(lines)

    def _detect_encoding(self, content: bytes) -> str:
        """
        检测文本编码

        Args:
            content: 文本字节内容

        Returns:
            编码名称
        """
        # 尝试常见编码
        encodings = ['utf-8', 'gbk', 'gb2312', 'gb18030', 'big5', 'latin-1']

        for encoding in encodings:
            try:
                decoded = content.decode(encoding)
                # 检查解码后是否有大量乱码字符
                if '�' not in decoded[:1000]:  # 没有替换字符
                    return encoding
            except (UnicodeDecodeError, LookupError):
                continue

        # 如果都失败，返回utf-8并忽略错误
        return 'utf-8'

    def _detect_file_type(self, filename: str, content_type: Optional[str] = None) -> str:
        """
        检测文件类型

        Args:
            filename: 文件名
            content_type: HTTP响应的Content-Type

        Returns:
            文件类型
        """
        # 先从扩展名判断
        suffix = Path(filename).suffix.lower()
        if suffix in FILE_TYPES:
            return FILE_TYPES[suffix]

        # 再从Content-Type判断
        if content_type:
            if "pdf" in content_type:
                return "pdf"
            elif "word" in content_type or "document" in content_type:
                return "word"
            elif "excel" in content_type or "spreadsheet" in content_type:
                return "excel"
            elif "image" in content_type:
                return "image"
            elif "text" in content_type or "plain" in content_type:
                return "text"

        return "unknown"

    def _rewrite_url(self, url: str) -> str:
        """
        根据配置规则改写URL（如内网域名替换）

        Args:
            url: 原始URL

        Returns:
            改写后的URL
        """
        rules = self.config.url_rewrite_config
        original_url = url
        for pattern, replacement in rules:
            if pattern in url:
                url = url.replace(pattern, replacement)
                logger.debug(f"URL已改写: {original_url[:100]} -> {url[:100]}")
                break
        return url

    def _try_download_with_retries(
        self, url: str, retry_config: dict,
        cancel_event: Optional[threading.Event] = None
    ) -> DownloadResult:
        """
        对单个URL进行带重试的下载

        Args:
            url: 下载URL
            retry_config: 重试配置
            cancel_event: 取消事件，当另一个URL已成功时提前退出重试

        Returns:
            DownloadResult对象
        """
        max_retries = retry_config.get("max_retries", 3)
        base_delay = retry_config.get("base_delay", 1.0)
        max_delay = retry_config.get("max_delay", 10.0)
        last_error = None

        for attempt in range(max_retries + 1):
            # 检查是否已被取消（另一个URL已经成功）
            if cancel_event and cancel_event.is_set():
                logger.debug(f"另一个URL已下载成功，取消当前重试: {url[:80]}...")
                return DownloadResult(
                    success=False,
                    error="已被取消：另一个URL已成功"
                )

            if attempt > 0:
                delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
                logger.debug(f"下载重试第{attempt}次，等待{delay:.1f}秒... (URL: {url[:80]})")
                time.sleep(delay)

            try:
                logger.debug(f"开始下载: {url[:100]}...")

                response = requests.get(url, timeout=120, stream=True)

                if response.status_code != 200:
                    last_error = f"HTTP {response.status_code}"
                    logger.debug(f"下载失败({attempt + 1}/{max_retries + 1}): {last_error}")
                    continue

                # 获取文件名
                content_disp = response.headers.get("Content-Disposition", "")
                filename = self._extract_filename(content_disp, url)

                # 检测文件类型
                content_type = response.headers.get("Content-Type")
                file_type = self._detect_file_type(filename, content_type)

                # 读取内容
                content = response.content
                size = len(content)

                # 保存文件并可能提取文本内容
                file_path = self.downloads_dir / filename
                file_path.write_bytes(content)
                logger.debug(f"文件已保存: {file_path} ({size} bytes, {file_type})")

                # 对于可以直接提取文本的文件类型，提取文本内容
                text_content = None
                if file_type in TEXT_EXTRACT_TYPES:
                    if file_type == "ppt":
                        text_content = self._extract_ppt_text(file_path)
                        if text_content:
                            logger.debug(f"PPT文本已提取: {len(text_content)}字符")
                    elif file_type == "word":
                        text_content = self._extract_word_text(file_path)
                        if text_content:
                            logger.debug(f"Word文本已提取: {len(text_content)}字符")
                    elif file_type == "text":
                        encoding = self._detect_encoding(content)
                        text_content = content.decode(encoding, errors="ignore")
                        logger.debug(f"文本文件已加载: {filename} ({size} bytes, 编码: {encoding})")

                return DownloadResult(
                    success=True,
                    file_path=file_path,
                    filename=filename,
                    stem=Path(filename).stem,
                    file_type=file_type,
                    text_content=text_content,
                    size=size
                )

            except requests.exceptions.Timeout:
                last_error = "下载超时"
                logger.debug(f"下载超时 (attempt {attempt + 1}/{max_retries + 1})")

            except requests.exceptions.RequestException as e:
                last_error = f"网络错误: {str(e)}"
                logger.debug(f"网络错误 (attempt {attempt + 1}/{max_retries + 1}): {e}")

            except Exception as e:
                last_error = f"未知错误: {str(e)}"
                logger.debug(f"未知下载错误 (attempt {attempt + 1}/{max_retries + 1}): {e}")

        return DownloadResult(
            success=False,
            error=last_error or "下载失败"
        )

    def download(self, url: str) -> DownloadResult:
        """
        从URL下载文件（多个候选URL并发竞争，先成功者胜出）

        Args:
            url: 文件URL

        Returns:
            DownloadResult对象
        """
        retry_config = self.config.retry_config

        # 构建候选URL列表：原始URL + 改写后的URL（如果不同）
        rewritten_url = self._rewrite_url(url)
        candidate_urls = [url]
        if rewritten_url != url:
            logger.debug(f"备选URL已生成: {rewritten_url[:100]}...")
            candidate_urls.append(rewritten_url)

        # 只有一个候选URL，直接串行下载
        if len(candidate_urls) == 1:
            return self._try_download_with_retries(candidate_urls[0], retry_config)

        # 多个候选URL，并发竞争，先成功者胜出
        cancel_event = threading.Event()
        logger.debug(f"并发竞争下载: {len(candidate_urls)}个候选URL同时尝试...")

        with ThreadPoolExecutor(max_workers=len(candidate_urls)) as executor:
            future_to_url = {
                executor.submit(
                    self._try_download_with_retries,
                    candidate_url,
                    retry_config,
                    cancel_event
                ): candidate_url
                for candidate_url in candidate_urls
            }

            last_failure = None
            for future in as_completed(future_to_url):
                result = future.result()
                if result.success:
                    # 通知其他线程停止重试
                    cancel_event.set()
                    winning_url = future_to_url[future]
                    logger.debug(f"竞速胜出: {winning_url[:100]}...")
                    return result
                else:
                    last_failure = result

        return DownloadResult(
            success=False,
            error=last_failure.error if last_failure else "所有候选URL均下载失败"
        )

    def _extract_filename(self, content_disp: str, url: str) -> str:
        """
        从Content-Disposition或URL中提取文件名

        Args:
            content_disp: Content-Disposition头
            url: 文件URL

        Returns:
            文件名
        """
        # 从Content-Disposition提取
        if content_disp:
            match = re.search(r'filename[*]?=["\']?([^"\'\s]+)["\']?', content_disp)
            if match:
                filename = match.group(1)
                # 处理UTF-8编码的文件名
                if filename.startswith("UTF-8''"):
                    filename = filename[7:]
                return filename

        # 从URL提取
        parsed = urlparse(url)
        filename = unquote(Path(parsed.path).name)

        # 确保有扩展名
        if not Path(filename).suffix:
            return f"file_{int(time.time())}.bin"

        return filename


# 快捷函数
def download_from_url(url: str) -> DownloadResult:
    """快捷下载函数"""
    downloader = FileDownloader()
    return downloader.download(url)
