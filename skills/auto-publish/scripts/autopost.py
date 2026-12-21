#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""autopost.py — 自动发布一稿多发统一入口。

用法：
  python autopost.py status                      # 四平台登录态一览
  python autopost.py login <platform> <alias>    # 扫码登录（弹可见窗口）
  python autopost.py check <platform> <alias>    # 登录态检查 valid/invalid
  python autopost.py gzh --title T --html F ...  # 公众号透传（= sau wechat upload-article）
  python autopost.py <platform> ...              # 其余参数原样透传给 sau

platform ∈ wechat | xiaohongshu | douyin | tencent
SAU 路径探测：$AUTOPUBLISH_SAU → ~/.autopublish.json(sau_home) → D:\\code\\social-auto-upload
"""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PLATFORMS = ("wechat", "xiaohongshu", "douyin", "tencent", "kuaishou")
COOKIE_PREFIX = {"wechat": "wechat_", "xiaohongshu": "xiaohongshu_",
                 "douyin": "douyin_", "tencent": "tencent_", "kuaishou": "kuaishou_"}
CONFIG = Path.home() / ".autopublish.json"
DEFAULT_SAU = r"D:\code\social-auto-upload"


def find_sau() -> Path:
    env = os.environ.get("AUTOPUBLISH_SAU")
    if env and Path(env).is_dir():
        return Path(env)
    if CONFIG.exists():
        try:
            home = json.loads(CONFIG.read_text(encoding="utf-8")).get("sau_home")
            if home and Path(home).is_dir():
                return Path(home)
        except Exception:
            pass
    if Path(DEFAULT_SAU).is_dir():
        return Path(DEFAULT_SAU)
    sys.exit("[autopublish] 找不到 social-auto-upload 项目。"
             "请设置环境变量 AUTOPUBLISH_SAU，或在 %s 写 {\"sau_home\": \"<路径>\"}" % CONFIG)


def sau_exe(sau: Path) -> Path:
    for cand in (sau / ".venv" / "Scripts" / "sau.exe",   # Windows venv
                 sau / ".venv" / "bin" / "sau",           # POSIX venv
                 sau / "sau"):
        if cand.exists():
            return cand
    sys.exit("[autopublish] 在 %s 下没找到 sau 可执行文件（先装依赖：uv sync 或 pip install -e .）" % sau)


def cookies_dir(sau: Path) -> Path:
    d = sau / "cookies"
    d.mkdir(exist_ok=True)
    return d


def cmd_status(sau: Path, argv: list[str]) -> int:
    cdir = cookies_dir(sau)
    print("SAU 根目录:", sau)
    print("cookie 目录:", cdir)
    print()
    rows = []
    for p in PLATFORMS:
        files = sorted(f for f in cdir.glob(COOKIE_PREFIX[p] + "*.json")
                       if not f.stem.endswith(".identity"))
        if not files:
            rows.append((p, "-", "❌ 未登录"))
            continue
        newest = max(files, key=lambda f: f.stat().st_mtime)
        age_h = (datetime.now().timestamp() - newest.stat().st_mtime) / 3600
        alias = newest.stem.replace(COOKIE_PREFIX[p], "", 1)
        state = "✅ %.0fh 前" % age_h if age_h < 22 else "⚠️ %.0fh 前（约 24h 过期，建议重扫）" % age_h
        rows.append((p, alias, state))
    w = max(len(r[1]) for r in rows)
    for p, alias, state in rows:
        print("  %-12s %-*s  %s" % (p, w, alias, state))
    print()
    print("提示：过期账号执行  python autopost.py login <platform> <alias>")
    return 0


def main() -> int:
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    sau = find_sau()
    exe = str(sau_exe(sau))
    action, rest = argv[0], argv[1:]

    if action == "status":
        return cmd_status(sau, rest)

    if action == "login":
        if len(rest) < 2:
            print("用法: autopost.py login <platform> <alias>"); return 2
        platform, alias = rest[0], rest[1]
        if platform not in PLATFORMS:
            print("platform 必须是:", ", ".join(PLATFORMS)); return 2
        return subprocess.call([exe, platform, "login", "--account", alias, "--timeout", "600"])

    if action == "check":
        if len(rest) < 2:
            print("用法: autopost.py check <platform> <alias>"); return 2
        platform, alias = rest[0], rest[1]
        return subprocess.call([exe, platform, "check", "--account", alias])

    # 其余全部透传（gzh 视为 wechat 的 upload-article 快捷方式）
    if action == "gzh":
        return subprocess.call([exe, "wechat", "upload-article"] + rest)
    platform = action
    if platform not in PLATFORMS:
        print("未知动作/平台:", action); print(__doc__); return 2
    return subprocess.call([exe, platform] + rest)


if __name__ == "__main__":
    sys.exit(main())
