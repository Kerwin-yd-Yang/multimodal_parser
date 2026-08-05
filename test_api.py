"""
多模态文档解析API - 测试脚本

用法：
  1. 批量模式（默认）  → 自动读取 test.xlsx 跑完所有数据，结果保存到 data/api_output/batch_results.json
  2. 单条手动模式      → 修改下方常量后运行 python test_api.py --single
  3. 指定Excel文件      → python test_api.py --excel 你的文件.xlsx
"""

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

# ============================================================
# >>>  手动模式参数（使用 --single 参数时生效，修改等号右边的值即可）
# ============================================================

# --- API服务地址 ---
API_URL = "http://localhost:8010"

# --- 文档输入（url 和 content 二选一，另一个留空字符串） ---
URL = "https://mfs.mysteelcdn.com/group1/M00/A4/92/rBL632Y9yH2ATqEbACJejXsW9h4466.pdf"
CONTENT = ""

# --- 必填元数据 ---
REPORT_ID = "68512"
TITLE = "橡胶202404月报：天胶市场行情仍有下探可能"
SOURCE_NAME = "国金期货"
ARTICLE_SOURCE = "2"         # "1"=内部 "2"=外部
PUBLISH_TIME = "2026-07-20 10:00:00"

# --- 后处理开关 ---
ENABLE_POST_PROCESS = True
ENABLE_VIEWPOINT_FILTER = True
ENABLE_VIEWPOINT_SPLIT = True
ENABLE_VIEWPOINT_UNIFY = True
ENABLE_VIEWPOINT_DEDUP = True
ENABLE_VIEWPOINT_TAG_MATCH = True
ENABLE_VIEWPOINT_EMOTION_NORMALIZE = True
ENABLE_VIEWPOINT_SIMPLIFY = True
ENABLE_CORE_CONTENT = True

# --- 请求超时（秒） ---
TIMEOUT = 600

# --- 出参保存目录 ---
OUTPUT_DIR = "data/api_output"

# --- 批量模式测试数据文件 ---
TEST_FILE = "data/test.xlsx"

# ============================================================
# >>> 常量定义结束，以下无需修改
# ============================================================


def build_body(report_id=None, title=None, source_name=None,
               article_source=None, publish_time=None, url=None, content=None):
    """根据参数构建请求体，参数为空时回退到模块常量"""
    body = {
        "id": report_id if report_id is not None else REPORT_ID,
        "title": title if title is not None else TITLE,
        "source_name": source_name if source_name is not None else SOURCE_NAME,
        "article_source": str(article_source if article_source is not None else ARTICLE_SOURCE),
        "publish_time": publish_time if publish_time is not None else PUBLISH_TIME,
        "enable_post_process": ENABLE_POST_PROCESS,
        "enable_viewpoint_filter": ENABLE_VIEWPOINT_FILTER,
        "enable_viewpoint_split": ENABLE_VIEWPOINT_SPLIT,
        "enable_viewpoint_unify": ENABLE_VIEWPOINT_UNIFY,
        "enable_viewpoint_dedup": ENABLE_VIEWPOINT_DEDUP,
        "enable_viewpoint_tag_match": ENABLE_VIEWPOINT_TAG_MATCH,
        "enable_viewpoint_emotion_normalize": ENABLE_VIEWPOINT_EMOTION_NORMALIZE,
        "enable_viewpoint_simplify": ENABLE_VIEWPOINT_SIMPLIFY,
        "enable_core_content": ENABLE_CORE_CONTENT,
    }
    if url:
        body["url"] = url
    if content:
        body["content"] = content
    return body


def validate(body):
    """基本校验"""
    errors = []

    if not body.get("url") and not body.get("content"):
        errors.append("URL 和 CONTENT 必须至少填一个")
    if not body["id"]:
        errors.append("REPORT_ID 不能为空")
    if not body["title"]:
        errors.append("TITLE 不能为空")
    if not body["source_name"]:
        errors.append("SOURCE_NAME 不能为空")
    if body["article_source"] not in ("1", "2"):
        errors.append("ARTICLE_SOURCE 必须是 \"1\" 或 \"2\"")
    if not body["publish_time"]:
        errors.append("PUBLISH_TIME 不能为空")

    if errors:
        print("⚠ 参数校验失败:")
        for e in errors:
            print(f"  - {e}")
        return False
    return True


