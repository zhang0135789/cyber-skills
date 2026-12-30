# Changelog — knowledge-vault（赛博大脑）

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
