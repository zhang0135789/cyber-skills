#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Book-distill manuscript lint: detect review points, never replace human audit.

The checker accepts the blockquote-style body in output-template.md and ordinary
Markdown paragraphs. Exit codes: 0=no findings; 1=B/manual review; 2=C/must fix;
3=usage or file error.

v0.3.1 (2026-12-18, GPT对照稿实测移植, oral-copy-rewrite rules二十一节联动):
  新增 复述承接开场C／讲解腔句式C／设问>5 B／首句hedging B 四检；
  输出口播时长估算（@4.7字/秒，抖音生死线130秒）；
  CTA 启发式增加「预告+悬念问句」豁免（下一期…？为系列定版结尾型）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys

CONNECTIVES = ["然而", "因此", "即便如此", "与此同时", "进而", "从而", "毋庸置疑"]
BANNED = ["让我们", "不妨", "倘若", "众所周知", "综上", "总而言之"]
# Keep only explicit framing/imperative phrases. Broad terms such as「这才是」
# or「说白了就是」are context-sensitive and must not be hard-failed.
DADAO = ["大道理就一句", "记住这个", "记住这点", "我只告诉你", "普通人要盯着",
         "有个细节说明问题", "你要知道"]
# 讲解腔句式（2026-12-18 GPT对照稿实测：GPT讲解腔特征句式，出现即C级，引语豁免）
DADAO_PATTERNS = [
    (r"最值得(琢磨|回味|玩味)", "引语解读框架：引语读完就停，别替观众翻译"),
    (r"更讽刺的是", "替观众标注情绪：让事实自己讽刺"),
    (r"这就是[^。？！!?]{0,16}最[^。？！!?]{0,10}的地方", "升华合唱框架：停在事实句号"),
]
# 复述承接开场（oral-copy-rewrite rules十二节修正案：实战三连否决，出现即C级）
RECAP_OPEN = re.compile(
    r"^(?:上一期|上一集|上集|上回)[，,]?\s*(?:我们)?(?:讲了|说到|回顾|聊了|讲过)"
    r"|^(?:前面说到|咱们上回)")
# 首句hedging（断言弱化；oral-copy-rewrite rules二十一节特征5）
HEDGES = ["可能", "似乎", "也许", "或许", "大概", "未必"]
SOFT_AI = ["其实", "真正", "说白了", "本质上", "归根结底"]
CN_NUM = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
          "六": 6, "七": 7, "八": 8, "九": 9}


def cn2int(value: str):
    value = value.strip()
    if value.isdigit():
        return int(value)
    if not value or any(ch not in "零一二三四五六七八九十百两" for ch in value):
        return None
    value = value.replace("两", "二")
    if "百" in value:
        parts = value.split("百")
        if len(parts) != 2 or not parts[0]:
            return None
        base = CN_NUM.get(parts[0][0]) if len(parts[0]) == 1 else None
        return None if base is None else base * 100 + (cn2int(parts[1]) or 0)
    if "十" in value:
        parts = value.split("十")
        head = CN_NUM.get(parts[0], 1) if parts[0] else 1
        tail = CN_NUM.get(parts[1], 0) if parts[1] else 0
        if (parts[0] and parts[0] not in CN_NUM) or (parts[1] and parts[1] not in CN_NUM):
            return None
        return head * 10 + tail
    return CN_NUM.get(value) if len(value) == 1 else None


def extract_body(text: str):
    """Return body and whether an explicit body marker was found."""
    match = re.search(r"(?m)^\s*#{1,6}\s*口播正文[^\n]*\r?\n(.*?)(?=^\s*#{1,6}\s*发布元信息\b|\Z)", text, re.S | re.M)
    if match:
        return match.group(1), True
    lines = [line for line in text.splitlines()
             if not line.lstrip().startswith(("#", "---", "|", "```"))]
    return "\n".join(lines), False


def extract_metadata(text: str) -> str:
    match = re.search(r"(?m)^\s*#{1,6}\s*发布元信息\b[^\n]*\r?\n(.*?)(?=^\s*#{1,6}\s|\Z)", text, re.S | re.M)
    return match.group(1) if match else ""


def strip_frontmatter(text: str) -> str:
    text = text.lstrip("\ufeff")
    match = re.match(r"\A---\r?\n.*?\r?\n---\r?\n?", text, re.S)
    return text[match.end():] if match else text


def strip_quote_prefixes(text: str) -> str:
    return re.sub(r"(?m)^\s{0,3}>\s?", "", text)


def paragraphs(text: str) -> list[str]:
    cleaned = strip_quote_prefixes(text)
    cleaned = re.sub(r"(?m)^\s*```.*?$", "", cleaned)
    return [p.strip() for p in re.split(r"\n\s*\n", cleaned) if p.strip()]


def quoted_spans(text: str) -> list[str]:
    pattern = re.compile(r'“([^”]*)”|「([^」]*)」|"([^"\n]*)"')
    return [next((g for g in match.groups() if g is not None), "") for match in pattern.finditer(text)]


