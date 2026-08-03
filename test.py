"""
多模态文档解析器 - 测试脚本（详细调试版）

功能：
1. 从 test/文件目录.xlsx 中读取原始URL
2. 调用API解析文档（支持必填元数据参数）
3. 将结果保存为对应的.md文件（使用title命名）
4. 详细的调试信息和进度显示

对标生产环境API参数：id, title, source_name, article_source, publish_time（必填）

Excel列名要求：
  必填列：title, url 或 content（至少一个）
  可选列：id, source_name, article_source, publish_time
"""
import sys
import time
import json
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime
import requests
import pandas as pd

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from config import get_config_instance as get_config_manager
from parsers.core.logger import get_logger

logger = get_logger("test_script")


# ============================================================================
# 颜色输出工具
# ============================================================================

class Colors:
    """ANSI颜色代码"""
    HEADER = '\033[95m'      # 紫色
    OKBLUE = '\033[94m'       # 蓝色
    OKCYAN = '\033[96m'       # 青色
    OKGREEN = '\033[92m'     # 绿色
    WARNING = '\033[93m'     # 黄色
    FAIL = '\033[91m'        # 红色
    ENDC = '\033[0m'         # 结束
    BOLD = '\033[1m'         # 加粗
    UNDERLINE = '\033[4m'    # 下划线

    @staticmethod
    def success(text):
        return f"{Colors.OKGREEN}{text}{Colors.ENDC}"

    @staticmethod
    def warning(text):
        return f"{Colors.WARNING}{text}{Colors.ENDC}"

    @staticmethod
    def error(text):
        return f"{Colors.FAIL}{text}{Colors.ENDC}"

    @staticmethod
    def info(text):
        return f"{Colors.OKBLUE}{text}{Colors.ENDC}"

    @staticmethod
    def header(text):
        return f"{Colors.HEADER}{text}{Colors.ENDC}"

    @staticmethod
    def bold(text):
        return f"{Colors.BOLD}{text}{Colors.ENDC}"


# ============================================================================
# 进度条显示
# ============================================================================

class ProgressBar:
    """进度条显示"""

    def __init__(self, total, width=50):
        self.total = total
        self.width = width
        self.current = 0

    def update(self, message=None):
        """更新进度条"""
        self.current += 1
        percent = self.current / self.total
        filled = int(self.width * percent)
        bar = '█' * filled + '░' * (self.width - filled)

        status = f"{self.current}/{self.total}"
        status_str = f"{Colors.info(status)} {Colors.bold(f'{percent:.1%}')}"

        if message:
            status_str += f" {Colors.warning(message)}"

        print(f"\r[{bar}] {status_str}", end='', flush=True)

        if self.current == self.total:
            print()  # 换行


# ============================================================================
# 文件处理
# ============================================================================

