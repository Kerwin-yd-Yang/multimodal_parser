# API入参和出参对比文档

生成时间: 2026-06-15

## 一、入参对比

### 1. 生产环境API (final_20260604/生产环境)

```python
@功能路由("/parse")
async def api_parse_report(request: Dict[str, Any]):
```

**入参结构：**

| 参数名 | 类型 | 必填 | 说明 |
|--------|------|------|------|
| id | string | ✅ 是 | 报告ID |
| title | string | ✅ 是 | 报告标题 |
| source_name | string | ✅ 是 | 来源名称 |
| article_source | string | ✅ 是 | 文章来源(1或2) |
| publish_time | string | ✅ 是 | 发布时间 |
| url | string | ❌ 否 | PDF附件URL（与content二选一） |
| content | string | ❌ 否 | 报告内容（与url二选一） |

**入参示例：**
```json
{
  "id": "RPT001",
  "title": "农产品市场周报",
  "source_name": "上海钢联",
  "article_source": "1",
  "publish_time": "2026-06-15",
  "url": "https://example.com/report.pdf"
}
```

---

### 2. 当前multimodal_parser API

```python
class ParseRequest(BaseModel):
```

**入参结构：**

| 参数名 | 类型 | 必填 | 说明 |
|--------|------|------|------|
| url | HttpUrl | ❌ 否 | 文档URL，与content二选一 |
| content | string | ❌ 否 | 文档内容，与url二选一 |
| enable_post_process | bool | ❌ 否 | 是否启用后处理（默认True） |
| enable_viewpoint_filter | bool | ❌ 否 | 是否启用过滤无效主体（默认True） |
| enable_viewpoint_split | bool | ❌ 否 | 是否启用拆分复合主体（默认True） |
| enable_viewpoint_unify | bool | ❌ 否 | 是否启用品种名称统一（默认True） |
| enable_viewpoint_dedup | bool | ❌ 否 | 是否启用品种去重（默认True） |
| enable_viewpoint_tag_match | bool | ❌ 否 | 是否启用tag_id匹配（默认True） |
| enable_viewpoint_emotion_normalize | bool | ❌ 否 | 是否启用情绪标准化（默认True） |
| enable_viewpoint_simplify | bool | ❌ 否 | 是否启用观点精简（默认True） |
| enable_core_content | bool | ❌ 否 | 是否启用核心内容（默认True） |

**入参示例：**
```json
{
  "url": "https://example.com/report.pdf",
  "content": "这是一段文本内容...",
  "enable_post_process": true,
  "enable_viewpoint_emotion_normalize": true,
  "enable_viewpoint_simplify": true,
  "enable_core_content": true
}
```

---

### 3. 入参差异总结

| 维度 | 生产环境 | 当前multimodal_parser | 差异 |
|------|----------|----------------------|------|
| 必填参数数量 | 5个 | 0个 | 生产环境要求更多元数据 |
| content/url | 二选一（默认优先url） | 二选一 | ✅ 一致 |
| 元数据字段 | id, title, source_name, article_source, publish_time | 无 | ❌ 缺失 |
| 后处理控制参数 | 无，自动执行 | 10个可配置参数 | ❓ 差异化（当前更灵活） |
| 参数风格 | 业务导向 | 技术导向 | 差异化 |

---

## 二、出参对比

### 1. 生产环境API输出

**输出结构：**

```json
{
  "success": true,
  "pdf_name": "农产品市场周报",
  "research_subjects": [
    {
      "research_subject": "铜",
      "research_subject_disambiguated": "",
      "main_viewpoint": "预计下周价格将继续维持震荡偏强走势",
      "simplified_viewpoint": "震荡偏强",
      "sentiment": "震荡偏强",
      "sentiment_value": "4",
      "tag_id": "003",
      "name_root": "有色金属>铜"
    }
  ],
  "summary": "本周市场震荡偏强，关注下周走势变化...",
  "core_content": "研究主体：铜\n核心观点：预计下周价格将继续维持震荡偏强走势",
  "highlights": "1. 供应端收紧\n2. 需求端回暖",
  "id": "RPT001",
  "title": "农产品市场周报",
  "source_name": "上海钢联",
  "article_source": "1",
  "publish_time": "2026-06-15",
  "processing_time": 45.32
}
```

