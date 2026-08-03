# 测试脚本使用说明

## 📋 脚本概述

`test.py` 是一个自动化测试脚本，用于测试多模态文档解析器的功能。

### 主要功能

1. ✅ 从 `test/文件目录.xlsx` 中读取原始URL
2. ✅ 调用API解析文档（直接使用URL）
3. ✅ 将结果保存为对应的 `.md` 文件（使用本地文件名命名）
4. ✅ 生成详细的测试统计报告

---

## 🚀 快速开始

### 步骤1: 启动API服务

首先需要启动多模态文档解析器API服务：

```bash
python api.py
```

### 步骤2: 运行测试脚本

```bash
python test.py
```

---

## 📁 目录结构

```
multimodal_parser/
├── api.py                    # API服务（需要先启动）
├── test.py                   # 测试脚本
├── test/
│   ├── 文件目录.xlsx          # Excel文件，包含原始URL和本地文件名
│   │   ├── 原始URL           # 网络上的文件地址
│   │   ├── 本地文件名         # 本地保存的文件名
│   │   ├── 本地相对路径       # 本地文件相对路径
│   │   ├── 本地完整路径       # 本地文件完整路径
│   │   └── 文件类型          # 文件扩展名
│   └── output/               # 输出目录（自动创建）
│       ├── cdb29c84166d341803b56b4efd90b388.md
│       ├── 3be3464adf898bcdb5ca2e9102260a46.md
│       └── test_report.txt    # 测试报告
```

---

## 📊 Excel文件结构

`test/文件目录.xlsx` 包含以下列：

| 列名 | 说明 | 示例 |
|------|------|------|
| 原始URL | 网络上的文件地址 | `https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com/...` |
| 本地文件名 | 本地保存的文件名 | `cdb29c84166d341803b56b4efd90b388.pptx` |
| 本地相对路径 | 本地文件相对路径 | `files/cdb29c84166d341803b56b4efd90b388.pptx` |
| 本地完整路径 | 本地文件完整路径 | `F:\工作相关\...\test\files\cdb29c84166d341803b56b4efd90b388.pptx` |
| 文件类型 | 文件扩展名 | `.PPTX` |

**注意**: 脚本只使用 `原始URL` 和 `本地文件名` 两列

---

## ⚙️ 命令行参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--api-url` | string | `http://127.0.0.1:8010/parse` | API接口地址 |
| `--excel-path` | Path | `./test/文件目录.xlsx` | Excel文件路径 |
| `--output-dir` | Path | `./test/output` | 输出目录 |

### 使用示例

```bash
# 默认方式
python test.py

# 指定API地址
python test.py --api-url http://192.168.1.100:8010/parse

# 指定Excel文件
python test.py --excel-path /path/to/test/文件目录.xlsx

# 指定输出目录
python test.py --output-dir /path/to/output

# 组合使用
python test.py --api-url http://localhost:8010/parse --output-dir ./test/results
```

---

## 📄 输出文件格式

### 单个文件解析结果 (`.md`)

每个测试文件会生成一个对应的Markdown文件，包含以下信息：

```markdown
# 解析结果: cdb29c84166d341803b56b4efd90b388.pptx

**文件名**: cdb29c84166d341803b56b4efd90b388.pptx
**文件类型**: pptx
**解析状态**: ✅ 成功
**处理耗时**: 2.85秒

---

## 解析内容

# 文档标题

这是一段内容...

[更多解析内容]
```

**失败时的输出格式**:

```markdown
# 解析结果: 某个文件.pdf

**文件名**: 某个文件.pdf
**文件类型**: pdf
**解析状态**: ❌ 失败
**处理耗时**: 1.23秒

---

## 错误信息

```
下载失败: HTTP 404 Not Found
```

## 解析内容

*（无内容）*
```

---

## 📊 测试报告 (test_report.txt)

测试结束后会生成详细的统计报告：

```
测试报告
================================================================================
测试时间: 2026-06-11 16:00:00
API地址: http://127.0.0.1:8010/parse
总计文件: 41
成功: 39
失败: 2
成功率: 95.1%

详细结果:
--------------------------------------------------------------------------------
  1. ✅ cdb29c84166d341803b56b4efd90b388.pptx (2.85s)
  2. ✅ 3be3464adf898bcdb5ca2e9102260a46.pptx (3.12s)
  3. ✅ b18e15071969e3b897cad05fb00ce3bd.pdf (3.52s)
  4. ❌ 某个文件.pdf (0.50s) - 下载失败: HTTP 404
  ...
```

