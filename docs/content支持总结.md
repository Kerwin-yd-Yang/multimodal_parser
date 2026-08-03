# test.py content支持总结

执行时间: 2026-06-15

## 一、修改背景

用户指出content参数支持是必要的。原API设计中url和content是二选一，但之前的test.py改造只考虑了url参数，需要添加content支持。

## 二、API参数规则

### 2.1 必填参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| url | string | 文档URL（与content二选一） |
| content | string | 文档内容（与url二选一） |
| id | string | 报告ID |
| title | string | 报告标题 |
| source_name | string | 来源名称 |
| article_source | string | 文章来源(1或2) |
| publish_time | string | 发布时间 |

**规则：url和content必须至少提供一个，不能同时为空。**

### 2.2 可选参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| enable_post_process | bool | 是否启用后处理（默认True） |
| enable_viewpoint_filter | bool | 是否启用过滤无效主体 |
| enable_viewpoint_split | bool | 是否启用拆分复合主体 |
| enable_viewpoint_unify | bool | 是否启用品种名称统一 |
| enable_viewpoint_dedup | bool | 是否启用品种去重 |
| enable_viewpoint_tag_match | bool | 是否启用tag_id匹配 |
| enable_viewpoint_emotion_normalize | bool | 是否启用情绪标准化 |
| enable_viewpoint_simplify | bool | 是否启用观点精简 |
| enable_core_content | bool | 是否启用核心内容 |

## 三、test.py修改内容

### 3.1 load_test_urls()函数

**修改前：**
```python
# 只支持URL
url = str(row['原始URL']).strip()
filename = str(row['本地文件名']).strip()

if url and filename:
    url_info = {
        'url': url,
        'filename': filename,
        ...
    }
```

**修改后：**
```python
# 支持URL和content
url = str(row['原始URL']).strip() if '原始URL' in df.columns and pd.notna(row['原始URL']) else None
content = str(row['content']).strip() if 'content' in df.columns and pd.notna(row['content']) else None
filename = str(row['本地文件名']).strip()

# 检查url和content至少有一个有值
has_url = bool(url and url != 'nan')
has_content = bool(content and content != 'nan')

if not has_url and not has_content:
    logger.warning(f"跳过第{idx+1}行：原始URL和content都为空")
    continue

url_info = {
    'url': url if has_url else None,
    'content': content if has_content else None,
    'filename': filename,
    ...
}
```

### 3.2 parse_document()函数

**修改前：**
```python
def parse_document(api_url: str, file_url: str, metadata: Dict[str, str], verbose: bool = True):
    request_data = {
        "url": file_url,
        "id": metadata.get('id', ''),
        ...
    }
```

**修改后：**
```python
def parse_document(api_url: str, url: str = None, content: str = None, metadata: Dict[str, str] = None, verbose: bool = True):
    # 检查url和content至少有一个有值
    has_url = bool(url and url != 'nan')
    has_content = bool(content and content != 'nan')

    if not has_url and not has_content:
        return {"success": False, "error": "url和content必须至少提供一个"}

    request_data = {
        "id": metadata.get('id', ''),
        ...
    }

    # 添加url或content
    if has_url:
        request_data["url"] = url
    if has_content:
        request_data["content"] = content
```

### 3.3 run_test()函数

**修改前：**
```python
for i, url_info in enumerate(test_urls, 1):
    file_url = url_info['url']
    ...
    result = parse_document(api_url, file_url, metadata, verbose=verbose)
    result["file_url"] = file_url
```

**修改后：**
```python
for i, url_info in enumerate(test_urls, 1):
    file_url = url_info.get('url')
    content = url_info.get('content')
    ...
    result = parse_document(api_url, url=file_url, content=content, metadata=metadata, verbose=verbose)
    result["url"] = file_url
    result["content"] = content
```

### 3.4 save_result()函数

添加content信息显示：
```python
# 添加输入源信息
if result.get('url'):
    content.append(f"**原始URL**: {result['url']}")
if result.get('content'):
    content.append(f"**Content长度**: {len(result['content'])} 字符")
```

## 四、Excel文件格式

### 4.1 必填列

| 列名 | 说明 | 示例 |
|------|------|------|
| 本地文件名 | 本地文件名 | 研报.pdf |

### 4.2 输入源列（至少一个）

| 列名 | 说明 | 示例 |
|------|------|------|
| 原始URL | 文档URL | https://example.com/report.pdf |
| content | 文档内容 | 这是一段文本内容... |

### 4.3 可选列（元数据）

| 列名 | 说明 | 示例 | 默认值 |
|------|------|------|--------|
| 报告ID | 报告ID | RPT001 | RPT0001（自动生成） |
| 报告标题 | 报告标题 | 农产品市场周报 | 文件名 |
| 来源名称 | 来源名称 | 上海钢联 | 测试来源 |
| 文章来源 | 文章来源(1或2) | 1 | 1 |
| 发布时间 | 发布时间 | 2026-06-15 | 当前日期 |

### 4.4 Excel示例

```
原始URL              | 本地文件名 | content                           | 报告ID  | ...
---------------------|-----------|-----------------------------------|--------| ...
https://.../r1.pdf | 研报1.pdf  |                                   | RPT001 | ...
                     | 研报2.pdf  | 这是一段纯文本内容，需要解析...  | RPT002 | ...
https://.../r3.pdf | 研报3.pdf  |                                   | RPT003 | ...
```

## 五、使用方式

### 5.1 使用URL解析

```bash
python test.py
```

Excel中填写`原始URL`列，留空`content`列。

### 5.2 使用Content解析

```bash
python test.py
```

Excel中填写`content`列，留空`原始URL`列。

### 5.3 混合使用

```bash
python test.py
```

Excel中可以同时包含`原始URL`和`content`列，每行选择其中一个填写。

### 5.4 手动调用API示例

**使用URL：**
```bash
curl -X POST http://localhost:8010/parse \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/report.pdf",
    "id": "RPT001",
    "title": "测试报告",
    "source_name": "测试来源",
    "article_source": "1",
    "publish_time": "2026-06-15"
  }'
```

**使用Content：**
```bash
curl -X POST http://localhost:8010/parse \
  -H "Content-Type: application/json" \
  -d '{
    "content": "这是一段需要解析的研报内容...",
    "id": "RPT002",
    "title": "测试报告",
    "source_name": "测试来源",
    "article_source": "1",
    "publish_time": "2026-06-15"
  }'
```

## 六、测试建议

1. **测试URL解析**
   - 使用包含`原始URL`列的Excel
   - 验证PDF下载和解析是否正常

2. **测试Content解析**
   - 使用包含`content`列的Excel
   - 验证纯文本内容解析是否正常

3. **测试混合解析**
   - 同时包含URL和Content
   - 验证两种方式都能正常工作

4. **测试参数验证**
   - 测试URL和Content都为空的情况
   - 验证错误提示是否正确

## 七、注意事项

1. **二选一规则**：url和content必须至少提供一个，不能同时为空
2. **优先级**：如果同时提供url和content，API中未明确优先级，按API实现处理
3. **Content长度**：Content过长可能影响解析性能，建议控制在合理范围内
4. **元数据必填**：无论使用URL还是Content，元数据参数（id, title等）都是必填的

---