def load_test_data(excel_path):
    """从Excel读取测试数据，返回列表[{字段}, ...]"""
    try:
        import openpyxl
    except ImportError:
        print("需要安装 openpyxl: pip install openpyxl")
        sys.exit(1)

    wb = openpyxl.load_workbook(excel_path)
    ws = wb.active
    headers = [str(c.value).strip().upper() for c in ws[1]]

    # 映射Excel列名 → body字段名
    col_map = {
        "URL": "url",
        "TITLE": "title",
        "SOURCE_NAME": "source_name",
        "REPORT_ID": "report_id",
        "ARTICLE_SOURCE": "article_source",
        "PUBLISH_TIME": "publish_time",
    }

    # 建立列索引
    col_index = {}
    for field_excel, field_body in col_map.items():
        if field_excel in headers:
            col_index[headers.index(field_excel)] = field_body

    records = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        record = {}
        for col_idx, field_name in col_index.items():
            val = row[col_idx] if col_idx < len(row) else None
            if val is None:
                continue
            # 处理datetime类型
            if isinstance(val, datetime):
                val = val.strftime("%Y-%m-%d %H:%M:%S")
            else:
                val = str(val).strip()
            record[field_name] = val
        if record.get("url") or record.get("title"):
            records.append(record)

    wb.close()
    return records


def call_api(body):
    """调用API，返回 (success, result_dict, error_msg)"""
    endpoint = f"{API_URL.rstrip('/')}/parse"
    t0 = time.time()
    try:
        resp = requests.post(endpoint, json=body, timeout=TIMEOUT)
    except requests.exceptions.ConnectionError:
        return False, None, "连接失败！请确认服务已启动: python api.py"
    except requests.exceptions.Timeout:
        return False, None, f"请求超时 (>{TIMEOUT}秒)"
    except Exception as e:
        return False, None, f"请求异常: {e}"

    elapsed = time.time() - t0

    if resp.status_code != 200:
        return False, None, f"HTTP {resp.status_code}, 响应: {resp.text[:500]}"

    try:
        result = resp.json()
    except requests.exceptions.JSONDecodeError:
        return False, None, f"响应不是有效JSON: {resp.text[:500]}"

    result["_http_elapsed"] = round(elapsed, 2)
    return True, result, None


def format_time(seconds):
    """秒数转为可读时间"""
    if seconds < 60:
        return f"{seconds:.1f}秒"
    elif seconds < 3600:
        m, s = divmod(seconds, 60)
        return f"{int(m)}分{int(s)}秒"
    else:
        h, r = divmod(seconds, 3600)
        m, s = divmod(r, 60)
        return f"{int(h)}时{int(m)}分{int(s)}秒"


