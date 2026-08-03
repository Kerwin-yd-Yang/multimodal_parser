# 技术文档 - 文档解析流程详解

本文档详细说明多模态文档解析器中各类型文档的完整解析流程。

---

## 目录

- [系统架构](#系统架构)
- [解析流程概览](#解析流程概览)
- [PDF文档解析流程](#pdf文档解析流程)
- [Word文档解析流程](#word文档解析流程)
- [PPT文档解析流程](#ppt文档解析流程)
- [Excel文档解析流程](#excel文档解析流程)
- [图片解析流程](#图片解析流程)
- [文本文件解析流程](#文本文件解析流程)
- [大模型视觉解析流程](#大模型视觉解析流程)
- [提示词策略](#提示词策略)
- [配置管理](#配置管理)

---

## 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                    多模态文档解析系统                         │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│                   API层 (FastAPI - 异步)                     │
│  接收HTTP请求 → 路由 → 参数验证 → 响应返回                  │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│               下载层 (FileDownloader - 同步)                │
│  URL请求 → 文件下载 → 文件类型检测 → 本地保存               │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│              转换层 (DocumentConverter - 同步)               │
│  根据文件类型选择转换策略 → 生成图片列表 → base64编码        │
└─────────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────────┐
│           视觉解析层 (VisualParserEngine - 多线程)           │
│  图片并发处理 → LLM视觉解析 → Markdown输出 → 结果合并      │
└─────────────────────────────────────────────────────────────┘
```

---

## 解析流程概览

```
输入 (URL/Content)
    ↓
    ├─ URL → [下载层] → 文件保存
    └─ Content → 直接使用
    ↓
[转换层] - 检测文件类型
    ↓
    ├─ PDF → [PDF转换] → 图片列表
    ├─ Word → [Word转换] → 图片列表
    ├─ Excel → [Excel转换] → 图片列表
    ├─ Image → [图片加载] → 图片列表
    ├─ PPT → [PPT文本提取] → 直接输出
    └─ TXT → [文本转Markdown] → 直接输出
    ↓
    ├─ 图片列表 → [视觉解析层] - 多线程并发
    │   ├─ 线程1: 图片1 → LLM → Markdown1
    │   ├─ 线程2: 图片2 → LLM → Markdown2
    │   ├─ 线程3: 图片3 → LLM → Markdown3
    │   └─ 线程N: 图片N → LLM → MarkdownN
    │       ↓
    │   合并Markdown结果
    ├─ PPT文本 → 直接转Markdown
    └─ TXT文本 → 直接转Markdown
    ↓
输出结构化响应
```

---

## PDF文档解析流程

### 流程图

```
PDF文件
    ↓
[步骤1] 使用 PyMuPDF (fitz) 打开文件
    ↓
[步骤2] 遍历每一页
    ↓
[步骤3] 页面渲染为高分辨率图片
    ├─ 设置DPI: 300
    ├─ 获取页面
    ├─ 应用变换矩阵 (DPI/72)
    ├─ 渲染为Pixmap
    └─ 转换为PNG字节
    ↓
[步骤4] 转换为base64编码
    ↓
[步骤5] 组装图片信息
    {
        "base64": "iVBORw0KG...",
        "width": 2480,
        "height": 3508,
        "page": 1
    }
    ↓
[步骤6] 返回所有页面图片列表
```

### 技术实现

```python
import fitz  # PyMuPDF

# 1. 打开PDF文档
doc = fitz.open("document.pdf")

# 2. 遍历每一页
for page_num in range(len(doc)):
    page = doc.load_page(page_num)
    
    # 3. 设置渲染参数 (300 DPI)
    matrix = fitz.Matrix(300 / 72, 300 / 72)
    
    # 4. 渲染为图片
    pix = page.get_pixmap(matrix=matrix)
    img_data = pix.tobytes("png")
    
    # 5. 转base64
    b64 = base64.b64encode(img_data).decode("utf-8")
    
    # 6. 保存信息
    images.append({
        "base64": b64,
        "width": pix.width,
        "height": pix.height,
        "page": page_num + 1
    })

doc.close()
```

### 关键参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| DPI | 图片分辨率 | 300 |
| 色彩空间 | RGB/Gray | RGB |
| 图片格式 | PNG | PNG |
| 并发转换数 | 同时转换的页面数 | 5 |

### 优势

- ✅ 完整保留排版结构
- ✅ 高质量文字识别
- ✅ 支持超大PDF文件
- ✅ 自动分页处理

---

## Word文档解析流程

### 流程图

```
Word文件 (.docx/.doc)
    ↓
[方法1优先] 尝试使用 docx2pdf 转换
    ├─ 调用: docx2pdf input.docx output.pdf
    ├─ 转换为 PDF → 使用PDF解析流程
    └─ 成功则返回图片列表
    ↓ (失败)
[方法2备用] 直接解析DOCX ZIP结构
    ↓
[步骤1] 解析 word/document.xml
    ├─ 提取段落文本
    └─ 提取表格内容
    ↓
[步骤2] 创建空白画布 (Pillow)
    img = Image.new('RGB', (根据内容宽高), color='white')
    draw = ImageDraw.Draw(img)
    ↓
[步骤3] 逐段绘制文本
    ├─ 段落 → 常规字体绘制
    └─ 表格 → 等宽字体绘制
    ↓
[步骤4] 转换为base64
    ↓
返回单张图片信息
```

### 方法1: docx2pdf转换（推荐）

```python
import subprocess
from pathlib import Path

# 调用docx2pdf命令
cmd = [
    'docx2pdf',
    str(word_file),
    str(output_pdf)
]

# 执行转换
subprocess.run(cmd, check=True, capture_output=True, timeout=30)

# 转换后的PDF用标准PDF流程处理
return convert_pdf_to_images(output_pdf)
```

### 方法2: 直接解析DOCX（备用）

```python
import zipfile
import xml.etree.ElementTree as ET

# 直接从DOCX ZIP结构读取
with zipfile.ZipFile(word_path, 'r') as zip_ref:
    # 读取主文档XML
    main_doc = zip_ref.read('word/document.xml')
    root = ET.fromstring(main_doc)

    # 提取段落和表格
    for child in root.findall('.//w:body/w:p', namespaces):
        text = extract_paragraph_text(child, namespaces)
        paragraphs.append(text)

    for child in root.findall('.//w:body/w:tbl', namespaces):
        table = extract_table_text(child, namespaces)
        paragraphs.append(table)

# 绘制为图片
# ...
line_count = sum(len(split_lines(p, 80)) for p in paragraphs)
height = max(1000, line_count * 40 + 200)

# 4. 创建画布
img = Image.new('RGB', (1920, height), 'white')
draw = ImageDraw.Draw(img)

# 5. 加载字体
font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 24)

# 6. 绘制文本
y_offset = 50
for para in paragraphs:
    for line in split_lines(para, 80):
        draw.text((50, y_offset), line, fill='black', font=font)
        y_offset += 40

# 7. 保存为PNG
buffer = BytesIO()
img.save(buffer, format='PNG')
b64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
```

### 方法3: ZIP直接解析（损坏文件备用）

```python
import zipfile
import xml.etree.ElementTree as ET

# 直接从DOCX ZIP结构读取
with zipfile.ZipFile(file_path, 'r') as zip_ref:
    # 读取主文档XML
    main_doc = zip_ref.read('word/document.xml')
    root = ET.fromstring(main_doc)
    
    # 提取文本节点
    namespaces = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    for text_node in root.findall('.//w:t', namespaces):
        if text_node.text:
            paragraphs.append(text_node.text)
```

### 关键参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| 画布宽度 | 图片宽度像素 | 1920 |
| 画布高度 | 根据内容动态计算 | max(1000, 内容长度*40) |
| 字体大小 | 字体大小 | 24 |
| 行高 | 行间距 | 40 |
| 每行字符数 | 自动换行阈值 | 80 |
| 转换超时 | docx2pdf超时 | 30秒 |

### Word格式特点

| 特性 | 处理方式 |
|------|----------|
| 段落 | 提取并逐行绘制 |
| 列表 | 保持缩进，用-或数字标记 |
| 表格 | 转换为文本表格格式 |
| 页眉页脚 | 方法2中无法保留 |
| 脚注尾注 | 方法2中无法保留 |
| 图片 | 方法2中无法保留 |

---

## PPT文档解析流程

### 流程图

```
PPT文件 (.pptx/.ppt)
    ↓
[步骤1] 使用 python-pptx 打开
    from pptx import Presentation
    prs = Presentation(file_path)
    ↓
[步骤2] 遍历每张幻灯片
    for slide_index in range(len(prs.slides)):
        slide = prs.slides[slide_index]
        ↓
    [步骤3] 遍历幻灯片中的形状
        for shape in slide.shapes:
            if shape.has_text_frame:
                text = shape.text.strip()
                if text:
                    添加到文本列表
        ↓
    [步骤4] 按页组织文本
        幻灯片标题 + 该页所有文本
    ↓
返回所有文本内容
```

### 技术实现 (chaspark_ai项目方式)

```python
from pptx import Presentation

# 1. 打开PPT文件
prs = Presentation("presentation.pptx")
all_texts = []

# 2. 遍历每张幻灯片
for slide_index in range(len(prs.slides)):
    slide = prs.slides[slide_index]
    slide_texts = []

    # 3. 遍历形状，提取文本
    for shape in slide.shapes:
        if shape.has_text_frame:
            # 提取文本框内容
            text = shape.text.strip()
            if text:
                slide_texts.append(text)

    # 4. 将每页的文本组合
    if slide_texts:
        all_texts.append(f"\n\n## 幻灯片 {slide_index + 1}\n\n")
        all_texts.extend(slide_texts)

# 5. 合并所有文本
markdown_content = "\n".join(all_texts)
```

### PPT结构说明

```
PPT文件结构
├── Presentation
│   ├── Slide 1
│   │   ├── Shape 1 (标题框) → has_text_frame → text
│   │   ├── Shape 2 (内容框) → has_text_frame → text
│   │   └── Shape N (图片)   → has_text_frame → False
│   ├── Slide 2
│   └── Slide N
```

### 形状类型处理

| 形状类型 | 是否提取 | 说明 |
|----------|----------|------|
| 文本框 (TEXT_BOX) | ✅ | 提取 `shape.text` |
| 标题框 (TITLE) | ✅ | 提取 `shape.text` |
| 内容框 (CONTENT) | ✅ | 提取 `shape.text` |
| 图片 (PICTURE) | ❌ | 无文本框架 |
| 图表 (CHART) | ❌ | 无文本框架 |
| 表格 (TABLE) | ✅ | 提取表格中的文本 |
| 组合 (GROUP) | ✅ | 遍历内部形状 |

### 关键参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| 幻灯片分隔 | 标题级别 | `## 幻灯片 N` |
| 文本提取 | 直接提取 | `shape.text.strip()` |
| 空文本过滤 | 过滤空白 | `if text:` |

### 优势

- ✅ 不需要绘图和LLM视觉解析，效率极高
- ✅ 直接提取文本，无失真
- ✅ 保持幻灯片结构（按页分隔）
- ✅ 支持中文和特殊字符
```

### 技术实现

```python
from pptx import Presentation
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO

# 1. 打开PPT文件
prs = Presentation("presentation.pptx")

# 2. 遍历幻灯片
for slide_idx, slide in enumerate(prs.slides):
    # 3. 创建画布 (16:9比例)
    width, height = 1920, 1080
    img = Image.new('RGB', (width, height), 'white')
    draw = ImageDraw.Draw(img)
    
    # 4. 加载字体
    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 24)
    
    y_offset = 50
    
    # 5. 遍历形状
    for shape in slide.shapes:
        if shape.has_text_frame:
            # 6. 遍历段落
            for paragraph in shape.text_frame.paragraphs:
                text = paragraph.text.strip()
                if text:
                    # 7. 绘制文本
                    draw.text((50, y_offset), text, fill='black', font=font)
                    y_offset += 40
    
    # 8. 转为base64
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    b64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
    
    images.append({
        "base64": b64,
        "width": width,
        "height": height,
        "page": slide_idx + 1
    })
```

### PPT结构说明

```
PPT文件结构
├── Presentation
│   ├── Slide 1
│   │   ├── Shape 1 (标题框)
│   │   ├── Shape 2 (内容框)
│   │   └── Shape N (图表)
│   ├── Slide 2
│   └── Slide N
```

### 形状类型处理

| 形状类型 | 是否处理 | 说明 |
|----------|----------|------|
| 文本框 (TEXT_BOX) | ✅ | 完全提取文本 |
| 标题框 (TITLE) | ✅ | 提取标题文本 |
| 内容框 (CONTENT) | ✅ | 提取段落文本 |
| 图片 (PICTURE) | ❌ | 无法提取图片内容 |
| 图表 (CHART) | ❌ | 无法提取图表数据 |
| 表格 (TABLE) | ✅ | 提取表格文本 |
| 组合 (GROUP) | ✅ | 遍历内部形状 |

### 关键参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| 画布尺寸 | 1920x1080 (16:9) | 固定 |
| 字体大小 | 24 | 固定 |
| 行高 | 40 | 固定 |
| 左边距 | 50 | 固定 |
| 顶部边距 | 50 | 固定 |
| 并发处理 | 同时处理的幻灯片数 | 2 |

---

## Excel文档解析流程

### 流程图

```
Excel文件 (.xlsx/.xls)
    ↓
[步骤1] 检测文件类型
    ├─ .xlsx → openpyxl
    └─ .xls → xlrd
    ↓
[步骤2] 遍历所有工作表
    for sheet in workbook.sheet_names:
        ↓
[步骤3] 读取工作表数据
        ├─ openpyxl: sheet.iter_rows(values_only=True)
        └─ xlrd: sheet.cell_value(row, col)
        ↓
[步骤4] 创建画布
    img = Image.new('RGB', (max_width, 根据行数), 'white')
    draw = ImageDraw.Draw(img)
    ↓
[步骤5] 绘制表格
    for row in rows:
        for cell in row:
            draw.text((x_pos, y_pos), str(cell), font=font)
            x_pos += 列宽
        y_pos += 行高
    ↓
[步骤6] 转换为base64
    ↓
返回所有工作表图片列表
```

### 技术实现 (xlsx)

```python
from openpyxl import load_workbook
from PIL import Image, ImageDraw, ImageFont

# 1. 打开Excel文件
workbook = load_workbook("data.xlsx", read_only=True)
sheet_names = workbook.sheetnames

for sheet_idx, sheet_name in enumerate(sheet_names, 1):
    # 2. 读取工作表
    sheet = workbook[sheet_name]
    
    # 3. 读取所有行数据
    rows = []
    for row in sheet.iter_rows(values_only=True):
        rows.append([str(cell) if cell is not None else '' for cell in row])
    
    if not rows:
        continue
    
    # 4. 计算画布尺寸
    max_width = min(2000, max(800, len(max(rows, key=len)) * 10))
    line_height = 30
    height = max(600, len(rows) * line_height + 40)
    
    # 5. 创建画布
    img = Image.new('RGB', (max_width, height), 'white')
    draw = ImageDraw.Draw(img)
    
    # 6. 加载字体
    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 16)
    
    # 7. 计算列宽
    col_width = (max_width - 20) // len(rows[0])
    
    # 8. 绘制表格
    y_offset = 10
    x_offset = 10
    
    for row in rows:
        x_pos = x_offset
        for cell in row:
            draw.text((x_pos, y_offset), str(cell), fill='black', font=font)
            x_pos += col_width
        y_offset += line_height
```

### 技术实现 (xls)

```python
import xlrd

# 1. 打开旧版Excel
workbook = xlrd.open_workbook("data.xls")
sheet_names = workbook.sheet_names

for sheet_idx, sheet_name in enumerate(sheet_names, 1):
    # 2. 读取工作表
    sheet = workbook.sheet_by_name(sheet_name)
    
    # 3. 读取所有行
    rows = []
    for row_idx in range(sheet.nrows):
        row = []
        for col_idx in range(sheet.ncols):
            cell_value = sheet.cell_value(row_idx, col_idx)
            row.append(str(cell_value) if cell_value != '' else '')
        rows.append(row)
    
    # 4. 使用相同的绘制逻辑
    # ...
```

### Excel特性处理

| 特性 | 处理方式 |
|------|----------|
| 多工作表 | 每个工作表生成一张图片 |
| 合并单元格 | 拆分为单独单元格 |
| 公式 | 只显示计算结果 |
| 数据格式 | 转换为字符串 |
| 空单元格 | 显示为空字符串 |
| 宽表格 | 自动调整宽度 |

### 关键参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| 最大宽度 | 限制图片宽度 | 2000 |
| 最小宽度 | 最小图片宽度 | 800 |
| 行高 | 每行像素高度 | 30 |
| 字体大小 | 表格文字大小 | 16 |
| 列宽计算 | 根据宽度自动 | width / col_count |

---

## 图片解析流程

### 流程图

```
图片文件 (.png/.jpg/.jpeg/.gif/.bmp/.webp)
    ↓
[步骤1] 读取图片文件
    with open(image_path, "rb") as f:
        img_data = f.read()
    ↓
[步骤2] 获取图片尺寸
    from PIL import Image
    img = Image.open(image_path)
    width, height = img.size
    ↓
[步骤3] 转换为PNG格式
    img.save(target_path, format='PNG')
    ↓
[步骤4] 转换为base64
    b64 = base64.b64encode(img_data).decode('utf-8')
    ↓
返回单张图片信息
```

### 技术实现

```python
from PIL import Image
import base64

# 1. 读取图片
with open(image_path, "rb") as f:
    img_data = f.read()

# 2. 获取尺寸
img = Image.open(image_path)
width, height = img.size

# 3. 转PNG（如果需要）
if img.format != 'PNG':
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    img_data = buffer.getvalue()

# 4. 转base64
b64 = base64.b64encode(img_data).decode('utf-8')

return [{
    "base64": b64,
    "width": width,
    "height": height,
    "page": 1
}]
```

### 支持的图片格式

| 格式 | 扩展名 | 说明 |
|------|--------|------|
| PNG | `.png` | 无损压缩，推荐使用 |
| JPEG | `.jpg`, `.jpeg` | 有损压缩 |
| GIF | `.gif` | 支持动画（只取第一帧） |
| BMP | `.bmp` | 无位图，无压缩 |
| WebP | `.webp` | 现代格式，压缩效率高 |

---

## 文本文件解析流程

### 流程图

```
文本文件 (.txt)
    ↓
[步骤1] 自动检测文件编码
    尝试: utf-8 → gbk → gb2312 → gb18030 → big5 → latin-1
    ↓
[步骤2] 读取文本内容
    content = response.content.decode(encoding, errors='ignore')
    ↓
[步骤3] 规则转换为Markdown
    ├─ 全大写短行 → 二级标题 (##)
    ├─ 数字+点+空格开头 → 列表项 (-)
    ├─ 短行且独立 → 标题 (##)
    └─ 其他行 → 普通段落
    ↓
[步骤4] 清理格式
    ├─ 最多保留2个连续空行
    ├─ 去除多余空格
    └─ 清理末尾空行
    ↓
返回Markdown文本
```

### 技术实现

```python
def text_to_markdown(text: str) -> str:
    """将纯文本转换为Markdown格式"""

    if not text:
        return ""

    lines = text.split('\n')
    result = []
    consecutive_empty = 0

    for line in lines:
        stripped = line.strip()

        # 空行处理（最多保留2个）
        if not stripped:
            consecutive_empty += 1
            if consecutive_empty <= 2:
                result.append('')
            continue
        else:
            consecutive_empty = 0

        # 规则1: 全大写的行作为二级标题
        if (len(stripped) >= 4 and len(stripped) <= 100 and
            stripped.isupper() and
            not any(c in stripped for c in '，。！？；："\'（）【】《》')):
            result.append(f"## {stripped}")
            continue

        # 规则2: 数字+点+空格开头的列表项
        import re
        if re.match(r'^\d+\.\s+', stripped):
            result.append(f"- {stripped}")
            continue

        # 规则3: 破折号/星号开头的列表项
        if stripped.startswith('- ') or stripped.startswith('* '):
            result.append(stripped)
            continue

        # 规则4: 短行作为标题
        if (len(stripped) < 50 and
            not stripped.endswith('.') and
            not stripped.endswith('。')):
            result.append(f"## {stripped}")
            continue

        # 规则5: 其他行作为普通段落
        result.append(stripped)

    # 清理末尾空行
    while result and not result[-1]:
        result.pop()

    return '\n'.join(result)
```

### 编码检测策略

```
按优先级尝试编码：
1. UTF-8
2. GBK
3. GB2312
4. GB18030
5. Big5 (繁体中文)
6. Latin-1 (保底)

检测方式：尝试解码，检查是否包含乱码字符（）
```

### 转换规则

| 原文本特征 | 转换结果 | 示例 |
|-----------|---------|------|
| 全大写且4-100字符 | `## 标题` | `INTRODUCTION` → `## INTRODUCTION` |
| 数字+点+空格开头 | `- 列表项` | `1. 第一点` → `- 第一点` |
| `- ` 或 `* ` 开头 | 列表项 | `- 示例` → `- 示例` |
| 短行(<50字符)且无句号 | `## 标题` | `第一章` → `## 第一章` |
| 其他行 | 普通段落 | `这是内容` → `这是内容` |
| 空行 | 空行 | - |

### 优势

- ✅ 不需要绘图和LLM视觉解析，效率高
- ✅ 自动检测多种中文编码
- ✅ 规则转换保持文本结构
- ✅ 直接返回Markdown格式

---

## 大模型视觉解析流程

### 流程图

```
图片列表 (base64)
    ↓
[线程池] 创建并发线程
    ThreadPoolExecutor(max_workers=visual_concurrency)
    ↓
[线程1] 图片1 → LLM API → Markdown1
[线程2] 图片2 → LLM API → Markdown2
[线程3] 图片3 → LLM API → Markdown3
...
[线程N] 图片N → LLM API → MarkdownN
    ↓
[结果收集] 按顺序收集所有结果
    results[page-1] = markdown_content
    ↓
[合并] 合并为最终Markdown
    final_markdown = "\n\n".join(results)
    ↓
输出最终结果
```

### 技术实现

```python
from concurrent.futures import ThreadPoolExecutor, as_completed

def parse_images(images: List[Dict]) -> List[str]:
    """多线程并发解析"""
    
    # 1. 创建线程池
    with ThreadPoolExecutor(max_workers=15) as executor:
        
        # 2. 提交所有任务
        future_to_index = {
            executor.submit(parse_single_image, img): i
            for i, img in enumerate(images, 1)
        }
        
        # 3. 按顺序收集结果
        results = [None] * len(images)
        
        # 4. 处理完成的任务
        for future in as_completed(future_to_index):
            index = future_to_index[future]
            try:
                result = future.result()
                results[index - 1] = result
            except Exception as e:
                results[index - 1] = ""
    
    # 5. 合并结果
    return "\n\n".join(filter(None, results))

def parse_single_image(image_info: Dict) -> str:
    """单张图片解析"""
    
    # 1. 调用LLM API
    response = llm_client.parse_image(
        image_base64=image_info["base64"],
        prompt=get_prompt("pdf")  # 或其他文档类型
    )
    
    # 2. 返回结果
    if response.success:
        return response.content
    else:
        return ""
```

### LLM请求格式

```python
{
    "model": "qwen3.5-35b-a3b",
    "messages": [
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": "data:image/png;base64,{base64_data}"
                    }
                },
                {
                    "type": "text",
                    "text": "{解析提示词}"
                }
            ]
        }
    ],
    "temperature": 0.1,
    "max_tokens": 8192,
    "timeout": 300
}
```

### 重试机制

```
请求失败 → 重试第1次 → 等待 base_delay
     ↓ 失败
     ↓
请求失败 → 重试第2次 → 等待 base_delay * 2
     ↓ 失败
     ↓
...
     ↓
请求失败 → 重试第N次 → 等待 max_delay
     ↓ 失败
     ↓
返回失败结果
```

### 关键参数

| 参数 | 说明 | 本地环境 | 生产环境 |
|------|------|----------|----------|
| visual_concurrency | 并发线程数 | 20 | 20 |
| max_retries | 最大重试次数 | 5 | 5 |
| base_delay | 基础延迟(秒) | 2.0 | 2.0 |
| max_delay | 最大延迟(秒) | 30.0 | 30.0 |
| timeout | 超时时间(秒) | 300 | 300 |
| max_tokens | 最大输出 | 8192 | 8192 |
| temperature | 温度参数 | 0.0 | 0.0 |

---

## 提示词策略

### 提示词选择逻辑

```
输入: 文档类型 + 场景类型
    ↓
优先级1: 场景提示词
    ├─ table_dense → TABLE_DENSE_PROMPT
    ├─ academic → ACADEMIC_PAPER_PROMPT
    ├─ technical → TECHNICAL_DOC_PROMPT
    ├─ bilingual → BILINGUAL_PROMPT
    └─ low_quality → LOW_QUALITY_IMAGE_PROMPT
    ↓ (无场景)
优先级2: 文档类型提示词
    ├─ pdf → PDF_PARSE_PROMPT
    ├─ word → WORD_PARSE_PROMPT
    ├─ ppt → PPT_PARSE_PROMPT
    ├─ excel → EXCEL_PARSE_PROMPT
    ├─ image → IMAGE_OCR_PROMPT
    └─ text → TEXT_PARSE_PROMPT
    ↓ (无类型)
默认提示词: VISUAL_PARSE_PROMPT
```

### 提示词文件结构

```
prompts.py
├── VISUAL_PARSE_PROMPT        # 通用视觉解析提示词
├── PDF_PARSE_PROMPT            # PDF专用提示词
├── WORD_PARSE_PROMPT           # Word专用提示词
├── PPT_PARSE_PROMPT            # PPT专用提示词
├── EXCEL_PARSE_PROMPT          # Excel专用提示词
├── IMAGE_OCR_PROMPT           # 图片OCR提示词
├── TEXT_PARSE_PROMPT           # 文本提示词
├── TABLE_DENSE_PROMPT         # 表格密集型
├── ACADEMIC_PAPER_PROMPT      # 学术论文
├── TECHNICAL_DOC_PROMPT       # 技术文档
├── BILINGUAL_PROMPT           # 双语文档
└── LOW_QUALITY_IMAGE_PROMPT   # 低质量图片
```

### 使用方式

```python
from prompts import PromptSelector, get_prompt

# 方式1: 使用选择器
selector = PromptSelector()
prompt = selector.get_prompt(doc_type="pdf", scenario="academic")

# 方式2: 使用快捷函数
prompt = get_prompt(doc_type="word")
prompt = get_prompt(scenario="table_dense")

# 方式3: 默认提示词
prompt = get_prompt()
```

---

## 配置管理

### 配置文件结构

```
config.py (环境配置)
├── ENVIRONMENT                 # 当前环境选择
├── MODEL_CONFIGS              # 模型配置
│   ├── local
│   ├── test
│   └── production
├── CONCURRENCY_CONFIGS        # 并发配置
│   ├── local
│   ├── test
│   └── production
├── RETRY_CONFIGS              # 重试配置
│   ├── local
│   ├── test
│   └── production
├── PATH_CONFIGS               # 路径配置
│   ├── local
│   ├── test
│   └── production
└── API_CONFIGS                # API配置
    ├── local
    ├── test
    └── production
```

### 环境切换

```python
# 方式1: 修改文件
# config.py 第一行
ENVIRONMENT = "production"  # 或 "local", "test"

# 方式2: 环境变量
# 终端: ENVIRONMENT=production python api.py
# 或在代码中: os.environ["ENVIRONMENT"] = "production"

# 方式3: 使用配置类
from config import EnvironmentConfig

config = EnvironmentConfig("production")
config.switch_environment("test")
```

### 配置使用

```python
from config import get_config_instance

# 获取配置实例
config = get_config_instance()

# 访问配置
model_url = config.model_config['url']
max_workers = config.concurrency_config['visual_concurrency']
api_port = config.api_config['port']

# 打印当前配置
config.print_current_config()

# 确保目录存在
config.ensure_dirs()
```

---

## 完整调用链

```
用户请求
    ↓
FastAPI (异步接收)
    ↓
解析文档 (在独立线程池中执行)
    ├─ 下载 → FileDownloader
    │   ├─ PPT文本提取（python-pptx）
    │   ├─ TXT编码检测
    │   └─ 保存文件（其他类型）
    ├─ 转换 → DocumentConverter
    │   ├─ PDF → PyMuPDF → 图片列表
    │   ├─ Word → docx2pdf / python-docx → 图片列表
    │   ├─ Excel → openpyxl/xlrd → 图片列表
    │   └─ Image → 直接加载 → 图片列表
    ├─ PPT/TXT处理 → text_to_markdown → Markdown
    └─ 解析 → VisualParserEngine (多线程)
        └─ 每个线程 → LLM视觉解析 → Markdown
    ↓
合并结果
    ↓
返回响应
```

---

## 性能优化建议

| 优化点 | 建议 |
|--------|------|
| 并发数 | 根据API承载能力调整 visual_concurrency |
| 超时设置 | 大文档适当增加 timeout |
| 重试策略 | 生产环境启用更多重试 |
| 图片DPI | 降低DPI可提高转换速度 |
| 内存控制 | 处理超大文件时注意内存使用 |

---

## 故障排查

| 问题 | 可能原因 | 解决方案 |
|------|----------|----------|
| Word转换失败 | docx2pdf不可用 | 检查docx2pdf安装或使用ZIP直接解析 |
| Python-docx读取失败 | 文件损坏 | 使用ZIP直接解析 |
| PPT转换空白 | 幻灯片无文本内容 | 检查PPT是否只包含图片 |
| Excel表格错位 | 列宽计算问题 | 调整max_width参数 |
| LLM解析失败 | API密钥错误或超时 | 检查配置和网络连接 |
| 内存不足 | 并发过高 | 降低并发数 |
| TXT乱码 | 编码检测失败 | 手动指定编码检查文件 |