---

## 🎯 工作流程

```
test/文件目录.xlsx
    ↓
    读取 "原始URL" 和 "本地文件名" 列
    ↓
    调用API: POST /parse (使用原始URL)
    ↓
    解析文档（下载 → 转换 → LLM视觉解析）
    ↓
    保存结果: test/output/{本地文件名}.md
```

---

## 📝 运行日志示例

```
================================================================================
多模态文档解析器 - 测试脚本
================================================================================
API地址: http://127.0.0.1:8010/parse

检查API可用性...
✅ API服务正常运行

从Excel中加载了 41 个URL

开始处理 41 个文件...

[1/41] 处理文件: cdb29c84166d341803b56b4efd90b388.pptx
  URL: https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/...
  ✅ 解析成功，耗时: 2.85秒
结果已保存: F:\...\test\output\cdb29c84166d341803b56b4efd90b388.pptx.md

[2/41] 处理文件: 3be3464adf898bcdb5ca2e9102260a46.pptx
  URL: https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com/data-spider/...
  ✅ 解析成功，耗时: 3.12秒
结果已保存: F:\...\test\output\3be3464adf898bcdb5ca2e9102260a46.pptx.md
...

================================================================================
测试完成
================================================================================
总计: 41 个文件
成功: 39 个
失败: 2 个
成功率: 95.1%
输出目录: F:\...\test\output

失败的文件:
  - 某个文件.pdf: 下载失败: HTTP 404

测试报告已保存: F:\...\test\output\test_report.txt
```

---

## ⚠️ 常见问题

### 1. API服务不可用

**错误信息**:
```
❌ API服务不可用: Connection refused
请先启动API服务: python api.py
```

**解决方案**: 先启动API服务
```bash
python api.py
```

### 2. Excel文件不存在

**错误信息**:
```
Excel文件不存在: ./test/文件目录.xlsx
没有找到测试URL
```

**解决方案**: 确保 `test/文件目录.xlsx` 文件存在

### 3. Excel格式错误

**错误信息**:
```
Excel文件缺少必要的列: 原始URL
```

**解决方案**: 确保Excel文件包含 `原始URL` 和 `本地文件名` 两列

### 4. 超时

**错误信息**:
```
请求超时: https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com/...
```

**解决方案**: 
- 检查网络连接
- 检查API服务状态
- 确保URL可以正常访问

---

## 📦 输出文件清理

### 清理输出文件

```bash
# 清理所有输出文件
rm -rf test/output/*

# 清理特定文件
rm test/output/*.md
```

---

## 🎨 自定义测试

### 修改Excel文件

编辑 `test/文件目录.xlsx`，添加或删除需要测试的URL：

| 原始URL | 本地文件名 |
|---------|-----------|
| `https://example.com/file.pdf` | `file.pdf` |
| `https://example.com/doc.docx` | `doc.docx` |

### 修改脚本行为

编辑 `test.py` 文件：

1. **修改超时时间**:
```python
response = requests.post(api_url, json=request_data, timeout=300)  # 5分钟超时
```

2. **修改输出格式**:
```python
content.append(f"**自定义字段**: {自定义值}")
```

---

## 📞 技术支持

如遇到问题，请检查：

1. API服务是否正常运行
2. Excel文件是否存在且格式正确
3. 网络连接是否正常
4. 日志文件 `data/logs/` 中的错误信息

---

## 🔄 与原版本的差异

### 旧版本（已废弃）
- 从 `test/files` 目录读取本地文件
- 启动本地HTTP服务器提供文件访问

### 新版本（当前）
- 从 `test/文件目录.xlsx` 读取原始URL
- 直接使用网络URL调用API

**优势**:
- ✅ 更简单，无需本地服务器
- ✅ 直接测试网络URL下载功能
- ✅ 符合实际使用场景

---

**版本信息**:
- 脚本版本: v2.0
- 更新日期: 2026-06-11
- 状态: ✅ 可用