**出参字段说明：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| success | bool | 是否成功处理 |
| pdf_name | string | 报告名称 |
| research_subjects | array | 研究主体列表 |
| summary | string | 研报摘要（150-200字） |
| core_content | string | 核心内容汇总 |
| highlights | string/null | 研究亮点列表 |
| id | string | 报告ID |
| title | string | 报告标题 |
| source_name | string | 来源名称 |
| article_source | string | 文章来源(1或2) |
| publish_time | string | 发布时间 |
| error | string | 错误信息（失败时） |
| processing_time | float | 处理耗时（秒） |

**研究主体内部字段（根据output_config.py配置）：**

| 字段名 | 是否启用 | 说明 |
|--------|----------|------|
| research_subject | ✅ True | 研究主体名称 |
| research_subject_disambiguated | ❌ False | 消歧后的研究主体（已禁用） |
| main_viewpoint | ✅ True | 主体观点 |
| simplified_viewpoint | ✅ True | 精简观点 |
| sentiment | ✅ True | 品种情绪 |
| sentiment_code | ❌ False | 品种情绪代码（UP/DOWN等，已禁用） |
| sentiment_value | ✅ True | 品种情绪数值（1-5） |
| tag_id | ✅ True | 标签ID |
| name_root | ✅ True | 名称根路径 |

---

### 2. 当前multimodal_parser API输出

**输出结构：**

```json
{
  "success": true,
  "markdown": "# 文档标题\n\n这是一段内容...",
  "error": null,
  "file_type": "pdf",
  "processing_time": 3.52,
  "summary": "本周市场震荡偏强，关注下周走势变化...",
  "viewpoints": [
    {
      "研究主体": "铜",
      "研究主体_原始": "沪铜",
      "主体观点": "震荡偏强",
      "主体观点_原始": "预计下周价格将继续维持震荡偏强走势",
      "品种情绪": "震荡偏强",
      "品种情绪_原始": "偏强",
      "品种情绪_英文": "WORKING_S",
      "品种情绪_数字": "4",
      "tag_id": "003",
      "name_root": "有色金属>铜"
    }
  ],
  "core_contents": [...],
  "viewpoint_raw_count": 3,
  "viewpoint_filtered_count": 1,
  "viewpoint_split_count": 0,
  "viewpoint_unified_count": 1,
  "viewpoint_dedup_count": 0,
  "viewpoint_normalized_count": 1,
  "viewpoint_simplified_count": 1
}
```

**出参字段说明：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| success | bool | 是否成功处理 |
| markdown | string | 解析后的Markdown内容 |
| error | string/null | 错误信息 |
| file_type | string | 文件类型（pdf/image/word/excel/ppt/text） |
| processing_time | float | 处理耗时（秒） |
| summary | string | 摘要（150-200字） |
| viewpoints | array | 核心观点列表 |
| core_contents | array | 核心内容列表 |
| viewpoint_raw_count | int | 原始观点数量 |
| viewpoint_filtered_count | int | 过滤数量 |
| viewpoint_split_count | int | 拆分数量 |
| viewpoint_unified_count | int | 统一数量 |
| viewpoint_dedup_count | int | 去重数量 |
| viewpoint_normalized_count | int | 情绪标准化数量 |
| viewpoint_simplified_count | int | 观点精简数量 |

**研究观点内部字段：**

| 字段名 | 说明 |
|--------|------|
| 研究主体 | 标准化后的研究主体名称 |
| 研究主体_原始 | 原始研究主体名称 |
| 主体观点 | 观点内容（已精简） |
| 主体观点_原始 | 原始观点内容 |
| 品种情绪 | 标准化后的情绪（4震荡偏强） |
| 品种情绪_原始 | 原始情绪 |
| 品种情绪_英文 | 英文代码（WORKING_S） |
| 品种情绪_数字 | 数字代码（4） |
| tag_id | 品种分类标签ID |
| name_root | 品种分类路径 |