def print_result(result):
    """格式化打印结果"""
    print()

    if not result.get("success"):
        print(f"✗ 解析失败")
        print(f"  错误: {result.get('error', '未知')}")
        print(f"  耗时: {result.get('processing_time', 0):.2f}秒")
        return

    print("✓ 解析成功")
    print(f"  文件类型: {result.get('file_type') or '-'}")
    print(f"  报告名称: {result.get('pdf_name', '-')}")
    print(f"  处理耗时: {result.get('processing_time', 0):.2f}秒")

    # 摘要
    s = result.get("summary", "")
    if s:
        print(f"\n── 摘要 ({len(s)}字符) ──")
        print(s[:500] + ("..." if len(s) > 500 else ""))

    # 研究亮点
    hl = result.get("highlights") or ""
    if hl:
        print(f"\n── 研究亮点 ({len(hl)}字符) ──")
        print(hl[:500] + ("..." if len(hl) > 500 else ""))

    # 研究主体 & 观点
    subjects = result.get("research_subjects", [])
    if subjects:
        print(f"\n── 研究主体/观点 ({len(subjects)}个) ──")
        for i, subj in enumerate(subjects, 1):
            name = subj.get("research_subject", "-")
            viewpoint = subj.get("main_viewpoint", "") or subj.get("simplified_viewpoint", "")
            sentiment = subj.get("sentiment", "")
            tag = subj.get("tag_id", "")
            print(f"  [{i}] {name}")
            if viewpoint:
                print(f"      观点: {viewpoint[:120]}{'...' if len(viewpoint) > 120 else ''}")
            extras = []
            if sentiment:
                extras.append(f"情绪={sentiment}")
            if tag:
                extras.append(f"tag={tag}")
            if extras:
                print(f"      {', '.join(extras)}")

    # 核心内容
    cc = result.get("core_content", "")
    if cc:
        print(f"\n── 核心内容 ({len(cc)}字符) ──")
        print(cc[:500] + ("..." if len(cc) > 500 else ""))

    # Markdown
    md = result.get("markdown", "")
    if md:
        print(f"\n── Markdown ({len(md)}字符) ──")
        print(md[:500] + ("..." if len(md) > 500 else ""))

    # 统计
    stats = {
        "原始观点数": result.get("viewpoint_raw_count", 0),
        "过滤":       result.get("viewpoint_filtered_count", 0),
        "拆分":       result.get("viewpoint_split_count", 0),
        "统一":       result.get("viewpoint_unified_count", 0),
        "去重":       result.get("viewpoint_dedup_count", 0),
        "情绪标准化": result.get("viewpoint_normalized_count", 0),
        "观点精简":   result.get("viewpoint_simplified_count", 0),
    }
    if any(v > 0 for v in stats.values()):
        print(f"\n── 后处理统计 ──")
        for k, v in stats.items():
            print(f"  {k}: {v}")

    print()


# ============================================================
# 单条手动模式（--single）
# ============================================================

