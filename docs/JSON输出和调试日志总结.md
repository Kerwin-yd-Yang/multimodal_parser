# 结构化JSON输出和调试日志添加总结

执行时间: 2026-06-16

## 一、修改概述

参考生产环境的实现，为API和test.py添加：
1. 结构化JSON输出保存到统一文件
2. 完整的调试日志输出
3. 处理耗时和出参展示

## 二、API修改内容

### 2.1 新增JSON输出保存

**文件：** `api.py`

**新增功能：**
- 将每次API调用的结果保存到 `data/api_output/api_results.json`
- 使用追加模式，保留历史记录
- 每条记录包含时间戳、元数据和完整结果

**实现代码：**
```python
# ========== 保存结果到统一JSON文件 ==========
try:
    output_dir = Path("data/api_output")
    output_dir.mkdir(parents=True, exist_ok=True)
    filepath = output_dir / "api_results.json"

    record = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "id": report_id,
        "title": report_title,
        "result": filtered_result
    }

    # 读取现有数据（如果文件存在）
    all_data = {"results": []}
    if filepath.exists():
        with open(filepath, 'r', encoding='utf-8') as f:
            all_data = json.load(f)

    # 追加新结果
    all_data["results"].append(record)
    all_data["total_count"] = len(all_data["results"])

    # 写回文件
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

    logger.info(f"[保存] 结果已追加到统一文件: {filepath} (总数: {all_data['total_count']})")
except Exception as e:
    logger.warning(f"[保存] 保存结果失败: {e}")
```

### 2.2 新增调试日志输出

**新增功能：**
- 完整的JSON结构化输出到日志
- 包含处理时间、统计数据

**实现代码：**
```python
# ========== 调试输出JSON ==========
logger.info(f"[出参] {json.dumps(filtered_result, ensure_ascii=False, indent=2)}")
```

## 三、test.py修改内容

### 3.1 增强输出显示

**修改内容：**
- 在成功解析后显示完整的JSON响应（格式化后）
- 隐藏空值字段，使输出更清晰
- 对过长的JSON进行截断显示

**实现代码：**
```python
if verbose:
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
```

### 3.2 新增JSON文件输出

**新增功能：**
- 同时保存Markdown和JSON两种格式
- JSON文件使用与文件名同名的.json扩展名
- 保存完整的API响应结果

**实现代码：**
```python
def save_result(filename: str, result: Dict[str, Any], output_dir: Path, verbose: bool = True):
    # ... Markdown保存代码 ...

    # 写入JSON文件（结构化输出）
    try:
        output_json_file = output_dir / f"{file_path.stem}.json"
        with open(output_json_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        if verbose:
            print(f"  {Colors.success('💾')} JSON结果已保存: {output_json_file}")
    except Exception as e:
        if verbose:
            print(f"  {Colors.warning('⚠️')} JSON保存失败: {e}")
```

## 四、输出文件结构

### 4.1 API统一JSON文件

**文件路径：** `data/api_output/api_results.json`

**结构：**
```json
{
  "results": [
    {
      "timestamp": "2026-06-16 14:30:00",
      "id": "RPT001",
      "title": "测试报告",
      "result": {
        "success": true,
        "pdf_name": "测试报告",
        "research_subjects": [...],
        "summary": "...",
        "core_content": "...",
        "highlights": "...",
        "id": "RPT001",
        "title": "测试报告",
        ...
      }
    }
  ],
  "total_count": 1
}
```

### 4.2 test.py单条JSON文件

**文件路径：** `test/output/{filename}.json`

**内容：** 完整的API响应JSON

## 五、调试输出示例

### 5.1 API日志输出

```
================================================================================
[完成] 解析成功，耗时45.32秒
  Markdown长度: 12500字符
  摘要长度: 185字符
  核心观点数量: 3个 (原始3个)
  核心内容数量: 3个
  研究亮点: 有 (245字符)
  统计: 过滤0 拆分0 统一0 去重0 情绪标准化3 观点精简3
================================================================================
[出参] {
  "success": true,
  "pdf_name": "测试报告",
  "research_subjects": [
    {
      "research_subject": "铜",
      "research_subject_disambiguated": "沪铜",
      "main_viewpoint": "预计下周价格将继续维持震荡偏强走势",
      "simplified_viewpoint": "震荡偏强",
      ...
    }
  ],
  ...
}
================================================================================
```

### 5.2 test.py控制台输出

```
[1/1] 处理文件: 测试.pdf
  🔗 URL: https://example.com/test.pdf
  📋 元数据: id=RPT001, title=测试

  📡 请求URL: https://example.com/test.pdf
  📋 请求体:
    id: RPT001
    title: 测试
    source_name: 测试来源
    article_source: 1
    publish_time: 2026-06-16

  ⏱️ 响应时间: 45.32秒
  📊 HTTP状态码: 200

  ✅ 解析成功
  📊 研究主体数量: 3
  📊 摘要长度: 185 字符
  📊 核心内容长度: 1250 字符
  📋 完整响应JSON:
    {
      "success": true,
      "pdf_name": "测试报告",
      "research_subjects": [
        ...
      ],
      "summary": "...",
      ...
    }

  💾 JSON结果已保存: test/output/测试.json
  💾 Markdown结果已保存: test/output/测试.md
```

## 六、功能对比

| 功能 | 生产环境 | 当前实现 | 状态 |
|------|----------|---------|------|
| 统一JSON文件保存 | ✅ | ✅ | 已实现 |
| JSON结构化输出 | ✅ | ✅ | 已实现 |
| 时间戳记录 | ✅ | ✅ | 已实现 |
| 总数统计 | ✅ | ✅ | 已实现 |
| 完整JSON日志输出 | ✅ | ✅ | 已实现 |
| 处理耗时显示 | ✅ | ✅ | 已实现 |
| 单条JSON文件保存 | ✅ | ✅ | 已实现 |
| Markdown文件保存 | ✅ | ✅ 已有 |
| 元数据记录 | ✅ | ✅ | 已有 |

## 七、使用说明

### 7.1 查看统一JSON文件

```bash
# Windows
type data\api_output\api_results.json

# Linux/Mac
cat data/api_output/api_results.json
```

### 7.2 查看单条JSON文件

```bash
# Windows
type test\output\测试.json

# Linux/Mac
cat test/output/测试.json
```

### 7.3 JSON文件用途

- **统一文件**：记录所有API调用历史，用于调试和审计
- **单条文件**：方便查看单次解析的完整结果
- **结构化输出**：便于程序化处理和数据分析

## 八、注意事项

1. **JSON文件编码**：使用UTF-8编码，ensure_ascii=False确保中文正常显示
2. **缩进格式**：使用2空格缩进，便于阅读
3. **空值处理**：日志输出时隐藏空值字段，使输出更清晰
4. **截断处理**：超长JSON在日志中截断，避免刷屏
5. **并发安全**：多线程环境下，JSON文件写入需要加锁（当前未实现，单线程使用无问题）

---