# 多模态文档解析API

支持多种文档格式解析，输出Markdown内容的独立API服务。

## 功能特性

- ✅ **异步API** - 支持多客户端并发请求
- ✅ **内部多线程** - 单个文档内部用线程池并发处理
- ✅ 支持多种文档格式
- ✅ 大模型多模态视觉解析
- ✅ 统一Markdown输出
- ✅ 自动重试机制
- ✅ 完善日志记录

## 快速开始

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
- 离线文档: [API.md](./API.md)

### 4. 调用接口

```bash
# 使用URL解析
curl -X POST http://localhost:8010/parse \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com/document.pdf"}'
```

详细接口说明请参考 [API.md](./API.md)

## 接口文档

完整的接口文档请查看 [API.md](./API.md)，包含：

- 详细的参数说明
- 请求/响应示例
- 错误处理说明
- 多语言调用示例

## 支持的文档格式

| 格式 | 扩展名 | 说明 | 实现方式 |
|------|--------|------|----------|
| PDF | `.pdf` | 完整支持，自动分页 | PyMuPDF (fitz) |
| 图片 | `.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.webp` | 直接解析 | base64编码 |
| Word | `.docx`, `.doc` | 完整支持 | docx2pdf转PDF 或 python-docx解析 |
| PPT | `.pptx`, `.ppt` | 完整支持 | python-pptx解析 |
| Excel | `.xlsx`, `.xls` | 完整支持 | openpyxl/xlrd解析 |
| 文本 | `.txt` | 自动转Markdown | 规则转换（自动检测编码） |

### Word/PPT/Excel转换说明

- **Word**: 使用python-docx直接提取文本内容（含表格）
- **PPT**: 使用 python-pptx 直接提取每张幻灯片的文本内容（无需转图片）
- **Excel**: 使用 openpyxl (xlsx) 或 xlrd (xls) 读取表格数据，用 Pillow 绘制为图片

## 依赖清单

### 核心依赖
```
fastapi>=0.104.0      # Web框架
uvicorn>=0.24.0       # ASGI服务器
requests>=2.31.0      # HTTP客户端
python-dotenv>=1.0.0  # 环境变量
```

### 文档处理
```
pymupdf>=1.23.0       # PDF处理
Pillow>=10.0.0        # 图片处理
```

### Word/PPT/Excel支持
```
python-docx>=1.0.0    # Word处理
python-pptx>=0.6.20   # PPT处理
openpyxl>=3.1.0       # Excel (.xlsx)
xlrd>=2.0.0          # Excel (.xls)
pandas>=2.0.0         # Excel扩展功能
reportlab>=4.0.0      # PDF生成（备用）
```

### 可选增强
```
LibreOffice          # Word/PPT转PDF（可选）
# Ubuntu: sudo apt-get install libreoffice
# Windows: 从官网下载安装
```

### 安装依赖

```bash
pip install -r requirements.txt
```

## 架构说明

```
┌─────────────────────────────────────────────────────────┐
│                  多客户端并发请求                          │
│   ┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐                 │
│   │客户端1 │  │客户端2 │  │客户端3 │  │客户端N │          │
│   └──┬──┘  └──┬──┘  └──┬──┘  └──┬──┘                 │
└─────┼─────────┼─────────┼─────────┼────────────────────┘
      │         │         │         │
      ▼         ▼         ▼         ▼
┌─────────────────────────────────────────────────────────┐
│              FastAPI (异步处理)                          │
│   每个请求独立处理，互不阻塞                              │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│           单个请求的处理流程 (线程池并发)                  │
│   ┌───────────────────────────────────────────────┐   │
│   │  下载 → 转换 → [线程1: 看图1]                 │   │
│   │              [线程2: 看图2]                   │   │
│   │              [线程3: 看图3]  (并发调用LLM)    │   │
│   │              [线程N: 看图N]                   │   │
│   └───────────────────────────────────────────────┘   │
│                        ↓                                │
│                   合并Markdown                           │
└─────────────────────────────────────────────────────────┘
```

## 项目文件

```
multimodal_parser/
├── api.py                      # FastAPI接口
├── config.py                   # 📝 环境配置文件 ⭐
├── prompts.py                  # 📝 LLM提示词文件 ⭐
├── API.md                      # 接口文档
├── DOCUMENTATION.md            # 📝 详细技术文档 ⭐
├── CHANGELOG.md                # 更新日志
├── README.md                   # 本文件
├── test.py                     # 测试脚本
├── requirements.txt            # 依赖清单
├── core/                       # 核心模块
│   ├── config.py              # 配置管理（兼容层）
│   ├── llm.py                 # LLM客户端
│   └── logger.py              # 日志
├── parsers/                    # 解析器
│   ├── downloader.py          # 文件下载
│   ├── converter.py           # 文档→图片
│   └── visual_parser.py        # 视觉解析引擎
├── utils/                      # 工具
│   └── file_utils.py          # 文件工具
└── data/                       # 数据目录
    ├── downloads/             # 下载文件
    ├── cache/                 # 缓存
    └── logs/                  # 日志
```

