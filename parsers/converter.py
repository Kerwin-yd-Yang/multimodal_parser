"""
文档转换器

将各种格式的文档转换为图片
"""
import base64
import tempfile
import textwrap
import zipfile
import xml.etree.ElementTree as ET
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional, Set
from concurrent.futures import ThreadPoolExecutor, as_completed

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import get_config_instance
from parsers.core.logger import get_logger

logger = get_logger("converter")

# 线程安全的打印锁
print_lock = threading.Lock()


# 支持的文件类型
SUPPORTED_PDF = {".pdf"}
SUPPORTED_WORD = {".docx", ".doc"}
SUPPORTED_PPT = {".pptx", ".ppt"}
SUPPORTED_EXCEL = {".xlsx", ".xls"}
SUPPORTED_IMAGE = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}

ALL_SUPPORTED = SUPPORTED_PDF | SUPPORTED_WORD | SUPPORTED_PPT | SUPPORTED_EXCEL | SUPPORTED_IMAGE


class DocumentConverter:
    """文档转换器 - 将各种格式文档转换为图片（支持缓存）"""

    def __init__(self, executor: Optional[ThreadPoolExecutor] = None):
        """
        初始化转换器

        Args:
            executor: 线程池执行器（可选）
        """
        self.config = get_config_instance()
        self.concurrency = self.config.concurrency_config.get("convert_concurrency", 10)
        self.executor = executor or ThreadPoolExecutor(max_workers=self.concurrency)

    def convert_to_images(
        self,
        file_path: Path,
        output_dir: Optional[Path] = None,
        skip_existing: bool = True,
        existing_pages: Optional[Set[int]] = None,
        dpi: int = 300
    ) -> List[Dict[str, Any]]:
        """
        将文档转换为图片列表

        Args:
            file_path: 文件路径
            output_dir: 输出目录（可选）
            skip_existing: 是否跳过已存在的图片
            existing_pages: 已存在的页面索引集合
            dpi: 图片DPI

        Returns:
            图片信息列表 [{"base64": "...", "image_path": str, "width": int, "height": int, "page": int}]
        """
        # 设置输出目录
        if output_dir is None:
            output_dir = Path(tempfile.gettempdir()) / "doc_conversion" / file_path.stem

        output_dir.mkdir(parents=True, exist_ok=True)
        images_dir = output_dir / "images"
        images_dir.mkdir(parents=True, exist_ok=True)

        file_ext = file_path.suffix.lower()

        if file_ext in SUPPORTED_PDF:
            logger.debug(f"转换PDF: {file_path.name}")
            return self._convert_pdf(file_path, images_dir, skip_existing, existing_pages, dpi)

        elif file_ext in SUPPORTED_IMAGE:
            logger.debug(f"直接使用图片: {file_path.name}")
            return self._load_image(file_path, images_dir, skip_existing, existing_pages)

        elif file_ext in SUPPORTED_WORD:
            logger.debug(f"转换Word: {file_path.name}")
            return self._convert_word(file_path, images_dir, skip_existing, existing_pages, dpi)

        elif file_ext in SUPPORTED_EXCEL:
            logger.debug(f"转换Excel: {file_path.name}")
            return self._convert_excel(file_path, images_dir, skip_existing, existing_pages)

        else:
            raise ValueError(f"不支持的文件类型: {file_ext}")

    def _convert_pdf(
        self,
        file_path: Path,
        images_dir: Path,
        skip_existing: bool,
        existing_pages: Optional[Set[int]],
        dpi: int
    ) -> List[Dict[str, Any]]:
        """转换PDF为图片（支持缓存）"""
        import fitz  # PyMuPDF

        doc = fitz.open(str(file_path))
        page_count = len(doc)
        images_info = []

        logger.debug(f"PDF共有 {page_count} 页")

        def convert_page(page_index: int) -> Optional[Dict[str, Any]]:
            """转换单个PDF页面"""
            try:
                page_key = f"page_{page_index + 1:03d}"
                img_path = images_dir / f"{page_key}.png"

                # 检查是否跳过
                if skip_existing and existing_pages and (page_index + 1) in existing_pages:
                    if img_path.exists():
                        with print_lock:
                            logger.debug(f"使用缓存图片: {img_path}")
                        with open(img_path, "rb") as f:
                            img_bytes = f.read()
                        b64 = base64.b64encode(img_bytes).decode("utf-8")
                        return {
                            "page": page_index + 1,
                            "image_path": str(img_path),
                            "base64": b64
                        }

                # 生成新图片
                page = doc.load_page(page_index)
                mat = fitz.Matrix(dpi / 72, dpi / 72)
                pix = page.get_pixmap(matrix=mat)

                # 保存图片
                pix.save(str(img_path))

                # 获取base64
                img_bytes = pix.tobytes("png")
                b64 = base64.b64encode(img_bytes).decode("utf-8")

                with print_lock:
                    logger.debug(f"已生成图片: page {page_index + 1}")

                return {
                    "page": page_index + 1,
                    "image_path": str(img_path),
                    "base64": b64,
                    "width": pix.width,
                    "height": pix.height
                }

            except Exception as e:
                with print_lock:
                    logger.error(f"转换PDF页面 {page_index + 1} 失败: {e}")
                return None

        # 并发转换
        with ThreadPoolExecutor(max_workers=self.concurrency) as executor:
            future_to_page = {
                executor.submit(convert_page, i): i
                for i in range(page_count)
            }

            page_results = [None] * page_count
            for future in as_completed(future_to_page):
                page_index = future_to_page[future]
                try:
                    result = future.result()
                    if result:
                        page_results[page_index] = result
                except Exception as e:
                    logger.error(f"PDF页面 {page_index + 1} 处理异常: {e}")

        images_info = [r for r in page_results if r is not None]
        doc.close()

        logger.debug(f"PDF转换完成: 成功 {len(images_info)}/{page_count} 页")
        return images_info

    def _load_image(
        self,
        file_path: Path,
        images_dir: Path,
        skip_existing: bool,
        existing_pages: Optional[Set[int]]
    ) -> List[Dict[str, Any]]:
        """加载单张图片（支持缓存）"""
        # 目标路径
        target_img_path = images_dir / "page_001.png"

        # 检查是否跳过
        if skip_existing and existing_pages and 1 in existing_pages:
            if target_img_path.exists():
                with open(target_img_path, "rb") as f:
                    img_bytes = f.read()
                b64 = base64.b64encode(img_bytes).decode("utf-8")
                logger.debug(f"使用缓存图片: {target_img_path}")
                return [{
                    "page": 1,
                    "image_path": str(target_img_path),
                    "base64": b64
                }]

        # 读取原始图片
        from PIL import Image

        if not file_path.exists():
            raise FileNotFoundError(f"图片不存在: {file_path}")

        img = Image.open(file_path)

        # 转换为PNG并保存
        img.save(str(target_img_path))

        # 获取尺寸
        width, height = img.size

        # 转换为base64
        with open(target_img_path, "rb") as f:
            img_bytes = f.read()
        b64 = base64.b64encode(img_bytes).decode("utf-8")

        logger.debug(f"图片转换完成: {file_path}")

        return [{
            "page": 1,
            "image_path": str(target_img_path),
            "base64": b64,
            "width": width,
            "height": height
        }]

    def _convert_word(
        self,
        file_path: Path,
        images_dir: Path,
        skip_existing: bool,
        existing_pages: Optional[Set[int]],
        dpi: int
    ) -> List[Dict[str, Any]]:
        """转换Word为图片（docx2pdf优先）"""
        # 检查是否已有缓存
        if skip_existing and existing_pages and 1 in existing_pages:
            target_img_path = images_dir / "page_001.png"
            if target_img_path.exists():
                with open(target_img_path, "rb") as f:
                    img_bytes = f.read()
                b64 = base64.b64encode(img_bytes).decode("utf-8")
                logger.debug(f"使用缓存Word图片: {target_img_path}")
                return [{
                    "page": 1,
                    "image_path": str(target_img_path),
                    "base64": b64
                }]

        # 方法1: 优先使用 docx2pdf 转换为 PDF
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                import subprocess

                output_pdf = Path(temp_dir) / (file_path.stem + ".pdf")

                # 使用 docx2pdf 命令行工具转换
                cmd = [
                    'docx2pdf',
                    str(file_path),
                    str(output_pdf)
                ]

                try:
                    logger.debug("正在使用docx2pdf转换Word为PDF...")
                    result = subprocess.run(cmd, check=True, capture_output=True, timeout=30)

                    if output_pdf.exists():
                        logger.debug(f"Word已转为PDF（docx2pdf），现在转为图片（DPI: {dpi}）")
                        return self._convert_pdf(output_pdf, images_dir, False, None, dpi)
                    else:
                        raise RuntimeError("docx2pdf转换失败")

                except (subprocess.TimeoutExpired, FileNotFoundError) as e:
                    logger.warning(f"docx2pdf不可用，使用直接解析: {e}")
                    return self._convert_word_directly(file_path, images_dir)

                except Exception as e:
                    logger.warning(f"docx2pdf转换失败: {e}")
                    return self._convert_word_directly(file_path, images_dir)

        except Exception as e:
            logger.warning(f"Word转换失败，使用直接解析: {e}")
            return self._convert_word_directly(file_path, images_dir)

    def _convert_word_directly(
        self,
        word_path: Path,
        images_dir: Path
    ) -> List[Dict[str, Any]]:
        """直接将Word内容渲染为图片（支持表格）"""
        from PIL import Image, ImageDraw, ImageFont

        # 尝试直接解析 DOCX 的 ZIP 结构（优先，支持表格）
        try:
            extracted_content = self._extract_text_from_docx_zip(word_path)
        except Exception as e:
            logger.warning(f"直接解析DOCX失败，尝试python-docx: {e}")
            # Fallback到 python-docx
            paragraphs_text = []
            try:
                from docx import Document
                doc = Document(str(word_path))
                paragraphs_text = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            except Exception as e2:
                logger.warning(f"python-docx 读取失败: {e2}")
            extracted_content = paragraphs_text

        if not extracted_content:
            raise ValueError("无法从Word文件中提取任何内容")

        # 计算画布大小
        max_line_length = 0
        total_lines = 0

        # 统计内容
        for content in extracted_content:
            lines = self._split_text_lines(content, 80)
            total_lines += len(lines)
            for line in lines:
                max_line_length = max(max_line_length, len(line))

        # 动态调整画布大小（考虑表格可能比较宽）
        width = max(1920, min(3000, max_line_length * 12 + 200))
        height = max(1000, min(15000, total_lines * 30 + 200))

        img = Image.new('RGB', (width, height), color='white')
        draw = ImageDraw.Draw(img)

        try:
            font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 20)
        except:
            try:
                font = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 20)
            except:
                font = ImageFont.load_default()

        try:
            # 尝试获取等宽字体用于表格
            monofont = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 18)
        except:
            monofont = None

        y_offset = 40
        x_offset = 40

        # 绘制段落
        for para_text in extracted_content:
            # 如果包含表格标记，使用等宽字体渲染
            is_table = "[表格内容]" in para_text

            for line in self._split_text_lines(para_text, 180 if is_table else 80):
                draw.text((x_offset, y_offset), line, fill='black', font=monofont if is_table else font)
                y_offset += 24 if is_table else 30

            # 表格后加空行
            if is_table:
                y_offset += 20

        # 保存图片
        img_path = images_dir / "page_001.png"
        img.save(str(img_path))

        # 转为base64
        with open(img_path, 'rb') as f:
            img_bytes = f.read()
        b64 = base64.b64encode(img_bytes).decode("utf-8")

        logger.debug("Word直接转换完成: 1页")

        return [{
            "page": 1,
            "image_path": str(img_path),
            "base64": b64,
            "width": width,
            "height": height
        }]

    def _extract_text_from_docx_zip(self, word_path: Path) -> List[str]:
        """直接从 DOCX ZIP 结构中提取文本（包括表格和图片）"""
        extracted_content = []

        try:
            with zipfile.ZipFile(word_path, 'r') as zip_ref:
                # Word XML 命名空间
                namespaces = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}

                # 读取主文档
                try:
                    main_doc = zip_ref.read('word/document.xml')
                    root = ET.fromstring(main_doc)
                except KeyError:
                    raise ValueError("无法在 DOCX 文件中找到有效的文档内容")

                # 找到 body 元素
                body = root.find('.//w:body', namespaces)
                if body is None:
                    body = root

                # 遍历 body 下的子元素，按照顺序处理段落和表格
                for child in body:
                    tag = child.tag
                    # 移除命名空间前缀
                    if tag.startswith('{'):
                        tag = tag.split('}')[-1]

                    if tag == 'p':
                        # 处理段落
                        text = self._extract_text_from_paragraph(child, namespaces)
                        if text and text.strip():
                            extracted_content.append(text)

                    elif tag == 'tbl':
                        # 处理表格
                        table_text = self._extract_text_from_table(child, namespaces)
                        if table_text and table_text.strip():
                            extracted_content.append(table_text)

                # 如果没找到任何内容，fallback 到原始方法
                if not extracted_content:
                    logger.warning("使用fallback方法提取文本...")
                    return self._extract_text_fallback(root, namespaces)

                return extracted_content

        except Exception as e:
            logger.warning(f"直接解析 DOCX ZIP 失败: {e}")
            return []

    def _extract_text_from_paragraph(self, paragraph, namespaces) -> str:
        """从段落中提取文本"""
        texts = []
        for t_node in paragraph.findall('.//w:t', namespaces):
            if t_node.text:
                texts.append(t_node.text)
        return ''.join(texts)

    def _extract_text_from_table(self, table, namespaces) -> str:
        """从表格中提取文本，返回文本形式"""
        rows_data = []

        # 遍历表格行
        for tr in table.findall('w:tr', namespaces):
            row_cells = []
            # 遍历表格单元格
            for tc in tr.findall('w:tc', namespaces):
                cell_text = self._extract_text_from_paragraph(tc, namespaces)
                row_cells.append(cell_text.strip() if cell_text else '')

            # 只有行中有内容才添加
            if any(cell for cell in row_cells):
                rows_data.append(row_cells)

        if not rows_data:
            return ''

        # 计算每列的最大宽度
        max_cols = max(len(row) for row in rows_data) if rows_data else 0
        col_widths = [20] * max_cols  # 默认每列宽度
        for row in rows_data:
            for i, cell in enumerate(row):
                if i < max_cols:
                    # 中文按2字符计算，英文按1字符
                    cell_len = len(cell.encode('gbk', errors='ignore'))
                    col_widths[i] = max(col_widths[i], cell_len + 4)

        # 构建文本格式的表格
        # 表格边界字符串
        border_line = '+' + '+'.join('=' * w for w in col_widths[:max_cols]) + '+'

        result_lines = [border_line]

        for row_idx, row in enumerate(rows_data):
            # 确保每行的列数一致
            padded_row = row + [''] * (max_cols - len(row))

            # 构建行内容
            cells = []
            for i, cell in enumerate(padded_row[:max_cols]):
                # 格式化单元格内容，支持中文
                cells.append(' ' + cell.ljust(col_widths[i] - 2)[:col_widths[i] - 2] + ' ')

            result_lines.append('|' + '|'.join(cells) + '|')
            result_lines.append('+' + '+'.join('-' * w for w in col_widths[:max_cols]) + '+')

        # 添加表格说明
        result_str = '\n'.join(result_lines)
        return f"[表格内容]\n{result_str}"

    def _extract_text_fallback(self, root, namespaces) -> List[str]:
        """Fallback: 提取所有文本（保底方法）"""
        paragraphs = []

        # 提取文本
        for text_node in root.findall('.//w:t', namespaces):
            if text_node.text:
                paragraphs.append(text_node.text)

        # 将相邻段落合并
        merged = []
        current = ""
        for p in paragraphs:
            if len(p) > 0:
                current += p
                if len(current) > 100 or p.strip().endswith(('.', '。', '！', '!', '？', '?')):
                    merged.append(current)
                    current = ""

        if current:
            merged.append(current)

        return [p for p in merged if p.strip()]

    def _split_text_lines(self, text: str, max_chars: int) -> List[str]:
        """将长文本分割为多行"""
        lines = []
        for i in range(0, len(text), max_chars):
            lines.append(text[i:i+max_chars])
        return lines

    def _convert_excel(
        self,
        file_path: Path,
        images_dir: Path,
        skip_existing: bool,
        existing_pages: Optional[Set[int]]
    ) -> List[Dict[str, Any]]:
        """转换Excel为图片（直接使用openpyxl/xlrd）"""
        return self._convert_excel_directly(file_path, images_dir, skip_existing, existing_pages)

    def _convert_excel_directly(
        self,
        file_path: Path,
        images_dir: Path,
        skip_existing: bool,
        existing_pages: Optional[Set[int]]
    ) -> List[Dict[str, Any]]:
        """直接将Excel内容渲染为图片（降级方案）"""
        from PIL import Image, ImageDraw, ImageFont

        # 根据扩展名选择库
        if file_path.suffix.lower() == '.xls':
            try:
                import xlrd
                workbook = xlrd.open_workbook(str(file_path))
                sheet_names = workbook.sheet_names()
            except ImportError:
                raise ValueError("旧版Excel转换需要安装 xlrd: pip install xlrd")
        else:  # .xlsx
            try:
                from openpyxl import load_workbook
                workbook = load_workbook(str(file_path), read_only=True)
                sheet_names = workbook.sheetnames
            except ImportError:
                raise ValueError("Excel转换需要安装 openpyxl: pip install openpyxl")

        logger.debug(f"Excel共有 {len(sheet_names)} 个工作表")

        try:
            font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 16)
        except:
            try:
                font = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 16)
            except:
                font = ImageFont.load_default()

        def convert_sheet(sheet_index: int) -> Optional[Dict[str, Any]]:
            """转换单个工作表"""
            try:
                page_key = f"page_{sheet_index + 1:03d}"
                img_path = images_dir / f"{page_key}.png"

                # 检查是否跳过
                if skip_existing and existing_pages and (sheet_index + 1) in existing_pages:
                    if img_path.exists():
                        with open(img_path, "rb") as f:
                            img_bytes = f.read()
                        b64 = base64.b64encode(img_bytes).decode("utf-8")
                        logger.debug(f"使用缓存工作表: {img_path}")
                        return {
                            "page": sheet_index + 1,
                            "image_path": str(img_path),
                            "base64": b64
                        }

                # 读取工作表数据
                if file_path.suffix.lower() == '.xls':
                    sheet = workbook.sheet_by_index(sheet_index)
                    rows = []
                    for row_idx in range(sheet.nrows):
                        row = []
                        for col_idx in range(sheet.ncols):
                            cell_value = sheet.cell_value(row_idx, col_idx)
                            row.append(str(cell_value) if cell_value != '' else '')
                        rows.append(row)
                else:
                    sheet = workbook[sheet_names[sheet_index]]
                    rows = []
                    for row in sheet.iter_rows(values_only=True):
                        rows.append([str(cell) if cell is not None else '' for cell in row])

                if not rows:
                    logger.warning(f"工作表 {sheet_names[sheet_index]} 没有数据")
                    return None

                # 创建画布
                max_width = min(2000, max(800, len(max(rows, key=len)) * 10))
                line_height = 30
                header_height = 40
                height = min(10000, max(600, header_height + len(rows) * line_height))

                img = Image.new('RGB', (max_width, height), color='white')
                draw = ImageDraw.Draw(img)

                y_offset = 10
                x_offset = 10
                col_width = (max_width - 20) // len(rows[0]) if rows else 100

                # 绘制表格内容
                for row in rows:
                    x_pos = x_offset
                    for cell in row:
                        draw.text((x_pos, y_offset), str(cell), fill='black', font=font)
                        x_pos += col_width
                    y_offset += line_height

                # 保存图片
                img.save(str(img_path))

                # 转换为base64
                with open(img_path, 'rb') as f:
                    img_bytes = f.read()
                b64 = base64.b64encode(img_bytes).decode("utf-8")

                return {
                    "page": sheet_index + 1,
                    "image_path": str(img_path),
                    "base64": b64,
                    "width": max_width,
                    "height": height,
                    "sheet_name": sheet_names[sheet_index]
                }

            except Exception as e:
                logger.error(f"转换工作表 {sheet_index + 1} 失败: {e}")
                return None

        # 串行转换工作表
        images = []
        for i in range(len(sheet_names)):
            result = convert_sheet(i)
            if result:
                images.append(result)

        logger.debug(f"Excel转换完成: 成功 {len(images)}/{len(sheet_names)}个工作表")
        return images

    def __del__(self):
        """清理资源"""
        if hasattr(self, "executor"):
            self.executor.shutdown(wait=False)