"""
多模态文档解析器

支持多种文档格式的解析，输出Markdown内容

┌─────────────────────────────────────────────────────────┐
│                     文档解析流程                           │
└─────────────────────────────────────────────────────────┘

输入 (URL / Content)
    ↓
下载器 (Downloader)
    ↓
转换器 (Converter) → 图片列表
    ↓
视觉解析引擎 (VisualParserEngine) → Markdown内容
    ↓
输出 (Markdown)

支持的格式:
- PDF: .pdf
- 图片: .png, .jpg, .jpeg, .gif, .bmp, .webp
- Word: .docx, .doc
- Excel: .xlsx, .xls
- PPT: .pptx, .ppt
- 文本: .txt
"""

__version__ = "1.0.0"

from .parsers.downloader import FileDownloader, DownloadResult
from .parsers.converter import DocumentConverter
from .parsers.visual_parser import VisualParserEngine

__all__ = [
    "FileDownloader",
    "DownloadResult",
    "DocumentConverter",
    "VisualParserEngine",
]