---

### 3. 出参差异总结

| 维度 | 生产环境 | 当前multimodal_parser | 差异 |
|------|----------|----------------------|------|
| 顶层字段 | 12个 | 16个 | 差异化 |
| 研究主体列表字段名 | 英文下划线 | 中文驼峰 | ❌ 命名不一致 |
| 简化观点字段 | `simplified_viewpoint` | `主体观点`（已精简） | ❌ 命名不一致 |
| 主观点字段 | `main_viewpoint` | `主体观点_原始` | ❌ 命名不一致 |
| 情绪字段 | `sentiment` | `品种情绪` | ❌ 命名不一致 |
| 情绪数值 | `sentiment_value` | `品种情绪_数字` | ❌ 命名不一致 |
| 消歧字段名 | `research_subject_disambiguated` | `研究主体_原始` | ❌ 命名不一致 |
| Markdown内容 | 无 | 有 `markdown` 字段 | 差异化（当前特有） |
| 文件类型 | 不包含 | 有 `file_type` 字段 | 差异化（当前特有） |
| 核心内容格式 | `core_content` 拼接字符串 | `core_contents` 数组 | ❌ 结构不一致 |
| 研究亮点 | `highlights` 列表/字符串 | 无 | ❌ 缺失 |
| 元数据字段 | id, title, source_name, article_source, publish_time | 无 | ❌ 缺失 |
| 后处理统计 | 无 | 各项统计数量 | 差异化（当前特有） |

---

## 三、修改建议

### 3.1 入参修改

需要从multimodal_parser添加以下必填字段：

```python
class ParseRequest(BaseModel):
    url: Optional[HttpUrl] = None
    content: Optional[str] = None

    # 新增：必填的元数据字段
    id: str                      # 必填：报告ID
    title: str                   # 必填：报告标题
    source_name: str             # 必填：来源名称
    article_source: str          # 必填：文章来源(1或2)
    publish_time: str            # 必填：发布时间

    # 保留：技术控制参数（可选）
    enable_post_process: bool = True
    enable_viewpoint_filter: bool = True
    enable_viewpoint_split: bool = True
    enable_viewpoint_unify: bool = True
    enable_viewpoint_dedup: bool = True
    enable_viewpoint_tag_match: bool = True
    enable_viewpoint_emotion_normalize: bool = True
    enable_viewpoint_simplify: bool = True
    enable_core_content: bool = True
```

### 3.2 出参修改

需要统一研究主体字段命名：

| 当前字段名 | 目标字段名 |
|-----------|----------|
| `研究主体` | `research_subject` |
| `研究主体_原始` | `research_subject_disambiguated` |
| `主体观点`（已精简） | `simplified_viewpoint` |
| `主体观点_原始` | `main_viewpoint` |
| `品种情绪` | `sentiment` |
| `品种情绪_数字` | `sentiment_value` |
| `tag_id` | `tag_id` |
| `name_root` | `name_root` |

新增缺失字段：

- `pdf_name` - 从title或id生成
- `core_content` - 拼接核心内容字符串
- `highlights` - 研究亮点（需要添加提取逻辑）
- `id` - 回传输入的id
- `title` - 回传输入的title
- `source_name` - 回传输入的source_name
- `article_source` - 回传输入的article_source
- `publish_time` - 回传输入的publish_time

可选：根据output_config.py灵活控制输出字段

### 3.3 出参结构调整

**建议输出结构（对标生产环境）：**

