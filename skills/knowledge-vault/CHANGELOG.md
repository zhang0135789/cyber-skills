# Changelog — knowledge-vault（赛博大脑）

## v0.3.6（2026-12-31，服务端 API_VERSION）

- `/search` 按笔记去重：每篇命中只返回一条记录（含前 5 个匹配行 `matches`），不再同笔记逐行重复；kb_ops 打印格式适配

## v0.3.5（2026-12-31，服务端 API_VERSION）

- 分流逻辑反转为白名单：vault 已知端点归本体，其余全部透传 DeepTutor——修复 Cookie 凭证浏览器用户 GET /show /list 被误代理导致读不到 vault API（鉴权与分流彻底解耦）
- 代理层 URL 编码修复：转发含中文/非 ASCII 路径不再报 ascii codec 错误
- Set-Cookie 补 HttpOnly（防 XSS 偷 token）

## v0.3.4（2026-12-31，服务端 API_VERSION）

- `/audit` 新增修复模式：`GET /audit?fix=<双链名>`（逗号分隔多个）批量清理占位坏链；独占行整行删、内联摘链接留别名文字、写前快照。20+ 批次重度用户反馈采纳（61 条 [[迁移恢复]] 一条命令清完）
- `/search` 多词 AND：空格分词，笔记需含全部词（vid/专名字面精查场景，与语义检索互补）
- 路由修正：Cookie 凭证的 POST /add /update /link /repair 不再被误代理到 DeepTutor（消除批量上载 502）；vault_upload.py 内置退避重试（2/4/8s）
- 版本线说明：服务端 API_VERSION 线（/health 上报）与 GitHub 发布线（v0.4.0=语义检索）双轨并存

## v0.3.3（2026-12-31，服务端 API_VERSION）

- **frontmatter 堆叠根治**：根因 = 客户端全量 content 模式把带旧 frontmatter 的原文传回，服务端直接包新层 → 套娃
- `parse_fm_stacked`：读/写时自动剥离历史多层并合并（上层=新值优先）；新增 `POST /repair`
- 全库实测修复 195 篇堆叠笔记（含 5 层 MOC），写前快照；append 模式从此可放心用

## v0.3.2 / v0.3.1（2026-12-31，服务端 API_VERSION）

- v0.3.1 统一入口代理：`KB_PROXY_URL` 无 token / WebSocket 请求透传内网 DeepTutor（裸 socket 隧道），对外仅一端口
- v0.3.2 统一鉴权：X-API-Token 头 → vault；?token= 首访种 Cookie → DeepTutor；无凭证 401，DeepTutor 不再裸奔

## v0.4.0（2026-12-30）

### 新增：语义检索（bge-m3）
- `GET /search_semantic?q=<意思描述>&top=8`：查询经 bge-m3（Ollama）嵌入后与全库余弦相似度，**按意思匹配而非字面命中**。搜「给视频配音用什么工具」能召回全文无字面重合的 SmartSub、口播动效等笔记。
- `GET /reindex`：全量重建向量缓存，返回 indexed/total/failed。千条笔记约 13 分钟（局域网 GPU 机器跑嵌入）。
- 懒更新：/add /update 写入的笔记无需手动重建，下次检索时自动补算过期缓存。
- 新增环境变量 `KB_EMBED_URL`、`KB_EMBED_MODEL`（见 deploy compose 注释与 references/semantic-search.md）。

### 新增：全库健康检查
- `GET /audit`：只读扫描全库，输出坏双链（指向不存在笔记的 `[[链接]]`）与缺 frontmatter 清单。当前 1074 笔记实测 2 秒内返回。

### 增强
- 版本快照保留数 10 → 50（覆盖写误改回滚余量更大）。

### 兼容性承诺
- 原有 8 个接口（/health /list /search /show /backlinks /dedup + POST /add /update /link）路径、参数、返回结构**零改动**。
- md 文件仍是唯一真相：向量缓存只写 `vault/.kb_vectors/`（独立目录，可随时删除重建，不碰笔记原文与 .obsidian）。
- 升级路径：备份 vault → 替换 vault_api.py → 重启容器 → 跑一次 /reindex。老脚本（kb_ops.py / vault_upload.py）零改动可用。

### 涉及模型
| 模型 | 用途 | 规格 |
|------|------|------|
| BAAI/bge-m3 (MIT) | 语义嵌入，必需 | 567M / GGUF 1.2GB / CPU 可跑 |
| qwen3.5:4b (Apache-2.0) | 可选本地问答（配 DeepTutor） | 4.2B / GGUF 3.3GB / 多模态 |

部署教程：`references/semantic-search.md`（Ollama 安装 → 拉模型 → 局域网开放 → 环境变量接入 → 建索引 → 验证 → 故障排查）。

## v0.3.0
- 统一上载入口 vault_upload.py（健康检查→查重→入库一条命令）；上载铁律固化为 SKILL 章节。

## v0.2.1
- 乐观锁（expected_updated 防并发覆盖）；快照机制；路径穿越校验；PermissionError 修复指引。
