# 公众号图文发布 SOP（实战闭环版）

> 2026-12-18 首次端到端实战：从链接到发表全程约 20 分钟，人工仅扫码登录 + 说一个"发"字。

## 0. 目录约定

| 角色 | 本机路径（默认探测） | 说明 |
|------|---------------------|------|
| 发布执行器 SAU | `D:\code\social-auto-upload` | `sau.exe` 在 `.venv/Scripts/` |
| 质检器 | `D:\code\gzh-article-pipeline\gzh-article-pipeline\scripts\validate_article.py` | 9 项质检 + 标题评分 |
| 排版组件库 | 同项目 `references/olive_journal_template.py` | md→HTML |
| 工作目录 | 自建，如 `Claw\gzh_distill_<MMDD>\` | 稿/图/HTML/质检报告都放这 |

## 1. 写稿规则（写作前先看）

- 纯汉字 **950–1300**（黄金精读区间，standard 档）
- 段落 ≤65 汉字（手机 2–3 行）；每 ~300 字一张配图
- 开头 3 句内出钩子；结尾轻（可引导"转给朋友"，**不可引导评论区**）
- AI 黑话黑名单：赋能/抓手/打法/闭环/颗粒度/对齐/沉淀/底层逻辑/心智/调性 + "综上所述/众所周知"类
- 标题 ≤26 字；受众词（手机/教程/AI…）+ hook 词（实测/看懂/直接/我把…）+ 数字
- AI 资讯类标题评分天花板约 61 分 B 级（凑不到银行/合同类高 eCPM 锚点词），健康/办公类可冲 90+

## 2. 质检

```bash
cd <gzh-article-pipeline>/gzh-article-pipeline
python scripts/validate_article.py --input <稿.md|.html> \
  --title "<标题>" --profile standard --json <qc报告.json>
```

**0 FAIL 才放行**；WARN 逐条人工判断。改稿后重跑。

## 3. 配图与封面

- AI 生图提示词末尾固定加"画面中没有任何文字"（无字直出防幻觉字）
- 生成后逐张视觉验收：切题、无文字、无畸形
- 封面：从首图 PIL 居中裁 2.35:1 → 900×383 PNG

## 4. 排版（md → HTML）

用 olive_journal 组件（`T.leaf/T.p/T.strong/T.section_title/T.image_card`），**两条铁律**：

1. 所有文本片段必须包 `<span leaf="">`（否则 LeafValidator 报裸文本节点）——strong 自带 leaf，纯文本要手动包
2. 输出后执行 `html.replace(' leaf=""', "")` 剥掉全部 leaf 属性——**SAU 的 HTML 白名单只允许 style/class/id/title**，不剥会在上传时报 `<span> 不支持属性 leaf`

图片 `<img src>` 用本地绝对路径，SAU 会按原稿位置逐张上传并回填微信素材 URL。

## 5. 登录与发表

```bash
cd <SAU>
.venv/Scripts/sau.exe wechat check --account <别名>     # invalid 就先 login
.venv/Scripts/sau.exe wechat login --account <别名> --timeout 600   # 弹窗扫码
```

**草稿先行（默认动作）**：

```bash
.venv/Scripts/sau.exe wechat upload-article --account <别名> \
  --title "<标题>" --content-file <绝对路径>.html \
  --digest "<摘要 ≤120 字>" --cover <封面.png> \
  --prepare-only
```

成功输出 `image_count`（应等于配图数）+ 编辑器截图。人工核验截图后，**经用户确认**，去掉 `--prepare-only` 重跑同命令（会重新填表再发表）；不想打扰粉丝加 `--no-broadcast`。

## 6. 已知坑（全部实战踩过）

1. cookie 约 24h 过期 → check 出 invalid 就重新扫码
2. 2026 改版后**封面必填**，缺封面直接被拦
3. 发表弹窗串行：创作来源声明 → 发表方式 → 群发确认 →（可能）管理员扫码；24h 内已验证过通常免扫
4. 正文编辑器会过滤外部样式——一律走 article.py 的剪贴板 text/html 粘贴路径，别注入 innerHTML
5. `--digest` 超长会被截断，控制在 120 字内
6. 发表结果 JSON 落在 `cookies/wechat_results/<时间戳>.json`（含截图 png），核对 `message` 与截图
