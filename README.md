# 多模态文档解析API

支持多种文档格式解析，输出Markdown内容的独立API服务，并支持并发提取摘要和核心观点。

## 📖 文档

完整的文档已移至 `docs/` 目录：

- 📘 [README.md](./docs/README.md) - 项目介绍、快速开始、配置说明
- 📚 [DOCUMENTATION.md](./docs/DOCUMENTATION.md) - 详细技术文档、解析流程说明
- 🔌 [API.md](./docs/API.md) - API接口文档
- 📋 [CHANGELOG.md](./docs/CHANGELOG.md) - 版本更新日志
- 🗄️ [CACHE_MECHANISM.md](./docs/CACHE_MECHANISM.md) - 缓存机制说明
- 🧪 [TEST_SCRIPT_README.md](./docs/TEST_SCRIPT_README.md) - 测试脚本说明
- 📑 [INDEX.md](./docs/INDEX.md) - 文档索引

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动服务

```bash
# 基础启动
python api.py

# 或使用 uvicorn 启动（推荐生产环境）
uvicorn api:app --host 0.0.0.0 --port 8010 --workers 4
```

### 3. 访问接口文档

- Swagger UI: http://localhost:8010/docs
- ReDoc: http://localhost:8010/redoc

## 📁 项目结构

```
multimodal_parser/
├── api.py                      # FastAPI接口
├── config/                     # 📦 配置模块
│   ├── __init__.py
│   ├── config.py              # 环境配置文件
│   ├── prompts.py             # LLM提示词（视觉解析）
│   └── content_prompts.py     # 内容提取提示词（摘要/观点）
├── parsers/                    # 🔧 解析模块
│   ├── __init__.py
│   ├── core/                   # 核心功能
│   │   ├── __init__.py
│   │   ├── llm.py             # LLM客户端
│   │   └── logger.py          # 日志
│   ├── downloader.py          # 文件下载 + 文本提取
│   ├── converter.py           # 文档→图片
│   └── visual_parser.py       # 视觉解析引擎
├── extractors/                 # 🧠 内容提取模块（并发）
│   ├── __init__.py
│   ├── summary_extractor.py    # 摘要提取
│   └── viewpoint_extractor.py  # 核心观点提取
├── utils/                      # 工具
│   ├── __init__.py
│   ├── file_utils.py          # 文件工具
│   ├── content_formatter.py   # 内容格式化（去除HTML脏数据）
│   └── json_parser.py         # JSON解析工具
└── data/                       # 数据目录
    ├── downloads/             # 下载文件
    ├── cache/                 # 缓存
    └── logs/                  # 日志
```

## 🎯 核心功能

| 功能 | 格式 | 实现方式 |
|------|------|----------|
| 文档解析 | PDF/Word/PPT/Excel/图片/TXT | 多模态LLM视觉解析 |
| Content解析 | HTML/富文本/纯文本 | ContentFormatter去除脏数据 |
| 摘要提取 | Markdown | LLM生成150-200字摘要 |
| 核心观点提取 | Markdown | LLM提取研究主体+观点+情绪 |

## 📋 支持的文档格式

| 格式 | 扩展名 | 说明 | 实现方式 |
|------|--------|------|----------|
| PDF | `.pdf` | 完整支持，自动分页 | PyMuPDF (fitz) |
| 图片 | `.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.webp` | 直接解析 | base64编码 |
| Word | `.docx`, `.doc` | 完全支持 | python-docx提取文本（含表格） |
| PPT | `.pptx`, `.ppt` | 完全支持 | python-pptx提取文本 |
| Excel | `.xlsx`, `.xls` | 完全支持 | openpyxl/xlrd解析 |
| 文本 | `.txt` | 自动转Markdown | 规则转换（自动检测编码） |
| Content | HTML/富文本/纯文本 | 自动清理 | ContentFormatter |

## 🔄 并发提取功能

### 摘要提取

- **提取内容**: 生成150-200字的研报摘要
- **提取方式**: 使用独立线程并发执行
- **输出字段**: `summary` (字符串)

### 核心观点提取

- **提取内容**: 研究主体、主体观点、品种情绪
- **提取方式**: 使用独立线程并发执行
- **输出字段**: `viewpoints` (数组，包含多个主体)
- **情绪类型**:
  - 1：上涨
  - 2：下跌
  - 3：震荡运行
  - 4：震荡偏强
  - 5：震荡偏弱

### 处理流程

```
文档输入 (URL/Content)
    ↓
[步骤1] 解析为Markdown
    ↓
[步骤2] 并发提取（2个线程）
    ├── 线程1: 摘要提取
    └── 线程2: 核心观点提取
    ↓
输出结果 (Markdown + 摘要 + 核心观点)
```

## ⚙️ 配置

### 环境切换

编辑 `config/config.py` 中的 `ENVIRONMENT` 变量：

```python
ENVIRONMENT = "production"  # 可选值: "local", "production", "test"
```

### 并发控制

```python
CONCURRENCY_CONFIGS = {
    "production": {
        "convert_concurrency": 10,      # 文档转换并发数
        "visual_concurrency": 20,       # 视觉解析并发数
        "extraction_concurrency": 2,     # 内容提取并发数（摘要+观点）
    }
}
```

## 🔒 注意事项

1. **文件大小限制** - 建议单文件不超过50MB
2. **获取耗时** - PDF文档可能需要较长时间处理，额外提取会增加处理时间
3. **并发控制** - 摘要和核心观点提取使用2个并发线程
4. **临时文件** - 下载的文件保存在 `data/downloads/`，定期清理

## 📦 版本信息

- 版本: 1.0.0
- 更新: 2026-06-15
- 状态: ✅ 完整支持 PDF/Word/PPT/Excel/图片/TXT/Content + 摘要/核心观点

## 📄 许可证

详见项目根目录的 LICENSE 文件。