### 📝 配置文件说明

#### `config.py` - 环境配置

统一管理所有环境配置，支持快速切换：

```python
# 修改此变量切换环境
ENVIRONMENT = "production"  # 可选: local/test/production

# 配置类别
- MODEL_CONFIGS         # LLM模型配置
- CONCURRENCY_CONFIGS    # 并发控制
- RETRY_CONFIGS          # 重试机制
- PATH_CONFIGS           # 路径配置
- API_CONFIGS            # API服务配置
```

使用方式：
```python
from config import get_config_instance

# 获取当前环境配置
config = get_config_instance()

# 查看当前配置
config.print_current_config()

# 切换环境
config.switch_environment("production")

# 访问配置
model_url = config.model_config['url']
```

#### `prompts.py` - LLM提示词

集中管理所有LLM提示词，支持场景化选择：

```python
# 提示词类别
- VISUAL_PARSE_PROMPT      # 通用视觉解析
- PDF_PARSE_PROMPT           # PDF专用
- WORD_PARSE_PROMPT          # Word专用
- PPT_PARSE_PROMPT           # PPT专用
- EXCEL_PARSE_PROMPT         # Excel专用
- TABLE_DENSE_PROMPT         # 表格密集型
- ACADEMIC_PAPER_PROMPT      # 学术论文
- TECHNICAL_DOC_PROMPT       # 技术文档
- BILINGUAL_PROMPT           # 双语文档
- LOW_QUALITY_IMAGE_PROMPT   # 低质量图片
```

使用方式：
```python
from prompts import get_prompt, PromptSelector

# 方式1: 快捷获取
prompt = get_prompt(doc_type="pdf")

# 方式2: 带场景
prompt = get_prompt(doc_type="pdf", scenario="academic")

# 方式3: 使用选择器
selector = PromptSelector()
prompt = selector.get_prompt("ppt", "technical")
```

## 配置

### 环境切换

编辑 `core/config.py` 中的 `ENVIRONMENT` 变量：

```python
ENVIRONMENT = "production"  # 可选值: "local", "production", "test"
```

### 并发控制

```python
CONCURRENCY = {
    "local": {
        "convert_concurrency": 10,   # 文档转换并发
        "visual_concurrency": 20,   # 视觉解析并发
    },
    "production": {
        "convert_concurrency": 10,
        "visual_concurrency": 20,
    }
}
```

### LLM配置

```python
MODELS = {
    "qwen3.5-35b-a3b": {
        "production": {
            "url": "http://ai.mysteeltech.com/compatible-mode/v1/aliyuncs",
            "model": "qwen3.5-35b-a3b",
            "api_key": "your-api-key",
            "timeout": 300,
        }
    }
}
```

## 生产环境部署

```bash
# 使用多个worker提高并发能力
uvicorn api:app --host 0.0.0.0 --port 8010 --workers 4 --log-level info

# 使用 supervisor 管理进程
# supervisorctl start multimodal_parser
```

## 注意事项

1. **文件大小限制** - 建议单文件不超过50MB
2. **获取耗时** - PDF文档可能需要较长时间处理
3. **并发控制** - 根据API承载能力适当调整并发数
4. **临时文件** - 下载的文件保存在 `data/downloads/`，定期清理

## 故障排查

| 问题 | 原因 | 解决方案 |
|------|------|---------|
| 下载失败 | URL无效或网络问题 | 检查URL和网络 |
| LLM调用失败 | API密钥错误或服务异常 | 检查配置和密钥 |
| 内存不足 | 并发数过高 | 降低 `visual_concurrency` |
| Word转换失败 | 未安装 python-docx | 安装: pip install python-docx |
| PPT转换失败 | 未安装 python-pptx | 安装: pip install python-pptx |
| Excel转换失败 | 未安装 openpyxl/xlrd | 安装: pip install openpyxl xlrd |
| LibreOffice不可用 | 未安装LibreOffice | 安装LibreOffice或使用备用方案 |

## 版本信息

- 版本: 1.0.0
- 更新: 2026-06-11
- 状态: ✅ 完整支持 PDF/Word/PPT/Excel/图片/TXT