def run_single():
    """手动参数模式：使用脚本顶部的常量发起一次请求"""
    body = build_body()
    if not validate(body):
        return

    endpoint = f"{API_URL.rstrip('/')}/parse"

    # 打印请求摘要
    display = {k: v for k, v in body.items() if k != "content" or not v}
    display["content"] = f"(共{len(body['content'])}字符)" if body.get("content") else ""
    print(f"请求: {endpoint}")
    print(f"参数: {json.dumps(display, ensure_ascii=False, indent=2)}")
    print(f"⏳ 等待响应...")

    success, result, error = call_api(body)

    if not success:
        print(f"✗ {error}")
        return

    print(f"HTTP 200  ({result.get('_http_elapsed', 0):.2f}秒)")
    print_result(result)

    # 保存出参
    output_dir = Path(OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    rid = body["id"].replace("/", "_").replace("\\", "_") if body["id"] else "no_id"
    filename = output_dir / f"{ts}_{rid}.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"✓ 出参已保存: {filename}")


# ============================================================
# 批量模式（默认）
# ============================================================

def run_batch(excel_path=None):
    """
    批量模式：从Excel读取测试数据，逐条调用API，汇总保存为JSON

    Args:
        excel_path: Excel文件路径，默认使用 TEST_FILE
    """
    excel_path = excel_path or TEST_FILE
    excel_path = Path(excel_path)

    if not excel_path.exists():
        print(f"✗ 找不到测试文件: {excel_path}")
        print(f"  请确保 test.xlsx 在当前目录下，或用 --excel 指定文件路径")
        sys.exit(1)

    print(f"📂 读取测试数据: {excel_path}")
    records = load_test_data(excel_path)
    print(f"📊 共 {len(records)} 条数据\n")

    output_dir = Path(OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    all_results = []
    summary_stats = {"total": len(records), "success": 0, "fail": 0, "total_elapsed": 0.0}

    t_batch_start = time.time()

    for i, record in enumerate(records, 1):
        title_short = record.get("title", "-")[:50]
        print(f"{'='*60}")
        print(f"[{i}/{len(records)}] {title_short}...")
        print(f"{'='*60}")

        body = build_body(
            report_id=record.get("report_id"),
            title=record.get("title"),
            source_name=record.get("source_name"),
            article_source=record.get("article_source"),
            publish_time=record.get("publish_time"),
            url=record.get("url"),
        )

        # 校验
        if not validate(body):
            all_results.append({
                "index": i,
                "title": record.get("title"),
                "success": False,
                "error": "参数校验失败",
                "request": {k: v for k, v in body.items() if k not in ("content",)},
            })
            summary_stats["fail"] += 1
            continue

        print(f"  来源: {body['source_name']}  |  ID: {body['id']}")
        print(f"  ⏳ 等待响应...")

        success, result, error = call_api(body)

        if not success:
            print(f"  ✗ {error}")
            all_results.append({
                "index": i,
                "title": record.get("title"),
                "success": False,
                "error": error,
                "request": {
                    "id": body["id"],
                    "title": body["title"],
                    "source_name": body["source_name"],
                    "url": body.get("url"),
                },
            })
            summary_stats["fail"] += 1
            continue

        elapsed = result.pop("_http_elapsed", 0)
        print(f"  HTTP 200  ({elapsed:.2f}秒)")

        # 简短的结果信息
        if result.get("success"):
            n_subjects = len(result.get("research_subjects", []))
            print(f"  ✓ 解析成功 | 文件类型={result.get('file_type', '-')} | 主体数={n_subjects}")
        else:
            print(f"  ✗ 解析失败: {result.get('error', '未知')}")

        # 保存本条结果（含请求信息）
        item = {
            "index": i,
            "title": record.get("title"),
            "source_name": record.get("source_name"),
            "report_id": body["id"],
            "url": body.get("url"),
            "success": result.get("success", False),
            "http_elapsed_seconds": elapsed,
            "result": result,
        }
        all_results.append(item)

        if result.get("success"):
            summary_stats["success"] += 1
        else:
            summary_stats["fail"] += 1

    t_batch_end = time.time()
    summary_stats["total_elapsed"] = round(t_batch_end - t_batch_start, 2)

    # ---- 汇总保存 ----
    batch_output = output_dir / "batch_results.json"
    output_data = {
        "batch_info": {
            "run_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source_file": str(excel_path),
            "total_records": summary_stats["total"],
            "success": summary_stats["success"],
            "fail": summary_stats["fail"],
            "total_elapsed_seconds": summary_stats["total_elapsed"],
            "total_elapsed_display": format_time(summary_stats["total_elapsed"]),
        },
        "results": all_results,
    }
    with open(batch_output, "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    # ---- 打印汇总 ----
    print(f"\n{'='*60}")
    print(f"📊 批量测试完成")
    print(f"{'='*60}")
    print(f"  总数:     {summary_stats['total']}")
    print(f"  成功:     {summary_stats['success']}")
    print(f"  失败:     {summary_stats['fail']}")
    print(f"  总耗时:   {format_time(summary_stats['total_elapsed'])}")
    print(f"  结果文件: {batch_output.resolve()}")
    print(f"{'='*60}")


# ============================================================
# 入口
# ============================================================

def print_usage():
    print("用法:")
    print("  python test_api.py              批量模式（默认），从 test.xlsx 读取数据")
    print("  python test_api.py --single     单条手动模式，使用脚本顶部常量")
    print("  python test_api.py --excel FILE  指定Excel文件进行批量测试")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg == "--single":
            run_single()
        elif arg == "--excel":
            if len(sys.argv) > 2:
                run_batch(excel_path=sys.argv[2])
            else:
                print("✗ 请指定Excel文件路径，如: python test_api.py --excel my_test.xlsx")
        elif arg in ("--help", "-h"):
            print_usage()
        else:
            print(f"✗ 未知参数: {arg}")
            print_usage()
    else:
        # 默认批量模式
        run_batch()