def load_test_urls(excel_path: Path = None) -> List[Dict[str, str]]:
    """
    从Excel文件加载测试URL列表

    Args:
        excel_path: Excel文件路径

    Returns:
        URL信息列表，包含url、content、title和元数据
    """
    if excel_path is None:
        excel_path = Path(__file__).parent / "test" / "文件目录.xlsx"

    if not excel_path.exists():
        logger.error(f"Excel文件不存在: {excel_path}")
        return []

    try:
        # 读取Excel文件
        df = pd.read_excel(excel_path)

        print(f"{Colors.header('📊 Excel文件信息:')}")
        print(f"  文件路径: {excel_path}")
        print(f"  总行数: {len(df)}")
        print(f"  列名: {', '.join(df.columns.tolist())}")
        print()

        # 确保列名正确
        # 必须有：title
        # 必须有：url 或 content（至少一个）
        if 'title' not in df.columns:
            logger.error(f"Excel文件缺少必要的列: title")
            return []

        if 'url' not in df.columns and 'content' not in df.columns:
            logger.error(f"Excel文件必须包含'url'或'content'列（至少一个）")
            return []

        # 必填列（API元数据）
        required_metadata_columns = ['id', 'source_name', 'article_source', 'publish_time']
        missing_metadata = [col for col in required_metadata_columns if col not in df.columns]
        if missing_metadata:
            logger.error(f"Excel文件缺少必要的元数据列: {', '.join(missing_metadata)}")
            return []

        # 提取URL信息
        urls = []
        for idx, row in df.iterrows():
            url = str(row['url']).strip() if 'url' in df.columns and pd.notna(row['url']) else None
            content = str(row['content']).strip() if 'content' in df.columns and pd.notna(row['content']) else None
            title = str(row['title']).strip()

            # 检查url和content至少有一个有值
            has_url = bool(url and url != 'nan')
            has_content = bool(content and content != 'nan')

            if not has_url and not has_content:
                logger.warning(f"跳过第{idx+1}行：url和content都为空")
                continue

            # 检查必填元数据是否有值
            id_val = str(row['id']).strip() if 'id' in df.columns and pd.notna(row['id']) else ''
            source_name = str(row['source_name']).strip() if 'source_name' in df.columns and pd.notna(row['source_name']) else ''
            article_source = str(row['article_source']).strip() if 'article_source' in df.columns and pd.notna(row['article_source']) else ''
            publish_time = str(row['publish_time']).strip() if 'publish_time' in df.columns and pd.notna(row['publish_time']) else ''

            missing_fields = []
            if not id_val:
                missing_fields.append('id')
            if not source_name:
                missing_fields.append('source_name')
            if not article_source:
                missing_fields.append('article_source')
            if not publish_time:
                missing_fields.append('publish_time')

            if missing_fields:
                logger.warning(f"跳过第{idx+1}行：缺少必填元数据字段: {', '.join(missing_fields)}")
                continue

            if title:
                url_info = {
                    'url': url if has_url else None,
                    'content': content if has_content else None,
                    'title': title,
                    'id': id_val,
                    'source_name': source_name,
                    'article_source': article_source,
                    'publish_time': publish_time,
                    'index': idx + 1  # 添加索引
                }

                urls.append(url_info)

        print(f"{Colors.success('✅')} 成功加载 {len(urls)} 个测试记录")
        print()

        return urls

    except Exception as e:
        logger.error(f"读取Excel文件失败: {e}")
        return []


def parse_document(api_url: str, url: str = None, content: str = None, metadata: Dict[str, str] = None, verbose: bool = True) -> Dict[str, Any]:
    """
    调用API解析文档

    Args:
        api_url: API接口地址
        url: 文档URL（与content二选一）
        content: 文档内容（与url二选一）
        metadata: 元数据字典 (id, title, source_name, article_source, publish_time)
        verbose: 是否显示详细信息

    Returns:
        解析结果字典
    """
    if metadata is None:
        metadata = {}

    try:
        # 检查url和content至少有一个有值
        has_url = bool(url and url != 'nan')
        has_content = bool(content and content != 'nan')

        if not has_url and not has_content:
            error_msg = "url和content必须至少提供一个"
            if verbose:
                print(f"  {Colors.error('❌')} {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "request_time": 0
            }

        # 构建请求数据（包含必填元数据）
        request_data = {
            "id": metadata.get('id', ''),
            "title": metadata.get('title', ''),
            "source_name": metadata.get('source_name', ''),
            "article_source": metadata.get('article_source', '1'),
            "publish_time": metadata.get('publish_time', '')
        }

        # 添加url或content
        if has_url:
            request_data["url"] = url
        if has_content:
            request_data["content"] = content

        if verbose:
            if has_url:
                print(f"  {Colors.info('📡')} 请求URL: {url[:80]}..." if len(url) > 80 else url)
            if has_content:
                print(f"  {Colors.info('📝')} 请求Content长度: {len(content)} 字符")
            print(f"  {Colors.info('📋')} 请求体:")
            print(f"    id: {metadata.get('id', '')}")
            print(f"    title: {metadata.get('title', '')}")
            print(f"    source_name: {metadata.get('source_name', '')}")
            print(f"    article_source: {metadata.get('article_source', '')}")
            print(f"    publish_time: {metadata.get('publish_time', '')}")
            print()

        start_time = time.time()
        response = requests.post(
            api_url,
            json=request_data,
            timeout=600  # 10分钟超时
        )
        elapsed_time = time.time() - start_time

        if verbose:
            print(f"  {Colors.info('⏱️')} 响应时间: {elapsed_time:.2f}秒")
            print(f"  {Colors.info('📊')} HTTP状态码: {response.status_code}")
            print()

        response.raise_for_status()
        result = response.json()

        if verbose:
            print(f"  {Colors.success('✅')} 解析成功")
            if result.get('success'):
                research_subjects_count = len(result.get('research_subjects', []))
                summary_length = len(result.get('summary', ''))
                core_content_length = len(result.get('core_content', ''))
                print(f"  {Colors.info('📊')} 研究主体数量: {research_subjects_count}")
                print(f"  {Colors.info('📊')} 摘要长度: {summary_length} 字符")
                print(f"  {Colors.info('📊')} 核心内容长度: {core_content_length} 字符")

                # 显示完整的JSON响应（格式化）
                print(f"  {Colors.header('📋 完整响应JSON:')}")
                try:
                    # 简化显示，隐藏空值字段
                    display_result = {k: v for k, v in result.items()
                                       if v is not None and v != "" and v != []}
                    json_str = json.dumps(display_result, ensure_ascii=False, indent=2)
                    # 截断过长的输出
                    lines = json_str.split('\n')
                    max_lines = 50  # 最多显示50行
                    if len(lines) > max_lines:
                        json_str = '\n'.join(lines[:max_lines]) + f"\n  ... (共{len(lines)}行，已截断)"
                    print(f"    {Colors.bold(json_str)}")
                except Exception as e:
                    print(f"  {Colors.warning('⚠️')} JSON格式化失败: {e}")
            print()

        # 添加请求时间
        result['request_time'] = elapsed_time
        return result

    except requests.exceptions.Timeout:
        error_msg = f"请求超时（超过600秒）"
        if verbose:
            print(f"  {Colors.error('❌')} {error_msg}")
        return {
            "success": False,
            "error": error_msg,
            "url": url,
            "content": content[:100] if content else None,
            "request_time": time.time() - start_time if 'start_time' in locals() else 0
        }
    except requests.exceptions.RequestException as e:
        error_msg = f"网络错误: {str(e)}"
        if verbose:
            print(f"  {Colors.error('❌')} {error_msg}")
        return {
            "success": False,
            "error": error_msg,
            "url": url,
            "content": content[:100] if content else None,
            "request_time": time.time() - start_time if 'start_time' in locals() else 0
        }
    except Exception as e:
        error_msg = f"未知错误: {str(e)}"
        if verbose:
            print(f"  {Colors.error('❌')} {error_msg}")
        return {
            "success": False,
            "error": error_msg,
            "url": url,
            "content": content[:100] if content else None,
            "request_time": time.time() - start_time if 'start_time' in locals() else 0
        }


