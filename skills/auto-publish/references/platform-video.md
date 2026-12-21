# 视频/图文平台速查：小红书 · 抖音 · 视频号 · 快手

四平台命令形态一致，学会一个就会三个。执行器同公众号（SAU，`.venv/Scripts/sau.exe`）。

## 登录态（每平台独立扫码）

```bash
sau <platform> login  --account <别名>   # 弹可见 Chrome 扫码，600s 超时
sau <platform> check  --account <别名>   # 输出 valid / invalid
```

platform ∈ `xiaohongshu | douyin | tencent | kuaishou`（tencent = 微信视频号）。
cookie 落 `cookies/<platform>_<别名>.json`，约 24h 过期。

## 小红书（图文 note + 视频 video 双形态）

```bash
# 图文笔记
sau xiaohongshu upload-note --account <别名> \
  --images img1.png img2.png img3.png \
  --title "<20 字内标题>" --note "<正文，话题用 #标签>" \
  --tags "标签1,标签2" [--schedule "2026-12-19 09:00"]

# 视频
sau xiaohongshu upload-video --account <别名> --file video.mp4 \
  --title "<标题>" --desc "<简介>" --tags "a,b" [--thumbnail cover.png] [--schedule ...]
```

## 抖音（视频）

```bash
sau douyin upload-video --account <别名> --file video.mp4 \
  --title "<标题>" --desc "<简介>" --tags "a,b" \
  [--thumbnail-portrait cover_3x4.png]      # 竖版 3:4 封面
  [--thumbnail-landscape cover_4x3.png]     # 横版 4:3
  [--schedule "..."]
```

## 微信视频号（视频）

```bash
sau tencent upload-video --account <别名> --file video.mp4 \
  --title "<标题>" --desc "<简介>" --tags "a,b" \
  [--short-title "<短标题>"] [--category <原创类目>]
  [--thumbnail cover_3x4.png]               # 3:4 竖封面
  [--collection "<合集名>"]                 # 合集必须已存在
  [--draft]                                  # ⭐ 存草稿不发表（测试默认加）
  [--schedule "..."]
```

## 平台差异速记

| | 小红书 | 抖音 | 视频号 | 快手 |
|---|---|---|---|---|
| 图文 | ✅ upload-note | — | — | ✅ upload-note |
| 视频 | ✅ upload-video | ✅ | ✅ | ✅ |
| 定时 | ✅ --schedule | ✅ | ✅ | ✅ |
| 草稿 | —（用 schedule 远期代替） | — | ✅ --draft | —（同小红书） |
| 封面 | --thumbnail | 3:4 / 4:3 双版 | 3:4 竖版 + 可选横竖 | --thumbnail |
| 独有 | 图文三图起步效果好 | 商品链接 --product-link | 合集 --collection / 短标题 | 合集 --collection |

## 发布前检查清单

1. `check` 登录态 valid
2. 视频规格：分辨率/时长符合平台偏好（竖屏 1080×1920 通用）
3. 封面图已备（三平台都吃封面，没封面推荐量打折）
4. 测试任务先 `--draft`（视频号）或 `--schedule` 到远期时间，人工确认后再真发
5. 标题/文案过一遍 [safety.md](safety.md) 合规词红线

## 快手（图文 note + 视频 video 双形态）

```bash
# 图文笔记
sau kuaishou upload-note --account <别名> \
  --images img1.png img2.png \
  --title "<标题>" --note "<正文>" --tags "a,b" [--schedule "..."]

# 视频
sau kuaishou upload-video --account <别名> --file video.mp4 \
  --title "<标题>" --desc "<简介>" --tags "a,b" \
  [--thumbnail cover.png] [--collection "<已存在的合集名>"] [--schedule "..."]
```
