# LingYiNotebook 当前项目状态

更新时间：2026-05-01

## 已完成

- 修复并完善学习工具后端：
  - `study_artifact`、`study_quiz_session` 数据表。
  - 思维导图、测试题、Anki 闪卡统一生成命令。
  - 生成中、完成、失败、日志、错误信息可查询。
- 学习工具前端已放入 Notebook 详情页：
  - 思维导图可展开、折叠、缩放、居中、导出 JSON/Mermaid/PNG。
  - 测试题可答题、提交、评分、查看解析。
  - Anki 闪卡可翻面、切换、标记掌握状态。
- 图文视频笔记体验：
  - 任务结果显示 Source、Note、截图数、warning、错误。
  - 生成后可直接打开目标笔记。
  - 笔记列表显示图文笔记标识和首图缩略图。
- 播客体验：
  - 提交后立即出现 pending 卡片。
  - 显示进度、日志、失败原因。
  - 模型配置缺失时提示去模板页配置。
- B 站下载配置：
  - 默认绕过系统代理，降低 HTTP 412 概率。
  - 支持 `BILIBILI_PROXY`、`BILIBILI_COOKIE_FILE`、`BILIBILI_COOKIES_FROM_BROWSER`。
- 项目维护：
  - 新增 `scripts/check-local.ps1` 本地健康检查脚本。
  - 更新 `docs/LingYiNotebook_USAGE.md`。

## 已验证

```text
npm run lint
npm run build
uv run ruff check
uv run pytest tests\test_study_tools.py tests\test_video_notes_transcript.py tests\test_video_notes_downloader.py tests\test_edge_tts_service.py
```

当前本地启动验证：

- API health：正常。
- 数据库迁移：14 -> 15 成功。
- worker：命令已注册。
- 前端：Next dev server 已 Ready。

## 注意事项

- 当前 B 站测试链接探测返回 HTTP 412，服务未崩溃，是 B 站拒绝请求。优先检查代理出口和 cookies。
- 修改 `.env` 或 Python/前端代码后，需要重启服务。
- 不要删除 `data`、`surreal_data`，除非明确要清空数据库和生成文件。

## 后续建议

- 给 B 站链接增加前端 cookies 配置提示。
- 给学习工具增加“按选中 Note/Source 生成”的更细粒度入口。
- 给 Anki 增加 APKG/TSV 导出。
- 给播客模板配置页增加更明显的模型配置状态检查。

