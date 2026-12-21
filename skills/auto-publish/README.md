# AutoPublish 自动发布 · 一稿多发

> 一次创作，五平台齐发：**微信公众号（图文）· 小红书（图文/视频）· 抖音（视频）· 微信视频号（视频）· 快手（图文/视频）**。

## 它解决什么

内容创作者最常见的消耗不是"写"，而是"发"——同一篇稿子要在五个后台重复登录、填表、传图、调格式。自动发布把这条链路固化成 Agent 可执行的 SOP + 一条命令的执行器封装：

```
写稿 → 9项质检 → AI配图 → 排版HTML → 登录态检查 → 自动发表/草稿/定时
```

公众号图文链路已于 2026-12-18 实战闭环（从链接到发表约 20 分钟，人工仅需扫码 + 说"发"）；三视频平台通道就绪。

## 快速开始

```bash
# 0. 依赖：本地已 clone social-auto-upload（SAU）并装好 .venv
#    探测顺序：环境变量 AUTOPUBLISH_SAU → ~/.autopublish.json {"sau_home":...} → D:\code\social-auto-upload

# 1. 登录态总览
python scripts/autopost.py status

# 2. 扫码登录（首次/过期）
python scripts/autopost.py login wechat my_account

# 3. 公众号发草稿（安全模式，人工核验截图后再正式发表）
python scripts/autopost.py gzh --title "标题" --content-file article.html \
    --digest "摘要" --cover cover.png --prepare-only

# 4. 三视频平台（形态一致）
python scripts/autopost.py douyin upload-video --account my_account \
    --file v.mp4 --title "标题" --tags "a,b" --thumbnail-portrait c.png
```

## 文档导航

| 文档 | 内容 |
|------|------|
| [SKILL.md](SKILL.md) | 技能入口：平台矩阵、流程、红线 |
| [references/pipeline-gzh.md](references/pipeline-gzh.md) | 公众号端到端 SOP（含全部实战坑） |
| [references/platform-video.md](references/platform-video.md) | 小红书/抖音/视频号命令速查与差异表 |
| [references/safety.md](references/safety.md) | 确认制、合规词、账号安全红线 |

## 设计原则

1. **草稿先行**：默认只推草稿，人工核验 + 用户确认后才真发表
2. **编排不复制**：skill 是 SAU 的编排层，执行器代码留在原项目，升级互不干扰
3. **红线硬编码**：确认制/合规词/凭据安全写进 SOP，agent 每次发表前必读

## License

MIT
