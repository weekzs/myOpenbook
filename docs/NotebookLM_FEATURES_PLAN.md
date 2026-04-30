# NotebookLM 式学习功能扩展方案

本文档记录 LingYiNotebook 后续可加入的学习型功能：思维导图、测试题、闪卡和学习报告。

## 1. 结论

可以做，难度中等，不需要推翻现有架构。

当前项目已经有这些基础能力：

- Notebook：资料集合
- Source：原始材料和字幕内容
- Note：生成后的结构化笔记
- embedding：语义检索
- chat context：围绕 notebook 取上下文
- 视频字幕时间戳：可把题目和导图节点反链到视频位置

因此新功能可以作为“Notebook 产物生成器”加入，不需要另起一套知识库。

## 2. 第一阶段推荐功能

### 思维导图

目标：从当前 Notebook 生成一张可展开的知识树。

建议输出结构：

```json
{
  "title": "主题",
  "children": [
    {
      "title": "一级概念",
      "summary": "一句话解释",
      "source_refs": ["source:id"],
      "time_range": "00:01:23-00:04:10",
      "children": []
    }
  ]
}
```

前端推荐：

- Mind Elixir：更像传统思维导图，交互、展开、导出比较直接。
- React Flow：更适合自由节点图、概念网络、流程图。
- Mermaid：最轻量，适合先用 Markdown 生成静态预览。

建议优先用 Mind Elixir，因为它就是开源 JavaScript 思维导图库，和当前 Next.js 前端整合成本低。

### 测试题

目标：从当前 Notebook 或选中的 Source 生成学习题。

建议题型：

- 单选题
- 多选题
- 判断题
- 简答题
- 填空题

每道题都要保存：

```json
{
  "type": "single_choice",
  "question": "问题",
  "options": ["A", "B", "C", "D"],
  "answer": "B",
  "explanation": "解析",
  "difficulty": "medium",
  "source_refs": ["source:id"],
  "time_range": "00:12:00-00:13:20"
}
```

关键要求：答案和解析必须基于 Source，不要让模型自由发挥。

### 闪卡

目标：把概念、定义、公式、步骤变成可复习卡片。

建议字段：

```json
{
  "front": "正面问题或概念",
  "back": "背面答案",
  "tags": ["章节", "概念"],
  "source_refs": ["source:id"]
}
```

第一版只需要“显示答案”和“标记掌握/不熟”，后续再做间隔重复。

## 3. 后端接口建议

可以新增：

```text
POST /api/study/mind-map
POST /api/study/quiz
POST /api/study/flashcards
GET  /api/study/artifacts/{artifact_id}
```

也可以统一成：

```text
POST /api/study-artifacts
```

请求体示例：

```json
{
  "notebook_id": "notebook:id",
  "source_ids": ["source:id"],
  "artifact_type": "mind_map",
  "difficulty": "medium",
  "question_count": 10,
  "language": "zh-CN"
}
```

产物可以先保存成 Note，后续再新增独立的 `StudyArtifact` 表。

## 4. 实现优先级

1. 先做后端生成 JSON，保证结构稳定。
2. 再做前端预览页，先支持导图和题目。
3. 增加重新生成、复制 Markdown、保存为 Note。
4. 增加引用来源和视频时间戳跳转。
5. 最后再做导出 PNG、Anki、错题本和学习进度。

## 5. 可参考的开源项目

- Mind Elixir：开源 JavaScript 思维导图库，适合直接嵌入前端。
- DeepDiagram：开源 AI 可视化项目，里面有 Mind Map、Mermaid、React Flow、ECharts 等生成思路。
- Mermaid：文本转图，适合做第一版静态导图或兜底导出。
- React Flow：适合做自由节点、流程图、概念关系图。

## 6. 注意事项

- 题目生成必须带来源引用，否则容易产生不可靠答案。
- 长 Notebook 要先检索和分块，不要一次把全部内容塞给模型。
- 思维导图不要超过 4 到 5 层，节点太多会难以阅读。
- 第一版不要追求完整 NotebookLM，先把“基于来源生成学习材料”做好。
- 如果没有 embedding 模型，也可以按 Source/Note 全文生成，但长资料效果会下降。
