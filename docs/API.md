# 多模态文档解析API - 接口文档

> 支持多种文档格式（PDF、图片、Word、Excel等）解析，输出Markdown内容，并支持并发提取摘要和核心观点

**基础信息**
- 服务地址: `http://localhost:8010`
- API版本: `v1.0.0`
- 文档日期: 2026-06-15

---

## 目录

- [快速开始](#快速开始)
- [接口列表](#接口列表)
- [详细说明](#详细说明)
- [并发提取功能](#并发提取功能)
- [状态码](#状态码)
- [错误处理](#错误处理)
- [使用示例](#使用示例)

---

## 快速开始

### 1. 启动服务

```bash
# 基础启动
python api.py

# 或使用 uvicorn 启动（推荐生产环境）
uvicorn api:app --host 0.0.0.0 --port 8010 --workers 4
```

### 2. 查看在线文档

- Swagger UI: http://localhost:8010/docs
- ReDoc: http://localhost:8010/redoc

---

## 接口列表

| 接口 | 方法 | 路径 | 说明 |
|------|------|------|------|
| 文档解析 | POST | `/parse` | 解析文档为Markdown，并提取摘要和核心观点 |
| 健康检查 | GET | `/health` | 检查服务状态 |
| 服务信息 | GET | `/` | 获取服务基本信息 |

---

## 详细说明

### 1. 文档解析

#### 基本信息

- **接口路径**: `/parse`
- **请求方法**: `POST`
- **内容类型**: `application/json`

#### 请求参数

| 字段 | 类型 | 必填 | 说明 | 示例 |
|------|------|------|------|------|
| url | string | ❌ | 文档URL，与content二选一 | `https://example.com/file.pdf` |
| content | string | ❌ | 文档内容（纯文本或HTML），与url二选一 | `这是一段文本内容...` |

**注意**: `url` 和 `content` 必须至少提供一个，如果同时提供则优先使用 `url`

#### 请求示例

**使用URL解析PDF:**
```bash
curl -X POST http://localhost:8010/parse \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/document.pdf"
  }'
```

**使用Content解析文本:**
```bash
curl -X POST http://localhost:8010/parse \
  -H "Content-Type: application/json" \
  -d '{
    "content": "# 测试文档\n\n这是一段测试内容..."
  }'
```

#### 响应参数

| 字段 | 类型 | 说明 |
|------|------|------|
| success | boolean | 是否解析成功 |
| markdown | string | 解析后的Markdown内容 |
| summary | string | 摘要（150-200字） |
| viewpoints | array | 核心观点列表，包含研究主体、主体观点、品种情绪 |
| file_type | string | 文件类型 (pdf/image/word/excel/ppt/text) |
| error | string | 错误信息（失败时存在） |
| processing_time | float | 处理耗时（秒） |

#### 响应示例

**成功响应:**
```json
{
  "success": true,
  "markdown": "# 文档标题\n\n这是一段内容...",
  "summary": "预计下周尿素市场延续弱势震荡偏弱走势，受供应宽松和需求疲软影响...",
  "viewpoints": [
    {
      "研究主体": "尿素",
      "主体观点": "预计下周连粕M01震荡偏强，国内现货一口价重心上移",
      "品种情绪": "4震荡偏强"
    },
    {
      "研究主体": "白羽肉鸡",
      "主体观点": "预计下周白羽肉鸡价格稳中偏弱运行",
      "品种情绪": "5震荡偏弱"
    }
  ],
  "file_type": "pdf",
  "processing_time": 5.32
}
```

**核心观点字段说明:**

| 字段 | 说明 |
|------|------|
| 研究主体 | 期货品种名称 |
| 主体观点 | 分析师对该品种的明确预测或操作建议 |
| 品种情绪 | 市场情绪判断（1上涨/2下跌/3震荡运行/4震荡偏强/5震荡偏弱） |

---

### 2. 健康检查

#### 基本信息

- **接口路径**: `/health`
- **请求方法**: `GET`

#### 请求参数

无

#### 请求示例

```bash
curl http://localhost:8010/health
```

#### 响应参数

| 字段 | 类型 | 说明 |
|------|------|------|
| status | string | 服务状态 |
| service | string | 服务名称 |
| concurrency | string | 并发模式 |

#### 响应示例

```json
{
  "status": "ok",
  "service": "multimodal_parser",
  "concurrency": "async_api_with_thread_pool"
}
```

---

### 3. 服务信息

#### 基本信息

- **接口路径**: `/`
- **请求方法**: `GET`

#### 请求参数

无

#### 请求示例

```bash
curl http://localhost:8010/
```

#### 响应参数

| 字段 | 类型 | 说明 |
|------|------|------|
| name | string | 服务名称 |
| version | string | 版本号 |
| architecture | string | 架构说明 |
| endpoints | object | 可用接口列表 |

#### 响应示例

```json
{
  "name": "多模态文档解析API",
  "version": "1.0.0",
  "architecture": "Async API + Thread Pool",
  "endpoints": {
    "parse": "/parse - 解析文档（含摘要和核心观点）",
    "docs": "/docs - API文档",
    "health": "/health - 健康检查"
  }
}
```

---

## 并发提取功能

### 功能说明

在解析文档获得Markdown内容后，系统会自动启动两个并发线程：

1. **线程1 - 摘要提取**: 生成150-200字的研报摘要
2. **线程2 - 核心观点提取**: 提取研究主体、主体观点和品种情绪

### 品种情绪类型

| 代码 | 情绪 | 说明 |
|------|------|------|
| 1 | 上涨 | 看涨 |
| 2 | 下跌 | 看跌 |
| 3 | 震荡运行 | 震荡 |
| 4 | 震荡偏强 | 偏强 |
| 5 | 震荡偏弱 | 偏弱 |

### 提取流程

```
文档输入 (URL/Content)
    ↓
[步骤1] 解析为Markdown
    ↓
[步骤2] 并发提取（2个线程）
    ├── 线程1: 摘要提取 (LLM)
    └── 线程2: 核心观点提取 (LLM)
    ↓
输出结果 (Markdown + 摘要 + 核心观点)
```

### 处理时间

- 文档解析时间：取决于文档页数和LLM响应速度
- 提取时间：约3-6秒（两个并发线程同时执行）

---

## 支持的文档格式

| 格式 | 扩展名 | 说明 | 实现方式 |
|------|--------|------|----------|
| PDF | `.pdf` | 完整支持，自动分页 | PyMuPDF (fitz) |
| 图片 | `.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.webp` | 直接解析 | base64编码 |
| Word | `.docx`, `.doc` | 完全支持 | python-docx提取文本（含表格） |
| PPT | `.pptx`, `.ppt` | 完全支持 | python-pptx提取文本 |
| Excel | `.xlsx`, `.xls` | 完全支持 | openpyxl/xlrd + LLM视觉 |
| 文本 | `.txt` | 直接读取 | 规则转Markdown（自动检测编码） |
| Content | HTML/富文本/纯文本 | 自动清理 | ContentFormatter |

---

## 状态码

| 状态码 | 说明 |
|--------|------|
| 200 | 请求成功 |
| 400 | 请求参数错误 |
| 500 | 服务器内部错误 |

---

## 错误处理

### 常见错误

| 错误信息 | 原因 | 解决方案 |
|----------|------|---------|
| `url和content必须提供一个` | 两个参数都为空 | 提供至少一个参数 |
| `下载失败: HTTP 404` | 文件URL无效 | 检查URL是否正确 |
| `下载失败: 网络错误` | 网络连接问题 | 检查网络连接 |
| `不支持的文件类型` | 文件格式不支持 | 检查文件扩展名 |
| `下载超时` | 下载时间过长 | 检查网络或文件大小 |
| `需要安装 python-docx` | Word转换缺少依赖 | 安装: pip install python-docx |
| `需要安装 python-pptx` | PPT转换缺少依赖 | 安装: pip install python-pptx |
| `需要安装 openpyxl` | Excel转换缺少依赖 | 安装: pip install openpyxl |
| `需要安装 xlrd` | 旧版Excel转换缺少依赖 | 安装: pip install xlrd |

---

## 使用示例

### Python

```python
import requests
import json

# 解析URL
response = requests.post(
    "http://localhost:8010/parse",
    json={"url": "https://example.com/document.pdf"}
)
result = response.json()

print("Markdown:", result["markdown"][:100] + "...")
print("摘要:", result["summary"])
print("核心观点:")
for vp in result["viewpoints"]:
    print(f"  - {vp['研究主体']}: {vp['主体观点'][:50]}... ({vp['品种情绪']})")
```

### JavaScript

```javascript
fetch('http://localhost:8010/parse', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({
    url: 'https://example.com/document.pdf'
  })
})
.then(res => res.json())
.then(data => {
  console.log("摘要:", data.summary);
  console.log("核心观点:", data.viewpoints);
});
```

### cURL

```bash
curl -X POST http://localhost:8010/parse \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com/document.pdf"}' | jq
```

---

## 项目结构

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

---

## 性能说明

- **并发能力**: 支持大量客户端并发请求
- **解析速度**: 取决于文档页数和LLM响应速度
- **提取速度**: 2个线程并发执行，约3-6秒
- **超时设置**: 默认300秒（5分钟）

---

## 更新日志

| 版本 | 日期 | 说明 |
|------|------|------|
| 1.0.0 | 2026-06-15 | 初始版本，支持PDF/Word/PPT/Excel/图片/TXT/Content + 摘要/核心观点 |

---

## 技术支持

- 在线文档: http://localhost:8010/docs
- 健康检查: http://localhost:8010/health
