# LingYiNotebook 使用注意文档

本文档适用于当前项目目录：

`E:\2026\LingYiNotebook`

## 1. 启动和停止

### 推荐启动方式

双击或运行：

```powershell
E:\2026\LingYiNotebook\start-windows.bat
```

启动脚本会检查并启动这些服务：

- SurrealDB 数据库：`http://localhost:8000`
- FastAPI 后端：`http://localhost:5055`
- 后台 worker：用于处理视频笔记、embedding、播客等异步任务
- Next.js 前端：`http://localhost:3000`

日志在：

```text
E:\2026\LingYiNotebook\logs
```

### 关于 SurrealDB 和 Surrealist

`http://localhost:8000` 是本地 SurrealDB 数据库端口，不是 LingYiNotebook 的前端页面。平时使用只需要打开：

```text
http://localhost:3000
```

如果你打开 `http://localhost:8000` 或 `https://surrealdb.com/surrealist`，看到的是 Surrealist 数据库管理工具。它类似数据库客户端，用来查表、写查询、调试数据，不是日常使用入口。

本地 LingYiNotebook 不需要注册 SurrealDB Cloud 账号。只有你想使用 SurrealDB 官方云数据库时才需要注册。

如果只是想查看本地数据库，可以在 Surrealist 里新建连接：

```text
Protocol: HTTP
Endpoint: http://localhost:8000
Username: root
Password: root
Namespace: open_notebook
Database: open_notebook
```

如果浏览器版 Surrealist 连不上本地 HTTP 数据库，可以忽略它，或者安装 Surrealist Desktop。LingYiNotebook 自己已经通过 `.env` 连接本地数据库，不依赖你手动打开 Surrealist。

### 停止方式

双击或运行：

```powershell
E:\2026\LingYiNotebook\stop-windows.bat
```

如果只是关闭浏览器页面，后台服务不会自动退出。

## 2. 首次使用前检查

首次启动前，请确认：

- Docker Desktop 已启动，且 Linux engine 可用。
- `ffmpeg` 已加入系统 PATH。
- `uv` 可用。
- `npm` 可用。

如果启动时报 Docker pipe 或 Docker engine 错误，先打开 Docker Desktop，等它显示 Running 后重新运行 `start-windows.bat`。

第一次启动会自动创建 `.env`。默认没有设置 `OPEN_NOTEBOOK_PASSWORD`，因此通常不会要求登录。若要启用访问密码，请在 `.env` 中加入：

```env
OPEN_NOTEBOOK_PASSWORD=你的访问密码
```

真实使用前也建议把加密密钥改成自己的长字符串：

```env
OPEN_NOTEBOOK_ENCRYPTION_KEY=一段至少16位的随机字符串
```

改完 `.env` 后需要重新启动服务。

## 3. 快速模型配置

打开：

`http://localhost:3000/settings/api-keys`

使用“快速模型配置”卡片：

1. 填 API 地址，例如 `https://api.openai.com/v1`、DeepSeek 或转发站的 OpenAI-compatible 地址。
2. 填 API Key。
3. 填聊天/笔记模型名，例如 `deepseek-chat`。
4. 如果有 embedding 模型，再填 embedding 模型名。
5. 点击“测试连接”。
6. 测试通过后点击“保存并应用”。

注意：聊天模型和 embedding 模型通常不是同一个模型。没有 embedding 模型时，视频字幕和笔记仍可创建，但语义检索能力会受影响。

## 4. 视频笔记使用

打开：

`http://localhost:3000/video-notes`

支持三种输入：

- B站链接
- 本地视频
- 本地字幕

### B站链接

1. 粘贴 B站视频链接。
2. 点击链接旁边的探测按钮。
3. 如果是合集，可以选择当前视频、全部分集或自选分集。
4. 选择目标 Notebook。
5. 按需要打开：
   - 生成 embedding
   - 生成图文笔记
6. 点击“生成视频笔记”。

### 本地视频

上传视频后，系统会用 ffmpeg 提取音频，再用 Bcut ASR 转字幕，然后生成 Source 和 Note。

### 本地字幕

支持 `.srt`、`.vtt`、`.txt`、`.md`。推荐使用 SRT/VTT，因为它们自带准确时间戳。

字幕会被保存为带时间范围的 Source 内容，例如：

```text
[00:01:23-00:01:45] 这里是字幕内容
```

这样 embedding 检索结果本身就会带视频时间信息。

## 5. 图文笔记注意事项