```json
{
  "success": true,
  "pdf_name": "农产品市场周报",
  "research_subjects": [
    {
      "research_subject": "铜",
      "research_subject_disambiguated": "沪铜",
      "main_viewpoint": "预计下周价格将继续维持震荡偏强走势",
      "simplified_viewpoint": "震荡偏强",
      "sentiment": "震荡偏强",
      "sentiment_value": "4",
      "tag_id": "003",
      "name_root": "有色金属>铜"
    }
  ],
  "summary": "本周市场震荡偏强，关注下周走势变化...",
  "core_content": "研究主体：铜\n核心观点：预计下周价格将继续维持震荡偏强走势\n主要研究逻辑：供应端收紧，需求端回暖",
  "highlights": "1. 供应端收紧\n2. 需求端回暖",
  "id": "RPT001",
  "title": "农产品市场周报",
  "source_name": "上海钢联",
  "article_source": "1",
  "publish_time": "2026-06-15",
  "processing_time": 45.32
}
```

---

## 四、关键字段映射表

### 4.1 入参映射

| 功能 | 生产环境 | multimodal_parser | 说明 |
|------|----------|-------------------|------|
| 文档URL | url | url | 一致 |
| 文档内容 | content | content | 一致 |
| 报告ID | id | **缺失** | 需要新增 |
| 报告标题 | title | **缺失** | 需要新增 |
| 来源名称 | source_name | **缺失** | 需要新增 |
| 文章来源 | article_source | **缺失** | 需要新增 |
| 发布时间 | publish_time | **缺失** | 需要新增 |

### 4.2 出参映射

| 功能字段 | 生产环境 | multimodal_parser | 说明 |
|---------|----------|-------------------|------|
| 成功标识 | success | success | 一致 |
| 报告名称 | pdf_name | **缺失** | 需要从id/title生成 |
| 研究主体列表 | research_subjects | viewpoints | 名称不一致 |
| 研究主体名称 | research_subject | 研究主体 | 命名不一致 |
| 研究主体消歧 | research_subject_disambiguated | 研究主体_原始 | 命名不一致 |
| 主观点 | main_viewpoint | 主体观点_原始 | 命名不一致 |
| 简化观点 | simplified_viewpoint | 主体观点 | 命名不一致 |
| 品种情绪 | sentiment | 品种情绪 | 命名不一致 |
| 情绪数值 | sentiment_value | 品种情绪_数字 | 命名不一致 |
| 品种分类ID | tag_id | tag_id | 一致 |
| 品种路径 | name_root | name_root | 一致 |
| 摘要 | summary | summary | 一致 |
| 核心内容 | core_content（字符串） | core_contents（数组） | 格式不一致 |
| 研究亮点 | highlights | **缺失** | 需要新增提取逻辑 |
| 报告ID | id | **缺失** | 需要回传 |
| 报告标题 | title | **缺失** | 需要回传 |
| 来源名称 | source_name | **缺失** | 需要回传 |
| 文章来源 | article_source | **缺失** | 需要回传 |
| 发布时间 | publish_time | **缺失** | 需要回传 |
| 处理时间 | processing_time | processing_time | 一致 |
| 错误信息 | error | error | 一致 |
| Markdown解析结果 | **无** | markdown | 当前特有，可保留 |
| 文件类型 | **无** | file_type | 当前特有，可保留 |
| 后处理统计 | **无** | viewpoint_*_count | 当前特有，可保留 |

---

## 五、注意事项

1. **字段命名风格**：生产环境使用英文下划线风格（`sentiment_value`），当前使用中文驼峰风格（`品种情绪_数字`）
2. **必填性**：生产环境有5个必填元数据字段，当前无必填字段
3. **处理流程**：当前API的后处理参数更多更灵活，生产环境自动执行所有处理
4. **输出配置**：生产环境有`output_config.py`控制输出字段，当前为固定输出
5. **研究亮点**：生产环境包含研究亮点提取，当前API缺失此功能
6. **core_content格式**：生产环境为拼接字符串，当前为数组

---

## 六、执行计划

为了实现对标，需要完成以下工作：

1. ✅ 分析完成：对比文档已生成
2. ⏳ 待执行：修改入参模型添加必填元数据字段
3. ⏳ 待执行：修改出参模型统一字段命名
4. ⏳ 待执行：实现研究亮点提取功能
5. ⏳ 待执行：修改core_content输出格式
6. ⏳ 待执行：修改API返回结果构建逻辑
7. ⏳ 待执行：测试验证修改后的接口

---
