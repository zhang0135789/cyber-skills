#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""数字锚点回书核验工具（book-distill 第一轮审计用）

用法:
    python verify_anchors.py --chapters-dir ./chapters --anchors anchors.json [--out report.json]

anchors.json 格式:
[
  {"episode": 2, "chapter": "ch05",
   "anchors": ["起薪5年+3000日元 vs 初中生+2.3万", "每2.7人1个背300万日元贷款"]}
]

逻辑:
  1. 从锚点句提取数字token，先在主标章检索（文本去空白比对）
  2. 未命中 -> 全书检索（跨章命中=合法，标注来源章，降为B级通过）
  3. 仍未命中 -> 报错（C级，需整改为书内实数或删除）
  4. 非数字关键词（如「兰伯西」「平成三大崩溃」）整词检索主标章，未命中查全书

退出码: 0=全部命中  1=存在未命中
"""
import argparse, json, os, re, sys


def norm(path):
    with open(path, encoding='utf-8', errors='ignore') as f:
        return re.sub(r'\s', '', f.read())


def load_chapters(chapters_dir):
    chapters = {}
    for fn in sorted(os.listdir(chapters_dir)):
        m = re.match(r'(ch\d+)', fn)
        if m and fn.endswith('.txt'):
            chapters[m.group(1)] = norm(os.path.join(chapters_dir, fn))
    return chapters


def check_anchor(anchor, primary, chapters):
    """返回 (status, detail)。status: hit / cross / miss"""
    tokens = set(re.findall(r'\d+\.?\d*', anchor))
    words = re.findall(r'[\u4e00-\u9fa5]{4,8}(?=案|崩溃|制度|保险|危机|效应|陷阱|三角)', anchor)
    checks = [(t, True) for t in tokens] + [(w, False) for w in set(words)]
    if not checks:
        return 'hit', '无数token，跳过（人工复核）'
    miss_in_primary = [t for t, _ in checks if t not in chapters.get(primary, '')]
    if not miss_in_primary:
        return 'hit', '主标章全部命中'
    cross = []
    for t in miss_in_primary:
        where = [c for c, txt in chapters.items() if t in txt]
        if not where:
            return 'miss', f'「{t}」全书未命中'
        cross.append(f'「{t}」→{",".join(where)}')
    return 'cross', '跨章命中: ' + '；'.join(cross)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--chapters-dir', required=True)
    ap.add_argument('--anchors', required=True, help='anchors.json 路径')
    ap.add_argument('--out', help='报告输出 json 路径')
    args = ap.parse_args()

    chapters = load_chapters(args.chapters_dir)
    if not chapters:
        sys.exit('chapters 目录为空或命名不符 chNN.txt')
    items = json.load(open(args.anchors, encoding='utf-8'))

    report, has_miss = [], False
    for item in items:
        ep, ch = item['episode'], item.get('chapter', '')
        for a in item['anchors']:
            status, detail = check_anchor(a, ch, chapters)
            mark = {'hit': 'OK', 'cross': 'CROSS', 'miss': 'MISS'}[status]
            if status == 'miss':
                has_miss = True
            line = f"期{ep}({ch}) [{mark}] {a[:50]} | {detail}"
            print(('✅ ' if status != 'miss' else '❌ ') + line)
            report.append({'episode': ep, 'chapter': ch, 'anchor': a,
                           'status': status, 'detail': detail})

    total = len(report)
    hits = sum(1 for r in report if r['status'] != 'miss')
    print(f'\n锚点 {total} 条：命中 {hits}（含跨章 {sum(1 for r in report if r["status"]=="cross")}），未命中 {total-hits}')
    if args.out:
        json.dump(report, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('报告已存:', args.out)
    sys.exit(1 if has_miss else 0)


if __name__ == '__main__':
    main()
