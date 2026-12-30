# 语义检索与模型部署教程（v0.4.0）

`/search_semantic` 依赖一个**嵌入模型服务**；`/audit`、`/reindex` 本身不依赖任何模型。本文讲清楚用什么模型、怎么部署、怎么接入。

## 一、涉及哪些模型

| 模型 | 作用 | 必需？ | 规格 |
|------|------|--------|------|
| **BAAI/bge-m3** | 嵌入模型：把笔记/查询文本变成 1024 维向量，语义检索的核心 | ✅ 必需 | 567M 参数，GGUF 约 1.2GB，CPU 即可跑，中文效果好 |
| **qwen3.5:4b** 等本地 LLM | 可选：配 DeepTutor 做本地问答（与语义检索无关） | ❌ 可选 | 4.2B，GGUF 约 3.3GB，多模态 |
| **qwen3:4b** | 同上备选（Thinking 变体） | ❌ 可选 | 4.0B，约 2.5GB |

为什么选 bge-m3：开源（MIT）、中英多语、1024 维、8192 token 长文本、CPU 就有可用速度、Ollama 一条命令拉取。

## 二、部署嵌入服务（Ollama 方式，推荐）

### 1. 安装 Ollama

- Windows：官网下载安装包，或 `winget install Ollama.Ollama`
- Linux：`curl -fsSL https://ollama.com/install.sh | sh`
- macOS：`brew install ollama`

### 2. 拉取模型

```bash
ollama pull bge-m3        # 必需，约 1.2GB
ollama pull qwen3.5:4b    # 可选，本地问答用
```

### 3. 局域网开放（可选；只有 vault_api 与 Ollama 同机时可跳过）

Ollama 默认只监听 `127.0.0.1`，若 API 与 Ollama 不在同一台机器，需对局域网开放：

- **Windows**：设置系统环境变量 `OLLAMA_HOST=0.0.0.0`，然后**完全退出并重启** Ollama（托盘图标退出，setx 只对新进程生效）
- **Linux (systemd)**：`sudo systemctl edit ollama` 添加：
  ```ini
  [Service]
  Environment="OLLAMA_HOST=0.0.0.0"
  ```
  然后 `sudo systemctl restart ollama`
- 验证：`curl http://<机器IP>:11434/api/version` 返回版本号即通

### 4. 接入 vault_api（环境变量）

| 环境变量 | 默认值 | 说明 |
|----------|--------|------|
| `KB_EMBED_URL` | `http://192.168.2.60:11434/api/embed` | Ollama 嵌入端点，改成你的部署地址 |
| `KB_EMBED_MODEL` | `bge-m3` | 嵌入模型名 |

Docker Compose 部署时，在 `deploy/vault-api.compose.yaml` 的 `environment` 段覆盖：

```yaml
environment:
  KB_EMBED_URL: "http://192.168.x.x:11434/api/embed"   # 你的 Ollama 地址
  KB_EMBED_MODEL: "bge-m3"
```

> 注意：容器内访问宿主机 Ollama 用 `http://host.docker.internal:11434`（Windows/Mac）；访问局域网其他机器直接用 IP。

### 5. 建索引与验证

```bash
# 健康检查
curl -H "X-API-Token: $KB_API_TOKEN" http://127.0.0.1:3783/health

# 首次全量建索引（千条笔记约 10-15 分钟，CPU 嵌入即可）
curl -H "X-API-Token: $KB_API_TOKEN" http://127.0.0.1:3783/reindex

# 语义检索测试
curl -H "X-API-Token: $KB_API_TOKEN" \
  --get --data-urlencode "q=给视频配音用什么工具" --data-urlencode "top=5" \
  "http://127.0.0.1:3783/search_semantic"
```

### 6. 速度参考（实测）

| 部署方式 | bge-m3 全量索引（1074 笔记） | 单次语义查询 |
|----------|------------------------------|--------------|
| 局域网独显机器跑 Ollama | 约 13 分钟 | 约 13-18 秒（含懒更新） |
| 本机 CPU | 可用但慢数倍 | 建议只做嵌入、LLM 走云端 |

嵌入是短文本批处理，CPU 完全能用；若追求毫秒级检索可后续把向量缓存换成 sqlite+numpy，当前版本以零依赖为先。

## 三、可选：本地 LLM 问答（配 DeepTutor）

语义检索只负责"找到笔记"；要"对笔记提问"可在 [DeepTutor](https://github.com/HKUDS/DeepTutor) 设置里加 Ollama 供应商：

1. DeepTutor Web → 设置 → 模型服务 → LLM → 添加供应商，类型选 OpenAI 兼容
2. Base URL 填 `http://<机器IP>:11434/v1`（**必须带 /v1**，Ollama 提供 OpenAI 兼容层）
3. 模型填 `qwen3.5:4b`，保存后切换激活即可
4. 关闭思考模式提速：Ollama 的 OpenAI 兼容接口支持 `"reasoning_effort": "none"` 参数

⚠️ 嵌入口径提醒：DeepTutor 知识库的嵌入模型一旦更换，旧索引需重建才能保证召回质量。语义检索（本 API）与 DeepTutor 各自独立，互不影响。

## 四、故障排查

| 现象 | 原因与解法 |
|------|-----------|
| `/reindex` 大量 failed | 嵌入服务不通：`curl http://<embed地址>/api/tags` 验证；检查 `KB_EMBED_URL` |
| 语义检索很慢 | 首次查询在懒更新补缓存，跑完一轮后恢复正常；或嵌入服务在 CPU 且跨机器 |
| Ollama 连接拒绝 | 未监听 0.0.0.0（见二.3），或服务未启动 |
| 容器内连不上宿主机 | 用 `host.docker.internal` 而非 `localhost`（Linux 容器用 `--network host` 或宿主机 IP） |
