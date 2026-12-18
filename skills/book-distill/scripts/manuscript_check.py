#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
manuscript_check.py — 蒸馏成稿机检（借鉴女娲 quality_check.py 思路，v0.2.0 起内置）

覆盖三轮审计中可程序化的项：第三轮口语化扫描全项 + 第二轮兜底简表中的字数/禁词/引用密度。
原则：机检只定位疑点并给原因，**不判死**——每条都需人工按「人类口语测试」终审；
引语（""/「」内）一律豁免连接词/长句/AI词扫描。

用法：
  python manuscript_check.py <稿1.md> [稿2.md ...] [选项]
选项：
  --first-max 16        首句兼标题最大字数
  --min-words 600       正文最少字数
  --max-words 900       正文最多字数
  --quote-max 20        引用密度上限（%，引语字数/正文总字数）
  --long-sentence 60    长句上限（字，引语豁免）
  --map 原词=替代       敏感词映射（可多次；原词在任何位置残留=疑点，元信息同查）
  --total N             系列总条数（含预告；检查「X期/X条/X集」表述与总量矛盾，「第X期」序数豁免）

退出码：0 无疑点 / 1 有B级疑点 / 2 有C级疑点 / 3 用法或读文件错误
输出：可读清单（默认）或 --json。
"""
import argparse
import json
import re
import sys

# 第三轮口语化：书面连接词（=0）
CONNECTIVES = ["然而", "因此", "即便如此", "与此同时", "进而", "从而", "毋庸置疑"]
# 第二轮兜底禁词（=0，AI味/元叙述/升华）
BANNED = ["让我们", "不妨", "倘若", "众所周知", "综上", "总而言之"]
# 爹味框架词（2026-12-18立规：教导的姿态才是爹味；出现即C级，引语豁免）
DADAO = ["大道理就一句", "记住这个", "我只告诉你", "普通人要盯着",
         "有个细节说明问题", "这才是", "说白了就是", "你要知道"]
# 软AI词（出现即报，人工判：+抽象结论=C，+事实陈述豁免）
SOFT_AI = ["其实", "真正", "说白了", "本质上", "归根结底"]

CN_NUM = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6,
          "七": 7, "八": 8, "九": 9}


def cn2int(s: str):
    """中文数字（一百以内）或阿拉伯数字 → int，失败返回 None"""
    s = s.strip()
    if s.isdigit():
        return int(s)
    if not s or any(ch not in "零一二三四五六七八九十百两" for ch in s):
        return None
    s = s.replace("两", "二")
    if "百" in s:
        parts = s.split("百")
        if len(parts) != 2 or not parts[0]:
            return None
        base = CN_NUM.get(parts[0][0], None) if len(parts[0]) == 1 else None
        if base is None:
            return None
        rest = parts[1]
        return base * 100 + (cn2int(rest) or 0)
    if "十" in s:
        parts = s.split("十")
        head = CN_NUM.get(parts[0], 1) if parts[0] else 1
        tail = CN_NUM.get(parts[1], 0) if parts[1] else 0
        if parts[0] and parts[0] not in CN_NUM or parts[1] and parts[1] not in CN_NUM:
            return None
        return head * 10 + tail
    if len(s) == 1:
        return CN_NUM.get(s)
    # 十位以下复合（如「十五」已由上面分支处理；「二五」这类非规则组合不解析）
    return None


def extract_body(text: str):
    """取口播正文：优先「### 口播正文」到「#### 发布元信息」之间；无标记则全文件去标题。"""
    m = re.search(r"#+\s*口播正文[^\n]*\n(.*?)(?=\n#+\s*发布元信息|\Z)", text, re.S)
    if m:
        return m.group(1), True
    lines = [ln for ln in text.splitlines()
             if not ln.lstrip().startswith(("#", ">", "---", "|", "```"))]
    return "\n".join(lines), False


def strip_frontmatter(text: str) -> str:
    if text.startswith("---"):
        m = re.match(r"^---\n.*?\n---\n?", text, re.S)
        if m:
            return text[m.end():]
    return text


