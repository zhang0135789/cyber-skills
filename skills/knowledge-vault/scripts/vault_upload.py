#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vault_upload.py — 赛博大脑统一上载入口（v0.3.0 起内置本 skill）

给所有 agent（WorkBuddy / 龙虾 / 其他会话）用的一条命令上载通道：
健康检查 → 自动查重 → 入库/追加 → 报告落点。

用法：
  python vault_upload.py "标题" --file <md文件路径> [--dir 技术类/视频] [--tags a,b] [--source <url>] [--author 名称]
  python vault_upload.py "标题" --text "正文内容" [...同上]
  python vault_upload.py "标题" --check          # 只查重，不上载
  python vault_upload.py "标题" --append         # 查重命中后追加到原笔记而非新建

配置（环境变量）：
  KB_API_TOKEN   写入 API 鉴权 token（服务器侧已 setx；缺省报错退出，绝不硬编码）
  KB_REMOTE_URL  写入 API 地址，默认 http://127.0.0.1:3783（统一入口）
  KB_AUTHOR      默认署名，缺省 "龙虾"

退出码：0 成功 / 1 参数或环境错误 / 2 查重命中（未上载）/ 3 API 异常
"""
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request

API = os.environ.get("KB_REMOTE_URL", "http://127.0.0.1:3783").rstrip("/")
TOKEN = os.environ.get("KB_API_TOKEN", "")
DEFAULT_AUTHOR = os.environ.get("KB_AUTHOR", "龙虾")

COMMON_DIRS = "常用目录: 技术类/（技术类/视频 技术类/工具）、数字人、抖音文案、文案脚本、运营、对标情报、导演、国学、工具、memory"


def req(method: str, path: str, payload: dict | None = None) -> dict:
    """带节流+退避重试：连续批量上载不打爆服务端（v0.3.4 采纳重度用户反馈）。"""
    import time
    url = API + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    last_err = None
    for attempt in range(4):
        if attempt:
            time.sleep(min(2 ** attempt, 8))  # 2/4/8 秒退避
        r = urllib.request.Request(url, data=data, method=method,
                                   headers={"X-API-Token": TOKEN, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            last_err = e
    raise last_err


def main() -> int:
    if not TOKEN:
        print("[FAIL] 未配置 KB_API_TOKEN（红线：token 走环境变量，绝不写进脚本/仓库）。")
        print("       配置：setx KB_API_TOKEN \"<与服务器一致的token>\" 后重开会话")
        return 1

    ap = argparse.ArgumentParser(description="上载笔记到赛博大脑（knowledge-vault 写入 API）")
    ap.add_argument("title", help="笔记标题（建议『主题-项目名』式）")
    ap.add_argument("--file", help="要上载的 .md 文件路径（与 --text 二选一）")
    ap.add_argument("--text", help="直接传正文文本（与 --file 二选一）")
    ap.add_argument("--dir", default="工具", help="目标目录，缺省 工具。" + COMMON_DIRS)
    ap.add_argument("--tags", default="", help="逗号分隔标签，如 技术,视频")
    ap.add_argument("--source", default="", help="来源 URL 或说明")
    ap.add_argument("--author", default="", help=f"署名，缺省 {DEFAULT_AUTHOR}（可设 KB_AUTHOR）")
    ap.add_argument("--check", action="store_true", help="只查重不上载")
    ap.add_argument("--append", action="store_true", help="查重命中时改为追加到原笔记（update append）")
    args = ap.parse_args()

    # 1. 正文来源
    if args.file:
        try:
            with open(args.file, "r", encoding="utf-8-sig") as f:
                content = f.read()
        except OSError as e:
            print(f"[FAIL] 读不到文件 {args.file}: {e}")
            return 1
        if not args.source:
            args.source = args.file
    elif args.text:
        content = args.text
    else:
        print("[FAIL] 必须给 --file 或 --text 之一")
        return 1

    if "密码" in content or len([k for k in ("sk-", "token=", "api_key") if k in content.lower()]) >= 1:
        print("[WARN] 正文疑似含敏感凭据，请人工确认后再上载（红线：密钥/token 明文绝不入库）")

    # 2. 健康 + 查重
    try:
        health = req("GET", "/health")
    except Exception as e:
        print(f"[FAIL] 赛博大脑 API 不可达 {API}: {e}")
        return 3
    print(f"[OK] vault={health.get('host_vault')} notes={health.get('notes')} v{health.get('version')}")

    hits = []
    try:
        hits = req("GET", f"/search?q={urllib.parse.quote(args.title)}")
    except Exception:
        pass
    exact = [h for h in hits if args.title.lower() in str(h.get("path", "")).lower()]

    if exact:
        print(f"[DUP] 已有 {len(exact)} 条命中：")
        for h in exact[:5]:
            print(f"  - {h.get('path')}")
        if args.check:
            print("[STOP] --check 模式，未上载。")
            return 2
        if not args.append:
            print("[STOP] 拒绝重复入库。确认要追加内容请加 --append（走 update）。")
            return 2
        name = exact[0]["path"].rsplit("/", 1)[-1].removesuffix(".md")
        res = req("POST", "/update", {"name": name, "content": content, "append": True, "by": args.author or DEFAULT_AUTHOR})
        print(f"[OK] 已追加到《{name}》→ {exact[0]['path']}")
        return 0

    if args.check:
        print("[OK] 无重复，可上载（去掉 --check 加 --file/--text 重跑）。")
        return 0

    # 3. 上载
    payload = {
        "title": args.title,
        "content": content,
        "tags": [t.strip() for t in args.tags.split(",") if t.strip()],
        "dir": args.dir,
        "source": args.source or "对话抽取",
        "author": args.author or DEFAULT_AUTHOR,
    }
    res = req("POST", "/add", payload)
    print(f"[OK] 已入库《{args.title}》→ {args.dir}/ ｜ 本机 http://127.0.0.1:3783 ｜ 局域网 http://192.168.0.4:3783")
    return 0


if __name__ == "__main__":
    sys.exit(main())
