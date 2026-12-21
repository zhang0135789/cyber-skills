---
name: auto-publish
version: 0.1.0
description: >-
  自动发布·一稿多发：把一篇稿子自动发布到微信公众号（图文）、小红书（图文/视频）、抖音（视频）、微信视频号（视频）、快手（图文/视频）。
  覆盖完整链路：写稿质检（9 项规则 + 标题四维评分）→ 排版转 HTML → AI 配图 → 多平台登录态管理（扫码/有效期检查）→
  自动发表 / 定时发布 / 存草稿。当用户说"发布公众号 / 发小红书 / 发抖音 / 发视频号 / 一稿多发 / 多平台分发 /
  自动发布 / 排版成公众号图文 / 检查登录态"时触发。
agent_created: true
---

# AutoPublish 自动发布 · 一稿多发

> 一次创作，五平台齐发。发布执行器基于 [dreammis/social-auto-upload](https://github.com/dreammis/social-auto-upload)（MIT，Playwright/patchright 浏览器自动化，下称 SAU）。

## 平台矩阵

| 平台 | 内容形态 | SAU 命令 | 状态 |
|------|---------|----------|------|
| 微信公众号 | 图文（md→html+配图） | `sau wechat upload-article` | ✅ 实战闭环 2026-12-18 |
| 小红书 | 图文 note / 视频 | `sau xiaohongshu upload-note / upload-video` | ✅ 通道就绪 |
| 抖音 | 视频 | `sau douyin upload-video` | ✅ 通道就绪 |
| 微信视频号 | 视频 | `sau tencent upload-video` | ✅ 通道就绪 |
| 快手 | 图文/视频 | `sau kuaishou upload-note / upload-video` | ✅ 通道就绪 |

四视频平台（小红书/抖音/视频号/快手）命令形态一致：`--file 视频 --title --desc --tags 逗号分隔 --schedule 定时 --thumbnail 3:4 竖封面`；视频号另有 `--draft`（存草稿不发表）、`--short-title`、`--collection`。

## 端到端流程（公众号图文为例）

1. **写稿**：正文 1000–1300 纯汉字（黄金精读区间），段落 ≤65 字，每 ~300 字一图，钩子开头、轻结尾、无 AI 黑话。
2. **质检**：跑 9 项质检 + 标题四维评分（详见 [references/pipeline-gzh.md](references/pipeline-gzh.md)）。0 FAIL 才放行；标题 B 级以下先优化。
3. **配图**：AI 生图（无字直出防幻觉，逐张人工验字）；封面按 2.35:1（900×383）居中裁切。
4. **排版**：md → 内联样式 HTML（橄榄手记版式）。⚠️ 必须剥掉 `leaf=""` 标记属性——SAU 的 HTML 白名单只允许 style/class/id/title。
5. **登录态**：`sau wechat check` 先行；cookie 约 24h 过期，失效走 `sau wechat login` 扫码（管理员微信）。
6. **发表**：先 `--prepare-only` 推草稿 → 截图核验（标题/正文图 image_count/封面/摘要齐全）→ 用户确认后去掉该参数正式发表。
7. **复核**：后台「已发表」核实上线状态。

## 登录态管理

```bash
# 四平台登录态一览（cookie 文件存在性 + 新旧）
python scripts/autopost.py status
# 单平台扫码登录（弹可见 Chrome 窗口，等扫码，600s 超时）
python scripts/autopost.py login <platform> <account别名>
# 检查（输出 valid/invalid）
python scripts/autopost.py check <platform> <account别名>
```

cookie 存 SAU 项目 `cookies/<platform>_<account>.json`，24h 左右过期。**登录态文件不得外传、不得提交 git。**

## 红线（每次发表前必读）

1. **真发表必须经用户确认**——"发"/"发表"算确认；测试一律 `--prepare-only`（公众号）或 `--draft`（视频号）。
2. **公众号群发开关**：默认发表即群发通知粉丝；只想先发出去不推送，加 `--no-broadcast`。
3. **合规词**：医疗功效只说"放松/缓解疲劳"，不说"治疗"；不引导评论区（"评论区聊聊"会被质检拦截）；不冒充原作者背书。
4. **蒸馏不洗稿**：转述他人内容必须方法论重组 + 案例作者实名 + 提示词/文案重写，逐段换皮照搬不做。
5. 首次使用某平台：先 `login` → `check` → 用草稿模式跑通一次，再真发表。

## 环境依赖

- SAU 项目（含 `.venv`）：探测顺序 `AUTOPUBLISH_SAU` 环境变量 → `~/.autopublish.json` 的 `sau_home` → 默认 `D:\code\social-auto-upload`
- Python 3.10–3.12（SAU venv 自带）、patchright、Node 22+（仅公众号 md 渲染可选）
- 质检/排版工具（公众号可选增强）：gzh-article-pipeline 的 `validate_article.py`，路径写进 `~/.autopublish.json` 的 `qc_script`

详细 SOP：[references/pipeline-gzh.md](references/pipeline-gzh.md) · [references/platform-video.md](references/platform-video.md) · [references/safety.md](references/safety.md)