## 支持的文档格式

| 格式 | 扩展名 | 说明 |
|------|--------|------|
| PDF | `.pdf` | 完整支持，自动分页 |
| 图片 | `.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.webp` | 直接OCR |
| Word | `.docx`, `.doc` | 需安装 python-docx |
| PPT | `.pptx`, `.ppt` | 需安装 python-pptx |
| Excel | `.xlsx`, `.xls` | 需安装 pandas |
| 文本 | `.txt` | 自动转Markdown（支持多种编码） |

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动服务

```bash
python api.py
```

服务启动在 `http://localhost:8010`

### 3. 调用接口

#### 方式1: 使用URL

```bash
curl -X POST http://localhost:8010/parse \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/document.pdf"
  }'
```

#### 方式2: 使用Content

```bash
curl -X POST http://localhost:8010/parse \
  -H "Content-Type: application/json" \
  -d '{
    "content": "这是一段文本内容..."
  }'
```

### 4. 查看接口文档

- Swagger UI: http://localhost:8010/docs
- ReDoc: http://localhost:8010/redoc

## API接口

### POST /parse

解析文档为Markdown

**请求参数:**
```json
{
  "url": "https://example.com/document.pdf",  // 可选，文档URL
  "content": "文本内容..."                    // 可选，与url二选一
}
```

**响应结果:**
```json
{
  "success": true,
  "markdown": "# 标题\n\n内容...",
  "file_type": "pdf",
  "processing_time": 3.5,
  "error": null
}
```

## 配置

### 环境切换

编辑 `core/config.py` 中的 `ENVIRONMENT` 变量：

```python
ENVIRONMENT = "production"  # 可选值: "local", "production", "test"
```

### 并发控制

```python
CONCURRENCY = {
    "local": {
        "convert_concurrency": 5,   # 文档转换并发
        "ocr_concurrency": 15,       # OCR识别并发
    },
    # ...
}
```

### LLM配置

```python
MODELS = {
    "qwen3.5-35b-a3b": {
        "local": {
            "url": "http://ai.mysteeltech.com/compatible-mode/v1/aliyuncs",
            "model": "qwen3.5-35b-a3b",
            "api_key": "your-api-key",
            "timeout": 300,
            "max_tokens": 8192,
        }
    }
}
```

## 使用示例

### Python调用方式

```python
import asyncio
from multimodal_parser import Client

async def parse_example():
    client = Client("http://localhost:8010")

    # 使用URL解析
    result = await client.parse(url="https://example.com/document.pdf")
    print(result["markdown"])

    # 使用Content解析
    result = await client.parse(content="文本内容...")
    print(result["markdown"])

asyncio.run(parse_example())
```

## 目录结构

```
multimodal_parser/
├── api.py                 # FastAPI接口
├── core/                  # 核心模块
│   ├── config.py         # 配置管理
│   ├── llm.py            # LLM客户端
│   └── logger.py         # 日志
├── parsers/              # 解析器
│   ├── downloader.py     # 文件下载
│   ├── converter.py      # 文档→图片
│   └── ocr.py           # 图片→Markdown
├── utils/                # 工具
│   └── file_utils.py    # 文件工具
├── data/                # 数据目录
│   ├── downloads/       # 下载的文件
│   ├── cache/          # 缓存
│   └── logs/           # 日志
├── requirements.txt    # 依赖
└── README.md          # 说明文档
```

## 依赖清单

```
fastapi>=0.104.0
uvicorn>=0.24.0
aiohttp>=3.9.0
python-dotenv>=1.0.0
pymupdf>=1.23.0          # PDF处理
Pillow>=10.0.0           # 图片处理
pandas>=2.0.0            # Excel处理
python-docx>=1.0.0       # Word处理
python-pptx>=0.6.20      # PPT处理
```

## 注意事项

1. **文件大小限制** - 建议单文件不超过50MB
2. **获取耗时** - PDF文档可能需要较长时间处理
3. **并发控制** - 根据API承载能力适当调整并发数
4. **临时文件** - 下载的文件保存在 `data/downloads/`，定期清理

## 故障排查

| 问题 | 原因 | 解决方案 |
|------|------|---------|
| 下载失败 | URL无效或网络问题 | 检查URL和网络 |
| OCR失败 | LLM服务异常 | 检查API配置和密钥 |
| 内存不足 | 并发数过高 | 降低 `ocr_concurrency` |
| Word转换失败 | 未安装依赖 | 安装 python-docx |

## 版本信息

- 版本: 1.0.0
- 更新: 2026-06
