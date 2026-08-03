"""
多模态文档解析器API

支持多种文档格式（PDF、图片、Word、Excel等）解析，输出Markdown内容

启动: python api.py
接口: POST http://localhost:8010/parse
"""
import time
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl, field_validator

from config import get_config_instance
from config.output_config import filter_output, filter_subjects

def get_config_manager():
    """兼容接口"""
    return get_config_instance()
from parsers.core.llm import LLMClient
from parsers.core.logger import get_logger
from parsers.downloader import FileDownloader
from parsers.converter import DocumentConverter
from parsers.visual_parser import VisualParserEngine
from utils.content_formatter import ContentFormatter
from extractors import SummaryExtractor, ViewpointExtractor, CoreContentExtractor
from utils.emotion_analyzer import SentienceAnalyzer

logger = get_logger("api")

# ============================================================================
# FastAPI应用（异步）
# ============================================================================
app = FastAPI(
    title="多模态文档解析API",
    description="支持PDF、图片、Word、Excel等多种格式文档解析，输出Markdown内容",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# 请求/响应模型
# ============================================================================
class ParseRequest(BaseModel):
    # ===== 文档输入（二选一） =====
    url: Optional[HttpUrl] = None
    content: Optional[str] = None

    # ===== 元数据字段（必填） =====
    id: str                       # 报告ID
    title: str                    # 报告标题
    source_name: str              # 来源名称
    article_source: str           # 文章来源(1或2)
    publish_time: str             # 发布时间

    # ===== 观点后处理选项 =====
    enable_post_process: bool = True
    enable_viewpoint_filter: bool = True
    enable_viewpoint_split: bool = True
    enable_viewpoint_unify: bool = True
    enable_viewpoint_dedup: bool = True
    enable_viewpoint_tag_match: bool = True
    enable_viewpoint_emotion_normalize: bool = True
    enable_viewpoint_simplify: bool = True
    # 核心内容提取选项
    enable_core_content: bool = True

    @field_validator('url', mode='before')
    @classmethod
    def empty_str_to_none(cls, v):
        """将空字符串转为None，避免HttpUrl解析报错"""
        if isinstance(v, str) and v.strip() == '':
            return None
        return v

    @field_validator('content', mode='before')
    @classmethod
    def empty_content_to_none(cls, v):
        """将空字符串转为None"""
        if isinstance(v, str) and v.strip() == '':
            return None
        return v


class ParseResponse(BaseModel):
    # ===== 无默认值字段（必须在前面） =====
    success: bool
    processing_time: float

    # ===== 有默认值字段（必须在后面） =====
    error: Optional[str] = None

    # ===== 必填字段（对标生产环境） =====
    pdf_name: str = ""
    research_subjects: list = []
    summary: str = ""
    core_content: str = ""
    highlights: Optional[str] = None
    id: Optional[str] = None
    title: Optional[str] = None
    source_name: Optional[str] = None
    article_source: Optional[str] = None
    publish_time: Optional[str] = None

    # ===== 可选字段（multimodal_parser特有） =====
    markdown: str = ""
    file_type: Optional[str] = None
    # 后处理统计
    viewpoint_raw_count: int = 0
    viewpoint_filtered_count: int = 0
    viewpoint_split_count: int = 0
    viewpoint_unified_count: int = 0
    viewpoint_dedup_count: int = 0
    viewpoint_normalized_count: int = 0
    viewpoint_simplified_count: int = 0


# ============================================================================
# 文本转Markdown工具
# ============================================================================

def text_to_markdown(text: str) -> str:
    """
    将纯文本转换为Markdown格式

    规则：
    - 空行保持
    - 全大写的行作为标题（##）
    - 以数字+点+空格开头的作为列表项（-）
    - 短行（<50字符）且独立成行的作为标题
    - 其他行作为普通段落

    Args:
        text: 原始文本

    Returns:
        Markdown格式文本
    """
    if not text:
        return ""

    lines = text.split('\n')
    result = []
    consecutive_empty = 0

    for line in lines:
        stripped = line.strip()
        original_stripped = stripped

        # 空行处理
        if not stripped:
            consecutive_empty += 1
            if consecutive_empty <= 2:  # 最多保留2个连续空行
                result.append('')
            continue
        else:
            consecutive_empty = 0

        # 规则1: 全大写的行作为二级标题（排除标点和短行）
        if (len(stripped) >= 4 and len(stripped) <= 100 and
            stripped.isupper() and
            not any(c in stripped for c in '，。！？；："\'（）【】《》')):
            result.append(f"## {stripped}")
            continue

        # 规则2: 以数字+点+空格开头的作为列表项
        import re
        if re.match(r'^\d+\.\s+', stripped):
            result.append(f"- {stripped}")
            continue

        # 规则3: 以破折号、星号开头的作为列表项
        if stripped.startswith('- ') or stripped.startswith('* '):
            result.append(stripped)
            continue

        # 规则4: 短行（<50字符）且独立成行的作为标题（可能是章节标题）
        if (len(stripped) < 50 and
            not stripped.endswith('.') and
            not stripped.endswith('。') and
            not stripped.endswith('！') and
            not stripped.endswith('？')):
            result.append(f"## {stripped}")
            continue

        # 规则5: 其他行作为普通段落，去除多余空格
        result.append(stripped)

    # 清理末尾的空行
    while result and not result[-1]:
        result.pop()

    return '\n'.join(result)


# ============================================================================
# 字段映射工具
# ============================================================================

def map_viewpoint_to_production_format(vp: Dict[str, Any]) -> Dict[str, Any]:
    """
    将内部viewpoint格式转换为生产环境格式

    Args:
        vp: 内部格式的viewpoint

    Returns:
        生产环境格式的viewpoint
    """
    # 清理"预计，"为"预计"
    main_viewpoint = vp.get("主体观点_原始", "")
    if main_viewpoint:
        main_viewpoint = re.sub(r'预计[，,]\s*', '预计', main_viewpoint)

    simplified_viewpoint = vp.get("主体观点", "")

    # 获取情绪信息
    emotion = vp.get("品种情绪", "")
    emotion_normalized = SentienceAnalyzer.strip_emotion_number(emotion)
    emotion_code = SentienceAnalyzer.map_to_output_code(emotion)
    emotion_value = SentienceAnalyzer.map_to_output_code_number(emotion)

    return {
        "research_subject": vp.get("研究主体", ""),
        "research_subject_disambiguated": vp.get("研究主体_原始", ""),
        "main_viewpoint": main_viewpoint,
        "simplified_viewpoint": simplified_viewpoint,
        "sentiment": emotion_normalized,
        "sentiment_code": emotion_code,
        "sentiment_value": emotion_value,
        "tag_id": vp.get("tag_id", ""),
        "name_root": vp.get("name_root", "")
    }


def format_core_content_to_text(subjects: List[Dict[str, str]]) -> str:
    """
    将核心内容数组格式化为文本格式

    Args:
        subjects: 研究主体列表

    Returns:
        格式化后的文本
    """
    parts = []
    for subject in subjects:
        name = subject.get('研究主体', '')
        summary = subject.get('总结', '')
        logic = subject.get('主要研究逻辑', '')

        texts = []
        if name:
            texts.append(f"【{name}】")
        if summary:
            texts.append(summary)
        if logic:
            texts.append(logic)
        if texts:
            parts.append('\n'.join(texts))
    return '\n\n'.join(parts) if parts else ""


# ============================================================================
# 快捷函数
# ============================================================================

def _get_existing_pages(output_dir: Path) -> set:
    """
    获取已存在的页面索引

    Args:
        output_dir: 图片输出目录

    Returns:
        已存在的页面索引集合
    """
    existing_pages = set()
    images_dir = output_dir / "images"

    if images_dir.exists():
        for img_path in images_dir.glob("page_*.png"):
            # 从文件名中提取页码，如 page_001.png -> 1
            match = img_path.stem.replace("page_", "")
            if match.isdigit():
                existing_pages.add(int(match))

    return existing_pages


# ============================================================================
# 核心解析接口（异步）
# ============================================================================
@app.post("/parse", response_model=ParseResponse)
async def parse_document(request: ParseRequest) -> ParseResponse:
    """
    解析文档为Markdown

    异步接口，支持并发处理多个客户端请求，内部使用多线程处理单个文档

    Args:
        request: 包含url/content和元数据的请求

    Returns:
        解析结果，包含Markdown内容（根据output_config过滤）
    """
    start_time = time.time()
    content = request.content
    url = str(request.url) if request.url else None

    # 提取元数据
    report_id = request.id
    report_title = request.title
    source_name = request.source_name
    article_source = request.article_source
    publish_time = request.publish_time

    # 用于接收后处理统计的容器
    viewpoint_stats = {
        "raw_count": 0,
        "filtered_count": 0,
        "split_count": 0,
        "unified_count": 0,
        "dedup_count": 0,
        "normalized_count": 0,
        "simplified_count": 0
    }

    logger.info("=" * 80)
    logger.info(f"[开始] 文档解析请求")
    logger.info(f"  ID: {report_id}")
    logger.info(f"  标题: {report_title}")
    logger.info(f"  来源: {source_name}")
    logger.info(f"  来源类型: {article_source}")
    logger.info(f"  发布时间: {publish_time}")
    logger.info(f"  输入方式: {'URL' if url else 'Content'}")
    if url:
        logger.info(f"  URL: {url[:100]}...")
    else:
        logger.info(f"  Content长度: {len(content) if content else 0}字符")
    logger.info(f"  启用后处理: {request.enable_post_process}")
    logger.info(f"  过滤无效主体: {request.enable_viewpoint_filter}")
    logger.info(f"  拆分复合主体: {request.enable_viewpoint_split}")
    logger.info(f"  品种名称统一: {request.enable_viewpoint_unify}")
    logger.info(f"  品种去重: {request.enable_viewpoint_dedup}")
    logger.info(f"  tag_id匹配: {request.enable_viewpoint_tag_match}")
    logger.info(f"  情绪标准化: {request.enable_viewpoint_emotion_normalize}")
    logger.info(f"  观点精简: {request.enable_viewpoint_simplify}")
    logger.info(f"  核心内容: {request.enable_core_content}")
    logger.info("=" * 80)

    config = get_config_manager()
    max_workers = config.concurrency_config.get("visual_concurrency", 15)

    # 使用线程池并发处理（同步函数）
    def process_document():
        """同步处理文档，在线程中执行"""
        llm_client = LLMClient()
        downloader = FileDownloader()
        converter = DocumentConverter()
        visual_parser = VisualParserEngine(llm_client)

        markdown_content = ""
        file_type = None
        summary = ""
        viewpoints = []
        core_contents = []
        highlights = None
        core_content_text = ""

        try:
            # ========== 情况1: URL解析 ==========
            if url:
                logger.info("[步骤1] 下载文件...")
                download_result = downloader.download(url)

                if not download_result.success:
                    logger.error(f"  下载失败: {download_result.error}")
                    return ParseResponse(
                        success=False,
                        error=f"下载失败: {download_result.error}",
                        processing_time=time.time() - start_time
                    )

                file_path = download_result.file_path
                file_type = download_result.file_type
                filename = download_result.stem  # 用于提取器
                logger.info(f"  文件: {download_result.filename} ({file_type})")

                # ========== 情况1.1: 文本/PPT直接提取转换为Markdown ==========
                if download_result.text_content:
                    logger.info(f"[步骤2] 直接提取文本内容并转换为Markdown ({file_type})...")
                    markdown_content = text_to_markdown(download_result.text_content)
                    logger.info(f"  完成转换，原文本{len(download_result.text_content)}字符，Markdown{len(markdown_content)}字符")

                # ========== 情况1.2: 其他格式转图片进行视觉解析 ==========
                else:
                    logger.info("[步骤2] 转换为图片（支持缓存）...")

                    # 创建输出目录用于缓存图片
                    cache_dir = Path(config.path_config.get("cache_dir", "data/cache"))
                    output_dir = cache_dir / download_result.stem

                    # 获取已存在的页面（用于缓存跳过）
                    existing_pages = _get_existing_pages(output_dir)

                    images = converter.convert_to_images(
                        file_path,
                        output_dir=output_dir,
                        skip_existing=True,
                        existing_pages=existing_pages
                    )
                    logger.info(f"  转换完成，共{len(images)}张图片")

                    logger.info(f"[步骤3] 视觉解析 - 并发数: {max_workers}")
                    results = visual_parser.parse_images(images)

                    success_count = 0
                    for i, result in enumerate(results, 1):
                        if result:
                            logger.info(f"  图片{i}: {len(result)}字符")
                            success_count += 1
                        else:
                            logger.warning(f"  图片{i}: 解析失败")

                    markdown_content = "\n\n".join(filter(None, results))
                    logger.info(f"  解析完成: {success_count}/{len(images)}成功，{len(markdown_content)}字符")

            # ========== 情况2: Content直接输出 ==========
            elif content:
                logger.info("[步骤1] 直接使用Content内容")
                logger.info(f"  原始长度: {len(content)}字符")

                # 检测内容类型并格式化（去除HTML等脏数据）
                content_type = ContentFormatter.detect_content_type(content)
                logger.info(f"  内容类型: {content_type}")

                markdown_content = ContentFormatter.format_content(content, content_type)
                logger.info(f"  格式化后长度: {len(markdown_content)}字符")
                logger.info(f"  预览: {markdown_content[:200]}...")

                filename = "content"

            else:
                logger.error("[错误] url和content都不能为空")
                return ParseResponse(
                    success=False,
                    error="url和content必须提供一个",
                    processing_time=time.time() - start_time
                )

            # ========== 步骤: 并发提取摘要、核心观点和核心内容 ==========
            if markdown_content:
                logger.info("[步骤] 启动并发提取: 摘要 + 核心观点 + 核心内容")

                # 创建独立的LLM客户端用于提取
                summary_llm = LLMClient()
                viewpoint_llm = LLMClient()
                core_content_llm = LLMClient()

                # 创建提取器
                summary_extractor = SummaryExtractor(summary_llm)
                viewpoint_extractor = ViewpointExtractor(viewpoint_llm)
                core_content_extractor = CoreContentExtractor(core_content_llm)

                # 提取后处理选项到局部变量
                post_process_opts = {
                    'enable_post_process': request.enable_post_process,
                    'enable_filter': request.enable_viewpoint_filter,
                    'enable_split': request.enable_viewpoint_split,
                    'enable_unify': request.enable_viewpoint_unify,
                    'enable_dedup': request.enable_viewpoint_dedup,
                    'enable_tag_match': request.enable_viewpoint_tag_match,
                    'enable_emotion_normalize': request.enable_viewpoint_emotion_normalize,
                    'enable_simplify': request.enable_viewpoint_simplify,
                }

                # 用于存放核心内容
                core_contents = []

                # 定义提取函数
                def extract_summary():
                    """提取摘要（线程函数）"""
                    nonlocal summary
                    try:
                        logger.info("  [线程1] 开始提取摘要...")
                        result = summary_extractor.extract(markdown_content, filename)
                        if result.success:
                            summary = result.summary
                            logger.info(f"  [线程1] 摘要提取成功: {len(summary)}字符")
                        else:
                            logger.warning(f"  [线程1] 摘要提取失败: {result.error}")
                            summary = ""
                    except Exception as e:
                        logger.error(f"  [线程1] 摘要提取异常: {e}")
                        summary = ""

                def extract_viewpoints():
                    """提取核心观点（线程函数）"""
                    nonlocal viewpoints, viewpoint_stats
                    try:
                        logger.info("  [线程2] 开始提取核心观点...")
                        # 使用局部存储的后处理选项
                        result = viewpoint_extractor.extract(
                            markdown_content,
                            filename,
                            **post_process_opts
                        )
                        if result.success:
                            viewpoints = result.viewpoints
                            # 记录后处理统计
                            viewpoint_stats['raw_count'] = len(result.raw_viewpoints) if result.raw_viewpoints else len(viewpoints)
                            viewpoint_stats['filtered_count'] = result.filtered_count
                            viewpoint_stats['split_count'] = result.split_count
                            viewpoint_stats['unified_count'] = result.unified_count
                            viewpoint_stats['dedup_count'] = result.dedup_count
                            viewpoint_stats['normalized_count'] = result.normalized_count
                            viewpoint_stats['simplified_count'] = result.simplified_count
                            logger.info(f"  [线程2] 核心观点提取成功: {len(viewpoints)}个主体")
                            if result.raw_viewpoints:
                                logger.info(f"  [线程2] 原始提取{viewpoint_stats['raw_count']}个，后处理后{len(viewpoints)}个")
                                logger.info(f"  [线程2] 统计: 过滤{viewpoint_stats['filtered_count']} 拆分{viewpoint_stats['split_count']} 统一{viewpoint_stats['unified_count']} 去重{viewpoint_stats['dedup_count']} 情绪标准化{viewpoint_stats['normalized_count']} 精简{viewpoint_stats['simplified_count']}")
                        else:
                            logger.warning(f"  [线程2] 核心观点提取失败: {result.error}")
                            viewpoints = []
                    except Exception as e:
                        logger.error(f"  [线程2] 核心观点提取异常: {e}")
                        viewpoints = []

                # 第一阶段：并发执行摘要和观点提取（2个线程）
                logger.info("[步骤] 第一阶段：并发提取摘要和核心观点...")
                with ThreadPoolExecutor(max_workers=2) as executor:
                    future_summary = executor.submit(extract_summary)
                    future_viewpoints = executor.submit(extract_viewpoints)

                    # 等待两个任务完成
                    future_summary.result()
                    future_viewpoints.result()

                logger.info("[步骤] 第一阶段完成，摘要和核心观点已提取")

                # 第二阶段：串行执行核心内容提取（依赖观点结果）
                logger.info("[步骤] 第二阶段：提取核心内容...")
                try:
                    logger.info("  [线程3] 开始提取核心内容...")
                    # 使用已经提取并后处理后的研究主体列表
                    result = core_content_extractor.extract(
                        markdown_content,
                        filename,
                        research_subjects_list=viewpoints if viewpoints else None,
                        extract_highlights=True  # 提取研究亮点
                    )
                    if result.success:
                        core_contents = result.subjects
                        highlights = result.highlights or None
                        logger.info(f"  [线程3] 核心内容提取成功: {len(core_contents)}个主体")
                        if highlights:
                            logger.info(f"  [线程3] 研究亮点提取成功: {len(highlights)}字符")
                        else:
                            logger.info(f"  [线程3] 研究亮点提取结果为空")
                    else:
                        logger.warning(f"  [线程3] 核心内容提取失败: {result.error}")
                        core_contents = []
                        highlights = None
                except Exception as e:
                    logger.error(f"  [线程3] 核心内容提取异常: {e}")
                    core_contents = []
                    highlights = None

                logger.info("[步骤] 第二阶段完成，核心内容已提取")
                logger.info("[步骤] 所有提取任务完成")

            # ========== 格式化core_content为文本 ==========
            if core_contents:
                core_content_text = format_core_content_to_text(core_contents)

            # ========== 转换viewpoints为生产环境格式 ==========
            subjects_display = []
            for vp in viewpoints:
                subjects_display.append(map_viewpoint_to_production_format(vp))

            # ========== 使用title或id作为报告名称 ==========
            pdf_name = report_title or report_id or f"report_{int(time.time())}"

            logger.info("=" * 80)
            logger.info(f"[完成] 解析成功，耗时{time.time() - start_time:.2f}秒")
            logger.info(f"  Markdown长度: {len(markdown_content)}字符")
            logger.info(f"  摘要长度: {len(summary)}字符")
            logger.info(f"  核心观点数量: {len(viewpoints)}个 (原始{viewpoint_stats['raw_count']}个)")
            logger.info(f"  核心内容数量: {len(core_contents)}个")
            logger.info(f"  研究亮点: {'有' if highlights else '无'} ({len(highlights) if highlights else 0}字符)")
            logger.info(f"  统计: 过滤{viewpoint_stats['filtered_count']} 拆分{viewpoint_stats['split_count']} 统一{viewpoint_stats['unified_count']} 去重{viewpoint_stats['dedup_count']} 情绪标准化{viewpoint_stats['normalized_count']} 观点精简{viewpoint_stats['simplified_count']}")
            logger.info("=" * 80)

            # ========== 原始结果 ==========
            raw_result = ParseResponse(
                success=True,
                markdown=markdown_content,
                file_type=file_type,
                processing_time=time.time() - start_time,
                summary=summary,
                research_subjects=subjects_display,  # 生产环境格式
                core_content=core_content_text,  # 文本格式
                highlights=highlights,
                id=report_id,
                title=report_title,
                source_name=source_name,
                article_source=article_source,
                publish_time=publish_time,
                pdf_name=pdf_name,
                viewpoint_raw_count=viewpoint_stats['raw_count'],
                viewpoint_filtered_count=viewpoint_stats['filtered_count'],
                viewpoint_split_count=viewpoint_stats['split_count'],
                viewpoint_unified_count=viewpoint_stats['unified_count'],
                viewpoint_dedup_count=viewpoint_stats['dedup_count'],
                viewpoint_normalized_count=viewpoint_stats['normalized_count'],
                viewpoint_simplified_count=viewpoint_stats['simplified_count']
            )

            # ========== 根据output_config过滤输出 ==========
            filtered_result = filter_output(raw_result.model_dump())

            # ========== 保存结果到统一JSON文件 ==========
            try:
                # 按场景划分：data/api_output/ 存放API输出的JSON文件
                output_dir = Path("data/api_output")
                output_dir.mkdir(parents=True, exist_ok=True)

                # 使用固定的统一文件名
                filepath = output_dir / "api_results.json"

                # 准备要添加的记录
                record = {
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "id": report_id,
                    "title": report_title,
                    "result": filtered_result
                }

                # 读取现有数据（如果文件存在）
                all_data = {"results": []}
                if filepath.exists():
                    try:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            all_data = json.load(f)
                    except Exception as e:
                        logger.warning(f"[保存] 读取现有文件失败，将创建新文件: {e}")
                        all_data = {"results": []}

                # 追加新结果
                all_data["results"].append(record)
                all_data["total_count"] = len(all_data["results"])

                # 写回文件
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(all_data, f, ensure_ascii=False, indent=2)

                logger.info(f"[保存] 结果已追加到统一文件: {filepath} (总数: {all_data['total_count']})")
            except Exception as e:
                logger.warning(f"[保存] 保存结果失败: {e}")

            # ========== 调试输出JSON ==========
            logger.info(f"[出参] {json.dumps(filtered_result, ensure_ascii=False, indent=2)}")
            logger.info("=" * 80)

            return ParseResponse(**filtered_result)

        except Exception as e:
            logger.exception("[失败] 解析过程中发生异常")
            return ParseResponse(
                success=False,
                error=f"解析异常: {str(e)}",
                file_type=file_type,
                processing_time=time.time() - start_time
            )

    # 在线程池中执行处理，保持API异步
    loop = None
    try:
        import asyncio
        loop = asyncio.get_running_loop()
    except RuntimeError:
        pass

    if loop:
        # 在已存在的事件循环中，使用run_in_executor
        import concurrent.futures
        with ThreadPoolExecutor(max_workers=1) as executor:
            result = await loop.run_in_executor(executor, process_document)
            return result
    else:
        # 不存在事件循环，直接运行（测试场景）
        return process_document()


@app.get("/health")
async def health_check():
    """健康检查接口"""
    return {"status": "ok", "service": "multimodal_parser", "concurrency": "async_api_with_thread_pool"}


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": "多模态文档解析API",
        "version": "1.0.0",
        "architecture": "Async API + Thread Pool",
        "endpoints": {
            "parse": "/parse - 解析文档",
            "docs": "/docs - API文档",
            "health": "/health - 健康检查"
        }
    }


if __name__ == "__main__":
    import uvicorn
    config = get_config_manager()
    port = 8010
    host = "0.0.0.0"

    print("=" * 80)
    print("多模态文档解析API服务")
    print("=" * 80)
    print(f"环境: {config.environment}")
    print(f"监听地址: http://{host}:{port}")
    print(f"接口文档: http://localhost:{port}/docs")
    print(f"架构: 异步API + 线程池并发处理")
    print("=" * 80)

    uvicorn.run(app, host=host, port=port, log_level="info")