def remove_quoted_spans(text: str) -> str:
    return re.sub(r'“[^”]*”|「[^」]*」|"[^"\n]*"', "", text)


def find_issues(text: str, path: str, opt) -> list[dict]:
    issues = []

    def add(level, item, pos, sample, why):
        issues.append({"level": level, "item": item, "file": path,
                       "pos": pos, "sample": str(sample)[:80], "why": why})

    body, marked = extract_body(text)
    body_clean = strip_quote_prefixes(body)
    body_flat = re.sub(r"\s+", "", body_clean)
    paras = paragraphs(body)

    # 1. First line / hook. Blockquote prefixes are normalized, not discarded.
    if paras:
        first_sent = re.split(r"[。！？!?\n]", paras[0])[0].strip()
        if not first_sent:
            add("B", "首句缺失", 0, paras[0], "正文首段解析不出首句，人工检查结构")
        else:
            if len(first_sent) > opt.first_max:
                add("B", "首句超长", 0, first_sent,
                    f"首句兼标题 {len(first_sent)} 字 > 上限 {opt.first_max}")
            if not first_sent.startswith(("“", "「", '"')):
                for hedge in HEDGES:
                    if hedge in first_sent:
                        add("B", "首句断言弱化", 0, first_sent,
                            f"首句含「{hedge}」类hedging——断言直给利害，禁模糊词稀释首秒冲突（rules二十一节）")
                        break
    elif marked:
        add("C", "正文为空", 0, "", "口播正文标记下没有可识别的正文段落")

    # 1b. 复述承接开场（rules十二节修正案；正解=十三节六型）
    for idx, para in enumerate(paras[:3]):
        if para.startswith(("“", "「", '"')):
            continue
        if RECAP_OPEN.match(para):
            add("C", "复述承接开场", idx + 1, para[:30],
                "开场复述上集=零悬念（三连否决）；正解=状态卡跳接/上期结论反转（rules十三节六型），反转式承接请人工放行")
            break

    # 2. Length: excludes Markdown quote markers and whitespace.
    n_words = len(body_flat)
    if marked and not (opt.min_words <= n_words <= opt.max_words):
        add("B", "字数出区间", 0, f"{n_words}字",
            f"正文 {n_words} 字，要求 {opt.min_words}-{opt.max_words}（超标按拆集规则处理）")

    quotes = quoted_spans(body_clean)
    quote_chars = sum(len(value) for value in quotes)
    net = remove_quoted_spans(body_clean)
    net_flat = re.sub(r"\s+", "", net)
    # 3. Quotation ratio is an editorial warning, not a legal safe harbor.
    if n_words > 0 and quote_chars * 100 / n_words > opt.quote_max:
        ratio = round(quote_chars * 100 / n_words, 1)
        add("B", "引用密度超标", 0, f"{ratio}%",
            f"引语 {quote_chars} 字 / 正文 {n_words} 字 > {opt.quote_max}%；比例不是版权免责线，仍需逐段审查引用必要性与表达独立性")

    # 4. Bookish connectives and explicit framework phrases (quotes exempt).
    for word in CONNECTIVES:
        for match in re.finditer(re.escape(word), net_flat):
            add("C", "书面连接词", match.start(), net_flat[max(0, match.start()-10):match.start()+len(word)+10],
                f"「{word}」书面语残留，改成自然口语或删除")
    for word in BANNED:
        for match in re.finditer(re.escape(word), net_flat):
            add("C", "AI味禁词", match.start(), net_flat[max(0, match.start()-10):match.start()+len(word)+10],
                f"「{word}」属于禁用框架表达，改成具体叙述")
    for word in DADAO:
        for match in re.finditer(re.escape(word), net_flat):
            add("C", "爹味框架词", match.start(), net_flat[max(0, match.start()-10):match.start()+len(word)+10],
                f"「{word}」属于指令/讲台式框架表达；结论交给事实、数字与画面")
    for pattern, why in DADAO_PATTERNS:
        for match in re.finditer(pattern, net_flat):
            add("C", "讲解腔句式", match.start(), net_flat[max(0, match.start()-10):match.start()+24],
                f"{why}（oral-copy-rewrite rules二十一节；引语内豁免请人工放行）")

    # 5. Soft AI words: B only, human decides based on context.
    for word in SOFT_AI:
        for match in re.finditer(re.escape(word), net_flat):
            add("B", "软AI词待判", match.start(), net_flat[max(0, match.start()-10):match.start()+len(word)+15],
                f"「{word}」需结合上下文判断；不是单词命中即判错")

    # 6. Long sentences; blockquote lines and paragraph boundaries are handled.
    sentence_text = re.sub(r"\n+", "。", net_flat)
    for sentence in re.split(r"[。！？；!?;]", sentence_text):
        if len(sentence) > opt.long_sentence:
            add("B", "硬长句", 0, sentence[:70] + "…",
                f"{len(sentence)} 字 > {opt.long_sentence}；引语已豁免，人工判断是否需要拆句")

    # 7. Sensitive mapping: body + publish metadata only, never audit notes/frontmatter.
    mapping_scope = body_clean + "\n" + extract_metadata(text)
    for old, new in opt.map:
        for match in re.finditer(re.escape(old), mapping_scope):
            add("C", "敏感词残留", match.start(), mapping_scope[max(0, match.start()-10):match.start()+len(old)+10],
                f"「{old}」应写「{new}」（检查正文与发布元信息）")

    # 8. Total count consistency: only public-facing content is scanned.
    if opt.total:
        public_text = mapping_scope
        for match in re.finditer(r"(?<!第)([零一二三四五六七八九十百两\d]{1,4})(?=期|条|集)", public_text):
            value = cn2int(match.group(1))
            if value is None or value == opt.total:
                continue
            add("B", "总量表述存疑", match.start(), match.group(0),
                f"「{match.group(0)}」解析为 {value}，与 --total {opt.total} 不一致；确认是否指分期/局部数量")

    # 8b. 设问密度（rules二十一节特征2：自问自答当场还清好奇债）
    q_count = net_flat.count("？") + net_flat.count("?")
    if q_count > 5:
        add("B", "设问过密", 0, f"正文{q_count}个问句",
            "自问自答>5=句式可预测且每问当场还清好奇债——保留最狠的1-2问，其余改陈述（rules二十一节）")

    # 9. CTA: require an interaction cue or specific audience question.
    if paras:
        tail = "".join(paras[-3:])
        explicit_cta = re.search(r"评论区|留言|报(?:个数|一下|一个数)|扣\s*[12]|打\s*[12]|选\s*[AB]|你会选|分享(?:一下|出来)|说说你|告诉我", tail)
        direct_question = re.search(r"你[^。！？!?]{2,32}[？?]", tail)
        # 预告+悬念问句（rules十七节预告型定版结尾）：下一期…？带具体悬念，不算叙述反问
        preview_question = re.search(r"下一[期集][^。！？!?]{0,20}[？?]", tail)
        if not explicit_cta and not direct_question and not preview_question:
            add("B", "缺结尾CTA", 0, tail[-60:], "结尾未识别到明确互动动作或面向观众的具体问题")
        elif direct_question and not explicit_cta and not preview_question:
            add("B", "CTA需人工确认", 0, tail[-60:], "结尾是面向观众的问句，但未明确互动动作；确认它不是仅供叙述的反问")

    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="蒸馏成稿机检（定位疑点，人工终审）")
    parser.add_argument("files", nargs="+", help="成稿 Markdown 文件")
    parser.add_argument("--first-max", type=int, default=16)
    parser.add_argument("--min-words", type=int, default=600)
    parser.add_argument("--max-words", type=int, default=900)
    parser.add_argument("--quote-max", type=int, default=20)
    parser.add_argument("--long-sentence", type=int, default=60)
    parser.add_argument("--map", action="append", default=[], metavar="原词=替代")
    parser.add_argument("--total", type=int, default=0)
    parser.add_argument("--json", action="store_true")
    try:
        opt = parser.parse_args()
        opt.map = [tuple(value.split("=", 1)) for value in opt.map if "=" in value]
    except SystemExit:
        return 3

    all_issues = []
    durations = []
    for filename in opt.files:
        try:
            with open(filename, "r", encoding="utf-8-sig", newline=None) as handle:
                content = strip_frontmatter(handle.read())
        except OSError as exc:
            print(f"[FAIL] 读不到 {filename}: {exc}")
            return 3
        all_issues.extend(find_issues(content, filename, opt))
        body_txt, _ = extract_body(content)
        est_seconds = round(len(re.sub(r"\s", "", strip_quote_prefixes(body_txt))) / 4.7)
        durations.append((filename, est_seconds))

    count_c = sum(issue["level"] == "C" for issue in all_issues)
    count_b = sum(issue["level"] == "B" for issue in all_issues)
    if opt.json:
        print(json.dumps({"issues": all_issues,
                          "summary": {"C": count_c, "B": count_b,
                                      "files": [{"file": fp, "est_seconds": sec}
                                                for fp, sec in durations]}},
                         ensure_ascii=False, indent=2))
    elif not all_issues:
        for fp, sec in durations:
            print(f"≈ {fp}: 口播时长估算 {sec // 60}分{sec % 60:02d}秒（@4.7字/秒）")
        print("[PASS] 机检无疑点（人工终审仍需做：人类口语测试/锚点回书/版权审查）")
        return 0
    else:
        current = None
        for issue in sorted(all_issues, key=lambda item: (item["file"], item["level"])):
            if issue["file"] != current:
                current = issue["file"]
                print(f"== {current} ==")
            print(f"[{issue['level']}] {issue['item']} @pos{issue['pos']}: {issue['sample']}")
            print(f"      ↳ {issue['why']}")
        for fp, sec in durations:
            print(f"≈ {fp}: 口播时长估算 {sec // 60}分{sec % 60:02d}秒（@4.7字/秒；抖音生死线130秒）")
        print(f"\n合计 C={count_c}（必改） B={count_b}（人工判定/整改）——机检不替代人工审计")
    return 2 if count_c else (1 if count_b else 0)


if __name__ == "__main__":
    sys.exit(main())