def find_issues(text: str, path: str, opt) -> list:
    issues = []

    def add(level, item, pos, sample, why):
        issues.append({"level": level, "item": item, "file": path,
                       "pos": pos, "sample": sample[:60], "why": why})

    body, marked = extract_body(text)
    body_flat = re.sub(r"\s+", "", body)

    # 1. 首句兼标题
    paras = [p.strip() for p in body.split("\n") if p.strip() and not p.strip().startswith(("#", ">"))]
    if paras:
        first_para = paras[0].lstrip("> ").strip()
        first_sent = re.split(r"[。！？!?\n]", first_para)[0].strip()
        n = len(first_sent)
        if n == 0:
            add("B", "首句缺失", 1, first_para[:40], "正文首段解析不出首句，人工检查结构")
        elif n > opt.first_max:
            add("B", "首句超长", 1, first_sent,
                f"首句兼标题 {n} 字 > 上限 {opt.first_max}（钩子要一秒读完）")
    elif marked:
        add("B", "正文为空", 0, "", "口播正文标记下没有内容")

    # 2. 字数区间
    n_words = len(body_flat)
    if marked and not (opt.min_words <= n_words <= opt.max_words):
        add("B", "字数出区间", 0, f"{n_words}字",
            f"正文 {n_words} 字，要求 {opt.min_words}-{opt.max_words}（超标走拆集标准）")

    # 引语提取（豁免扫描）
    quotes = re.findall(r"“([^”]*)”|「([^」]*)」", body)
    quote_chars = sum(len(a or b) for a, b in quotes)
    net = re.sub(r"“[^”]*”|「[^」]*」", "", body)
    # 换行=句读边界（防跨段粘连误报长句）；行内空白删除
    net_flat = re.sub(r"\n+", "。", net)
    net_flat = re.sub(r"[ \t\r]+", "", net_flat)

    # 3. 引用密度
    if n_words > 0 and quote_chars * 100 // n_words > opt.quote_max:
        add("B", "引用密度超标", 0, f"{quote_chars * 100 // n_words}%",
            f"引语 {quote_chars} 字 / 正文 {n_words} 字 > {opt.quote_max}%（金句是素材不是正文）")

    # 4. 书面连接词 + 禁词（引语豁免）
    for w in CONNECTIVES:
        for m in re.finditer(re.escape(w), net_flat):
            add("C", "书面连接词", m.start(), net_flat[max(0, m.start() - 10):m.start() + len(w) + 10],
                f"「{w}」书面语残留=0（引语内豁免项请人工放行）")
    for w in BANNED:
        for m in re.finditer(re.escape(w), net_flat):
            add("C", "AI味禁词", m.start(), net_flat[max(0, m.start() - 10):m.start() + len(w) + 10],
                f"「{w}」禁词（问候/元叙述/升华类），改写为口语")
    for w in DADAO:
        for m in re.finditer(re.escape(w), net_flat):
            add("C", "爹味框架词", m.start(), net_flat[max(0, m.start() - 10):m.start() + len(w) + 10],
                f"「{w}」教导姿态（oral-copy-rewrite rules十四节）：结论交给事实/数字/画面，或改情节递进带出")

    # 5. 软AI词（人工判定豁免）
    for w in SOFT_AI:
        for m in re.finditer(re.escape(w), net_flat):
            add("B", "软AI词待判", m.start(), net_flat[max(0, m.start() - 10):m.start() + len(w) + 15],
                f"「{w}」+抽象结论=C，+事实陈述（如「真正的大砍价在1991年」）豁免——人工判")

    # 6. 长句（引语豁免；按句读切分）
    for sent in re.split(r"[。！？；!?;]", net_flat):
        if len(sent) > opt.long_sentence:
            add("B", "硬长句", 0, sent[:60] + "…",
                f"{len(sent)} 字 > {opt.long_sentence}（枚举句靠分号停顿的已按分号切，仍超需人工拆）")

    # 7. 敏感词映射（全文件含元信息）
    for k, v in opt.map:
        for m in re.finditer(re.escape(k), text):
            add("C", "敏感词残留", m.start(), text[max(0, m.start() - 10):m.start() + len(k) + 10],
                f"「{k}」应写「{v}」（映射表正文残留=0）")

    # 8. 期数表述一致性
    if opt.total:
        for m in re.finditer(r"(?<!第)([零一二三四五六七八九十百两\d]{1,4})(?=期|条|集)", text):
            v = cn2int(m.group(1))
            if v is None or v == opt.total:
                continue
            add("B", "总量表述存疑", m.start(), m.group(0),
                f"「{m.group(0)}」解析为 {v}，与 --total {opt.total} 不一致；确认是序数/分期数后人工放行")

    # 9. 结尾互动 CTA
    if paras:
        tail = "".join(paras[-3:])
        if not re.search(r"[?？]|评论区|打\s*[12]|扣\s*[12]|报一?个|站队|留言", tail):
            add("B", "缺结尾CTA", 0, tail[-40:],
                "结尾 3 段无具体可一秒回答的互动钩")

    return issues


def main() -> int:
    ap = argparse.ArgumentParser(description="蒸馏成稿机检（定位疑点，人工终审）")
    ap.add_argument("files", nargs="+", help="成稿 md 文件（一个或多个）")
    ap.add_argument("--first-max", type=int, default=16)
    ap.add_argument("--min-words", type=int, default=600)
    ap.add_argument("--max-words", type=int, default=900)
    ap.add_argument("--quote-max", type=int, default=20)
    ap.add_argument("--long-sentence", type=int, default=60)
    ap.add_argument("--map", action="append", default=[], metavar="原词=替代",
                    help="敏感词映射，可多次")
    ap.add_argument("--total", type=int, default=0, help="系列总条数（含预告）")
    ap.add_argument("--json", action="store_true", help="JSON 输出")
    try:
        opt = ap.parse_args()
        opt.map = [tuple(s.split("=", 1)) for s in opt.map if "=" in s]
    except SystemExit:
        return 3

    all_issues = []
    for f in opt.files:
        try:
            with open(f, "r", encoding="utf-8-sig") as fh:
                text = strip_frontmatter(fh.read())
        except OSError as e:
            print(f"[FAIL] 读不到 {f}: {e}")
            return 3
        all_issues.extend(find_issues(text, f, opt))

    c = sum(1 for i in all_issues if i["level"] == "C")
    b = sum(1 for i in all_issues if i["level"] == "B")

    if opt.json:
        print(json.dumps({"issues": all_issues, "summary": {"C": c, "B": b}},
                         ensure_ascii=False, indent=2))
    else:
        if not all_issues:
            print("[PASS] 机检无疑点（人工终审仍需做：人类口语测试/锚点回书）")
            return 0
        cur = None
        for i in sorted(all_issues, key=lambda x: (x["file"], x["level"])):
            if i["file"] != cur:
                cur = i["file"]
                print(f"== {cur} ==")
            print(f"[{i['level']}] {i['item']} @pos{i['pos']}: {i['sample']}")
            print(f"      ↳ {i['why']}")
        print(f"\n合计 C={c}（建议重写/必改） B={b}（人工判定/整改）—— 机检只定位，终审在人")

    return 2 if c else (1 if b else 0)


if __name__ == "__main__":
    sys.exit(main())