开启“生成图文笔记”时：

- B站任务会额外下载视频文件用于截图。
- 本地字幕任务若想截图，需要同时上传配套视频。
- 截图文件会保存在应用数据目录，并通过 API 安全访问。
- 截图会写进 Note，包含图片、说明、时间戳和可跳转链接。

图文笔记会更慢，也更占磁盘空间。只想快速生成文字笔记时建议先关闭。

## 6. Edge 中文音色

播客 speaker 配置里，voice ID 已改成中文音色下拉框。

打开：

`http://localhost:3000/podcasts`

编辑或新建 Speaker Profile 时：

- 先选择 TTS 模型。启动时系统会自动注册一个 `edge-tts` TTS 模型。
- 每个 speaker 的音色只能从中文下拉框选择。
- 可以按“女声、男声、地区、普通话、粤语、台湾国语、音色名”搜索。
- 点击试听按钮可播放短音频。
- 保存时后端保存真实 Edge voice ID，前端始终显示中文友好名。

## 7. 常见问题

### 前端能打开，但 API 连接失败

检查：

```powershell
Invoke-RestMethod http://127.0.0.1:5055/health
```

正常应返回：

```json
{"status":"healthy"}
```

如果失败，看：

```text
E:\2026\LingYiNotebook\logs\api.log
```

### 视频任务一直不动

检查 worker 日志：

```text
E:\2026\LingYiNotebook\logs\worker.log
```

也可以打开 API 调试接口确认命令已注册：

`http://localhost:5055/api/commands/registry/debug`

其中应包含：

```text
process_video_note
```

### B站下载失败或 HTTP 412

系统已经清洗了 `spm_id_from`、`vd_source` 等追踪参数，并设置了浏览器请求头。仍然失败时通常是：

- B站风控
- yt-dlp 需要更新
- 该视频需要登录态 cookies
- 网络代理影响下载

可稍后重试，或先用本地视频/本地字幕流程。

### Bcut ASR 失败

Bcut ASR 是外部服务，可能受网络和接口稳定性影响。失败时可以：

- 重新提交任务
- 换成本地字幕输入
- 确认音频能正常播放

### Edge TTS 试听失败

Edge TTS 依赖在线服务。失败时先确认网络可访问微软语音服务，再重试。

## 8. 数据和文件位置

主要本地数据目录：

```text
E:\2026\LingYiNotebook\data
E:\2026\LingYiNotebook\surreal_data
E:\2026\LingYiNotebook\logs
```

这些目录不建议手动删除，除非你明确想清空数据库、上传文件、生成音频和截图。

当前规划是不迁移旧数据，因此 `E:\2026\Open_Notebook` 和 `E:\2026\Open_Notebook\myAuto` 只作为源码参考，不作为运行数据源。

## 9. 推荐使用顺序

1. 运行 `start-windows.bat`。
2. 打开 `http://localhost:3000`。
3. 到 `settings/api-keys` 配置模型。
4. 新建或选择 Notebook。
5. 到 `video-notes` 创建视频笔记。
6. 到 Notebook 里查看 Source、Note，并使用搜索/聊天。
7. 需要播客时，到 `podcasts` 配置 Edge 中文音色和播客 profile。

## 10. 重要限制

- 视频任务依赖外部服务：B站、Bcut ASR、模型 API、Edge TTS，网络异常会直接影响任务。
- 长视频会消耗更多时间、token 和磁盘空间。
- 开启图文笔记会额外下载视频并截图。
- 没有 embedding 模型时，语义检索和聊天引用能力会下降。
- `.env` 改动不会自动生效，必须重启服务。

## 11. NotebookLM 式扩展

思维导图、测试题、闪卡这类功能可以加，而且适合放在当前项目里做。原因是 LingYiNotebook 已经有 Source、Note、Notebook、embedding 和聊天上下文，新增功能主要是把已有资料整理成结构化产物。

推荐先做两个轻量功能：

1. 思维导图：从当前 Notebook 的 Source/Note 中生成树状 JSON，前端用 Mind Elixir 或 React Flow 渲染，节点点击后可以带着主题进入聊天。
2. 测试题/闪卡：从当前 Notebook 生成选择题、判断题、简答题和闪卡，每道题保留来源片段、视频时间戳或引用 Source。

不建议一开始就照搬完整 NotebookLM Studio。先做可生成、可查看、可重新生成、可引用来源，后面再加导出 PNG、导出 Anki、错题复习和学习进度。