def save_result(title: str, result: Dict[str, Any], output_dir: Path, verbose: bool = True):
    """
    保存解析结果到Markdown和JSON文件

    Args:
        title: 标题
        result: 解析结果
        output_dir: 输出目录
        verbose: 是否显示详细信息
    """
    # 生成输出文件名（使用title，扩展名为.md）
    # 清理title中的非法字符
    safe_title = title.replace('/', '-').replace('\\', '-').replace(':', '-').replace('*', '-').replace('?', '-').replace('"', '-').replace('<', '-').replace('>', '-').replace('|', '-')
    output_file = output_dir / f"{safe_title}.md"
    output_json_file = output_dir / f"{safe_title}.json"

    # 准备内容
    content = []

    # 添加文件信息
    content.append(f"# 解析结果: {title}")
    content.append("")
    content.append(f"**标题**: {title}")
    content.append(f"**文件类型**: {result.get('file_type', 'unknown')}")
    content.append(f"**解析状态**: {'✅ 成功' if result.get('success') else '❌ 失败'}")
    content.append(f"**处理耗时**: {result.get('processing_time', 0):.2f}秒")
    content.append(f"**请求耗时**: {result.get('request_time', 0):.2f}秒")

    # 添加元数据（如果存在）
    if result.get('id'):
        content.append(f"**报告ID**: {result['id']}")
    if result.get('title'):
        content.append(f"**报告标题**: {result['title']}")
    if result.get('source_name'):
        content.append(f"**来源名称**: {result['source_name']}")
    if result.get('article_source'):
        content.append(f"**文章来源**: {result['article_source']}")
    if result.get('publish_time'):
        content.append(f"**发布时间**: {result['publish_time']}")

    # 添加输入源信息
    if result.get('url'):
        content.append(f"**原始URL**: {result['url']}")
    if result.get('content'):
        content.append(f"**Content长度**: {len(result['content'])} 字符")

    content.append("")
    content.append("---")
    content.append("")

    # 添加错误信息（如果有）
    if not result.get('success'):
        content.append("## 错误信息")
        content.append("")
        content.append(f"```")
        content.append(result.get('error', '未知错误'))
        content.append(f"```")
        content.append("")

    # 添加解析摘要（如果存在）
    summary = result.get('summary', '')
    if summary:
        content.append("## 摘要")
        content.append("")
        content.append(summary)
        content.append("")

    # 添加核心观点（如果存在）
    research_subjects = result.get('research_subjects', [])
    if research_subjects:
        content.append("## 核心观点")
        content.append("")
        for i, subject in enumerate(research_subjects, 1):
            content.append(f"### {i}. {subject.get('research_subject', '未知主体')}")
            content.append(f"")
            content.append(f"**主观点**: {subject.get('main_viewpoint', '')}")
            content.append(f"**精简观点**: {subject.get('simplified_viewpoint', '')}")
            content.append(f"**情绪**: {subject.get('sentiment', '')} (代码: {subject.get('sentiment_value', '')})")
            content.append(f"**标签ID**: {subject.get('tag_id', '')}")
            content.append(f"**名称路径**: {subject.get('name_root', '')}")
            content.append("")

    # 添加核心内容（如果存在）
    core_content = result.get('core_content', '')
    if core_content:
        content.append("## 核心内容")
        content.append("")
        content.append(core_content)
        content.append("")

    # 添加研究亮点（如果存在）
    highlights = result.get('highlights', '')
    if highlights:
        content.append("## 研究亮点")
        content.append("")
        for line in highlights.split('\n'):
            content.append(f"- {line}")
        content.append("")

    # 添加Markdown内容（如果存在）
    markdown_content = result.get('markdown', '')
    if markdown_content:
        content.append("## 外部Markdown内容")
        content.append("")
        content.append(markdown_content)

    # 写入Markdown文件
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text("\n".join(content), encoding="utf-8")

    # 写入JSON文件（结构化输出）
    try:
        with open(output_json_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        if verbose:
            print(f"  {Colors.success('💾')} JSON结果已保存: {output_json_file}")
    except Exception as e:
        if verbose:
            print(f"  {Colors.warning('⚠️')} JSON保存失败: {e}")

    if verbose:
        print(f"  {Colors.success('💾')} Markdown结果已保存: {output_file}")
        print()


def display_content_preview(result: Dict[str, Any], max_chars: int = 500):
    """
    显示解析内容预览

    Args:
        result: 解析结果
        max_chars: 最大显示字符数
    """
    if not result.get('success'):
        return

    # 显示摘要预览
    summary = result.get('summary', '')
    if summary:
        print(f"  {Colors.header('📝 摘要预览:')}")
        preview = summary[:max_chars]
        if len(summary) > max_chars:
            preview += "...（还有更多）"
        print(f"    {Colors.bold(preview)}")
        print()

    # 显示研究主体预览
    research_subjects = result.get('research_subjects', [])
    if research_subjects:
        print(f"  {Colors.header('📊 研究主体预览:')}")
        print(f"    总数: {len(research_subjects)} 个")
        for i, subject in enumerate(research_subjects, 1):
            if i > 5:  # 最多显示5个
                break
            print(f"    {i}. {subject.get('research_subject', '')} - {subject.get('simplified_viewpoint', '')}")
        if len(research_subjects) > 5:
            print(f"    ... 还有 {len(research_subjects) - 5} 个")
        print()


# ============================================================================
# 主测试流程
# ============================================================================

def run_test(api_url: str = "http://127.0.0.1:8010/parse",
            excel_path: Path = None,
            output_dir: Path = None,
            verbose: bool = True,
            debug: bool = True):
    """
    运行测试

    Args:
        api_url: API接口地址
        excel_path: Excel文件路径
        output_dir: 输出目录
        verbose: 是否显示详细信息
        debug: 是否显示调试信息
    """
    # 打印标题
    print()
    print("=" * 80)
    print(f"{Colors.header('🔍 多模态文档解析器 - 测试脚本（详细调试版）')}")
    print("=" * 80)
    print()
    print(f"{Colors.bold('📋 配置信息:')}")
    print(f"  API地址: {api_url}")
    print(f"  Excel文件: {excel_path}")
    print(f"  输出目录: {output_dir}")
    print(f"  详细模式: {Colors.success('开启') if verbose else '关闭'}")
    print(f"  调试模式: {Colors.success('开启') if debug else '关闭'}")
    print()

    # 设置默认目录
    if excel_path is None:
        excel_path = Path(__file__).parent / "test" / "文件目录.xlsx"

    if output_dir is None:
        output_dir = Path(__file__).parent / "test" / "output"

    # 检查API是否可用
    print(f"{Colors.header('🔌 检查API服务...')}")
    try:
        health_response = requests.get("http://127.0.0.1:8010/health", timeout=5)
        if health_response.status_code == 200:
            health_data = health_response.json()
            print(f"  {Colors.success('✅')} API服务正常运行")
            print(f"  {Colors.info('📊')} 服务信息: {health_data}")
        else:
            print(f"  {Colors.warning('⚠️')} API服务响应异常: HTTP {health_response.status_code}")
    except Exception as e:
        print(f"  {Colors.error('❌')} API服务不可用: {e}")
        print(f"  {Colors.warning('💡')} 请先启动API服务: python api.py")
        return
    print()

    # 从Excel加载测试URL
    print(f"{Colors.header('📂 加载测试URL...')}")
    test_urls = load_test_urls(excel_path)
    if not test_urls:
        logger.error("没有找到测试URL")
        return

    # 显示数据输入类型统计
    input_type_counts = {
        'url': 0,
        'content': 0,
        'both': 0
    }
    for url_info in test_urls:
        has_url = bool(url_info.get('url'))
        has_content = bool(url_info.get('content'))
        if has_url and has_content:
            input_type_counts['both'] += 1
        elif has_url:
            input_type_counts['url'] += 1
        elif has_content:
            input_type_counts['content'] += 1

    print(f"{Colors.header('📊 数据源统计:')}")
    for input_type, count in sorted(input_type_counts.items()):
        if count > 0:
            print(f"  {Colors.bold(input_type)}: {count} 个")
    print()

    # 显示元数据覆盖情况
    metadata_coverage = {
        'id': 0,
        'title': 0,
        'source_name': 0,
        'article_source': 0,
        'publish_time': 0
    }

    for url_info in test_urls:
        for key in metadata_coverage.keys():
            if key in url_info:
                metadata_coverage[key] += 1

    print(f"{Colors.header('📊 元数据覆盖情况:')}")
    for key, count in metadata_coverage.items():
        status = Colors.success(f"{count}个") if count == len(test_urls) else Colors.error(f"{count}个 (缺失！)")
        print(f"  {Colors.bold(key)}: {status}")
    print()

    # 确认是否继续
    print(f"{Colors.warning('⚠️')} 将处理 {len(test_urls)} 个文件，是否继续？")
    print(f"  {Colors.bold('按 Enter 继续，Ctrl+C 取消...')}")
    try:
        input()
    except KeyboardInterrupt:
        print(f"\n{Colors.warning('⚠️')} 用户取消操作")
        return

    print()
    print(f"{Colors.header('🚀 开始处理...')}")
    print()

    # 创建进度条
    progress = ProgressBar(len(test_urls))

    # 统计信息
    stats = {
        "total": len(test_urls),
        "success": 0,
        "failed": 0,
        "by_format": {},  # 文件格式统计
        "by_error": {},
        "results": []
    }

    # 记录开始时间
    total_start_time = time.time()

    # 处理每个文件
    for i, url_info in enumerate(test_urls, 1):
        file_url = url_info.get('url')
        content = url_info.get('content')
        title = url_info['title']

        if verbose:
            print(f"{Colors.header(f'[{i}/{len(test_urls)}] 处理: {title}')}")
            if file_url:
                print(f"  {Colors.info('🔗')} URL: {file_url[:60]}..." if len(file_url) > 60 else f"  {Colors.info('🔗')} URL: {file_url}")
            if content:
                print(f"  {Colors.info('📝')} Content长度: {len(content)} 字符")

        # 准备元数据：Excel中的所有字段都是必填的
        metadata = {
            'id': url_info.get('id'),
            'title': title,
            'source_name': url_info.get('source_name'),
            'article_source': url_info.get('article_source'),
            'publish_time': url_info.get('publish_time')
        }

        if verbose:
            print(f"  {Colors.info('📋')} 元数据: id={metadata['id']}, title={metadata['title']}")

        print()

        # 调用API解析（支持url和content）
        result = parse_document(api_url, url=file_url, content=content, metadata=metadata, verbose=verbose)

        # 保存结果
        result["title"] = title
        result["url"] = file_url
        result["content"] = content

        # 添加文件格式信息
        if file_url:
            # 从URL中提取文件扩展名
            url_path = Path(file_url)
            file_format = url_path.suffix.lower().replace('.', '')
        else:
            # content方式默认为txt
            file_format = 'txt'
        result["file_format"] = file_format
        stats["results"].append(result)

        # 更新统计
        if result.get("success"):
            stats["success"] += 1
            file_format = result.get('file_format', '')
            stats["by_format"][file_format] = stats["by_format"].get(file_format, 0) + 1

            if verbose:
                print(f"  {Colors.success('✅')} 解析成功")
                print(f"  {Colors.info('⏱️')} 解析耗时: {result.get('processing_time', 0):.2f}秒")
                print(f"  {Colors.info('⏱️')} 请求耗时: {result.get('request_time', 0):.2f}秒")
                print(f"  {Colors.header('📋 完整出参JSON:')}")
                try:
                    # 简化显示，过滤掉过长的markdown字段
                    display_result = result.copy()
                    if 'markdown' in display_result and display_result['markdown']:
                        markdown_len = len(display_result['markdown'])
                        display_result['markdown'] = f"[已截断，共{markdown_len}字符]"
                    if 'content' in display_result and display_result['content']:
                        content_len = len(display_result['content'])
                        display_result['content'] = f"[已截断，共{content_len}字符]"

                    json_str = json.dumps(display_result, ensure_ascii=False, indent=2)
                    print(f"    {Colors.bold(json_str)}")
                except Exception as e:
                    print(f"  {Colors.warning('⚠️')} JSON格式化失败: {e}")
                display_content_preview(result, max_chars=500)
        else:
            stats["failed"] += 1
            error_msg = result.get('error', '未知错误')
            stats["by_error"][error_msg] = stats["by_error"].get(error_msg, 0) + 1

            if verbose:
                print(f"  {Colors.error('❌')} 解析失败")
                print(f"  {Colors.error('💥')} 错误信息: {error_msg}")
                print(f"  {Colors.info('⏱️')} 请求耗时: {result.get('request_time', 0):.2f}秒")
                print(f"  {Colors.header('📋 完整出参JSON:')}")
                try:
                    json_str = json.dumps(result, ensure_ascii=False, indent=2)
                    print(f"    {Colors.bold(json_str)}")
                except Exception as e:
                    print(f"  {Colors.warning('⚠️')} JSON格式化失败: {e}")
                print()

        # 保存结果到文件
        save_result(title, result, output_dir, verbose=verbose)

        # 更新进度条
        progress.update(f"{title[:30]}..." if len(title) > 30 else title)

        # 分隔符
        if verbose and i < len(test_urls):
            print()

    # 计算总耗时
    total_elapsed_time = time.time() - total_start_time

    # 输出统计信息
    print()
    print("=" * 80)
    print(f"{Colors.header('📊 测试结果统计')}")
    print("=" * 80)
    print(f"{Colors.bold('📈 总体统计:')}")
    print(f"  总文件数: {stats['total']} 个")
    print(f"  成功: {Colors.success(str(stats['success']))} 个")
    print(f"  失败: {Colors.error(str(stats['failed']))} 个")
    success_rate = stats['success'] / stats['total'] * 100 if stats['total'] > 0 else 0
    print(f"  成功率: {Colors.success(f'{success_rate:.1f}%' if success_rate >= 90 else Colors.warning(f'{success_rate:.1f}%'))}")
    print(f"  总耗时: {Colors.bold(f'{total_elapsed_time:.2f}秒')} ({total_elapsed_time/60:.1f}分钟)")
    print()

    # 按文件格式统计
    if stats['by_format']:
        print(f"{Colors.bold('📁 按文件格式统计:')}")
        for fmt, count in sorted(stats['by_format'].items()):
            print(f"  {Colors.bold(fmt.upper())}: {count} 个")
        print()

    # 按错误统计
    if stats['by_error']:
        print(f"{Colors.bold('❌ 按错误类型统计:')}")
        for error_msg, count in sorted(stats['by_error'].items(), key=lambda x: -x[1]):
            print(f"  {Colors.bold(str(count))} 次: {error_msg}")
        print()

    # 输出详细信息
    if stats["failed"] > 0:
        print(f"{Colors.header('❌ 失败的文件列表:')}")
        for result in stats["results"]:
            if not result.get("success"):
                print(f"  {Colors.error(result.get('title', '未知'))}")
                print(f"    错误: {result.get('error', '未知错误')}")
        print()

    # 保存统计报告
    report_file = output_dir / "test_report.txt"
    report_lines = [
        "测试报告",
        "=" * 80,
        f"测试时间: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"API地址: {api_url}",
        f"Excel文件: {excel_path}",
        f"输出目录: {output_dir}",
        "",
        "总体统计",
        "-" * 40,
        f"总计文件: {stats['total']}",
        f"成功: {stats['success']}",
        f"失败: {stats['failed']}",
        f"成功率: {stats['success'] / stats['total'] * 100:.1f}%",
        f"总耗时: {total_elapsed_time:.2f}秒 ({total_elapsed_time/60:.1f}分钟)",
        "",
        "按文件格式统计",
        "-" * 40,
    ]

    for fmt, count in sorted(stats['by_format'].items()):
        report_lines.append(f"{fmt.upper()}: {count} 个")

    report_lines.extend([
        "",
        "按错误类型统计",
        "-" * 40,
    ])

    for error_msg, count in sorted(stats['by_error'].items(), key=lambda x: -x[1]):
        report_lines.append(f"{count} 次: {error_msg}")

    report_lines.extend([
        "",
        "详细结果",
        "-" * 80,
    ])

    for i, result in enumerate(stats["results"], 1):
        title = result.get('title', '未知')
        file_format = result.get('file_format', '')
        status = "✅" if result.get('success') else "❌"
        time_str = f"{result.get('processing_time', 0):.2f}s"
        error_msg = result.get('error', '')

        if result.get('success'):
            research_count = len(result.get('research_subjects', []))
            format_str = f"[{file_format}]" if file_format else ""
            report_lines.append(f"{i:3d}. {status} {title} {format_str} ({time_str}) - {research_count}个主体")
        else:
            format_str = f"[{file_format}]" if file_format else ""
            report_lines.append(f"{i:3d}. {status} {title} {format_str} ({time_str}) - {error_msg}")

    report_file.write_text("\n".join(report_lines), encoding="utf-8")
    print(f"{Colors.success('💾')} 测试报告已保存: {report_file}")
    print()

    # 成功提示
    print(f"{Colors.success('🎉 测试完成！')}")
    print(f"{Colors.info('💡')} 查看输出目录: {output_dir}")


# ============================================================================
# 命令行入口
# ============================================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="多模态文档解析器 - 测试脚本（详细调试版）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python test.py                            # 默认方式运行
  python test.py --quiet                    # 静默模式
  python test.py --no-debug                 # 关闭调试模式
  python test.py --api-url http://192.168.1.100:8010/parse
  python test.py --excel-path /path/to/test.xlsx
  python test.py --output-dir /path/to/output

注意：
- API需要必填元数据参数：id, title, source_name, article_source, publish_time
- url和content必须至少提供一个（二选一）
- 如果Excel中未提供这些列，测试脚本会自动生成默认值

Excel格式要求：
  必填列：title, id, source_name, article_source, publish_time
  输入源：url 或 content（至少一个）

列名示例：
  | id | title | content | source_name | publish_time | url | article_source |
  |----|-------|---------|-------------|--------------|-----|-----------------|
        """
    )
    parser.add_argument(
        "--api-url",
        default="http://127.0.0.1:8010/parse",
        help="API接口地址 (默认: http://127.0.0.1:8010/parse)"
    )
    parser.add_argument(
        "--excel-path",
        type=Path,
        default=None,
        help="Excel文件路径 (默认: ./test/文件目录.xlsx)"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="输出目录 (默认: ./test/output)"
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="静默模式（减少输出）"
    )
    parser.add_argument(
        "--no-debug",
        action="store_true",
        help="关闭调试模式"
    )

    args = parser.parse_args()

    # 运行测试
    run_test(
        api_url=args.api_url,
        excel_path=args.excel_path,
        output_dir=args.output_dir,
        verbose=not args.quiet,
        debug=not args.no_debug
    )
