# LingYiNotebook 使用注意文档

本文档对应当前项目目录：`E:\2026\LingYiNotebook`。

## 1. 启动与访问

启动前先打开 Docker Desktop，确认 Linux engine 已经 Running，然后运行：

```powershell
E:\2026\LingYiNotebook\start-windows.bat
```

启动成功后使用这些地址：

- 前端入口：`http://localhost:3000`
- API：`http://localhost:5055`
- API 文档：`http://localhost:5055/docs`
- SurrealDB 数据库端口：`http://localhost:8000`
- 日志目录：`E:\2026\LingYiNotebook\logs`

停止服务：

```powershell
E:\2026\LingYiNotebook\stop-windows.bat
```

`http://localhost:8000` 是数据库，不是 LingYiNotebook 前端。打开它或打开 `https://surrealdb.com/surrealist` 时看到的是 Surrealist 数据库管理工具；本地使用 LingYiNotebook 不需要注册 SurrealDB Cloud 账号。

如果只是想看本地数据库，可以在 Surrealist 里手动新建连接：

```text
Protocol: HTTP
Endpoint: http://localhost:8000
Username: root
Password: root
Namespace: open_notebook
Database: open_notebook
```

日常使用只打开 `http://localhost:3000`。

## 2. 启动检查

项目自带检查脚本：

```powershell
E:\2026\LingYiNotebook\scripts\check-local.ps1
```

它会绕过本机代理检查：

- 前端是否可访问
- API health 是否正常
- 模型、凭据、播客接口是否返回 200
- 数据库版本和迁移是否已完成

如果要顺便探测一个 B 站链接：

```powershell
E:\2026\LingYiNotebook\scripts\check-local.ps1 -ProbeBilibili "https://www.bilibili.com/video/BV..."
```

## 3. 模型配置

打开：

```text
http://localhost:3000/settings/api-keys
```

推荐使用“快速模型配置”：

1. 填 API 地址，例如 OpenAI-compatible 地址、DeepSeek 地址或转发站地址。
2. 填 API Key。
3. 填聊天/笔记模型名。
4. 如果有 embedding 模型，单独填写 embedding 模型名、地址和 key。
5. 先点“测试连接”。
6. 测试通过后再保存并设为默认模型。

聊天模型和 embedding 模型通常不是同一个模型。没有 embedding 模型时，Source 和 Note 仍可创建，但语义检索与引用效果会下降。

## 4. 视频笔记

打开：

```text
http://localhost:3000/video-notes
```

支持三种输入：

- B 站链接
- 本地视频
- 本地字幕

B 站链接会先清洗成干净地址，例如去掉 `spm_id_from`、`vd_source` 等追踪参数。任务提交后右侧会显示进度、日志、warning、错误信息。完成后会显示每个条目的 Source、Note、截图数量和“打开笔记”按钮。

如果生成了图文笔记：

- 任务结果卡会显示“图文笔记 · N 张截图”。
- 笔记列表会显示“图文笔记”标识和首张截图缩略图。
- 点“打开笔记”会进入对应 Notebook 并自动打开该 Note。

图文笔记需要额外下载视频并用 ffmpeg 截图，所以比纯文字笔记更慢，也更依赖网络和磁盘空间。

## 5. B 站 HTTP 412、代理与 cookies

当前代码默认让 B 站探测/下载绕过系统代理，因为 B 站经常拒绝代理出口并返回 HTTP 412。

如果仍然遇到：

```text
B站拒绝了本次请求(HTTP 412)
```

常见原因是：

- B 站风控或访问频率限制
- 当前 IP 或代理出口被拒
- 视频需要登录态
- yt-dlp 需要更新

可在 `.env` 中按需配置：

```env
# 默认不走系统代理；只有确实需要代理访问 B 站时才改成 1
BILIBILI_USE_SYSTEM_PROXY=0

# 如果必须给 B 站单独指定代理
# BILIBILI_PROXY=http://127.0.0.1:7890

# 如果视频需要登录态，推荐导出 cookies 文件
# BILIBILI_COOKIE_FILE=E:\cookies\bilibili-cookies.txt

# 或让 yt-dlp 从浏览器读取 cookies，例如 edge/chrome
# BILIBILI_COOKIES_FROM_BROWSER=edge
```

改 `.env` 后必须重启服务：

```powershell
E:\2026\LingYiNotebook\stop-windows.bat
E:\2026\LingYiNotebook\start-windows.bat
```

本地服务本身应该绕过代理。启动脚本已经设置：

```powershell
NO_PROXY=localhost,127.0.0.1,::1
```

如果手动调试命令，也建议先设置：

```powershell
$env:NO_PROXY="localhost,127.0.0.1,::1"
$env:no_proxy=$env:NO_PROXY
```

## 6. 学习工具

学习工具入口在每个 Notebook 详情页右侧面板，不再以全局 `/study` 作为主入口。

打开任意 Notebook 后，切到“学习工具”，可以生成：

- 思维导图
- 测试题
- Anki 闪卡

生成内容会保存为独立学习条目，不会自动塞进普通 Markdown 笔记。完成后可以直接交互使用；需要长期保存为 Note 时，再点“另存为笔记”。

当前交互能力：

- 思维导图：展开/折叠、缩放、居中、导出 JSON/Mermaid/PNG。
- 测试题：答题、提示、提交、得分、错题解析、保存作答记录。
- Anki 闪卡：翻面、上一张/下一张、掌握/未掌握标记、学习进度。

空 Notebook 不能生成学习材料；需要先有 Source 或 Note。

## 7. 播客

打开：

```text
http://localhost:3000/podcasts
```

播客提交后会立即出现 pending 卡片，并显示进度、日志、失败原因。若失败原因是播客模板缺少模型配置，页面会提示去模板页补齐大纲、脚本或语音模型。

Edge 中文音色应通过下拉选择，不要手动输入 voice id。保存时后端保存真实 Edge voice id，前端保持中文显示。

## 8. 常用日志

```text
E:\2026\LingYiNotebook\logs\api.log
E:\2026\LingYiNotebook\logs\worker.log
E:\2026\LingYiNotebook\logs\frontend.log
```

排查顺序：

1. 前端打不开：看 `frontend.log`。
2. API 报错或页面请求失败：看 `api.log`。
3. 视频笔记、学习工具、播客任务不动：看 `worker.log`。
4. 数据库异常：确认 Docker Desktop 正常，SurrealDB 容器 Running。

## 9. 数据目录

不要随意删除这些目录，除非明确想清空数据：

```text
E:\2026\LingYiNotebook\data
E:\2026\LingYiNotebook\surreal_data
E:\2026\LingYiNotebook\logs
```

`E:\2026\Open_Notebook`、`E:\2026\Open_Notebook\myAuto`、`E:\mayBe\knowNote` 现在主要作为参考项目，不作为运行数据源。

## 10. 当前已验证

本轮已验证：

- API health 返回 healthy。
- 数据库 migration 已从 14 升到 15。
- worker 已注册学习工具、视频笔记、播客等命令。
- 前端 dev server 已启动。
- `npm run lint` 通过。
- `npm run build` 通过。
- `uv run ruff check` 通过。
- 相关 pytest 用例通过。
