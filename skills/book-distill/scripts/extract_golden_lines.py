#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""金句/名场面摘录工具（book-distill 阶段②金句digest用）

用法:
    python extract_golden_lines.py --chapters-dir ./chapters [--per-chapter 20] [--out digest.txt]

逻辑（源自《以日为鉴》实战脚本）:
  - 清洗引注标记 [1]/[J]/[M] 等
  - 按句切分，筛选含人生/时代/命运类关键词且长度15-90字的句子
  - 去重保序，每章取前 N 句，输出按章分节的 digest

输出为素材底稿，使用前需人工复核；金句引用后必须接白话解读。
"""
import argparse, os, re

KEY = ['一代人', '一代', '时代', '命运', '人生', '选择', '代价', '再也不会', '从此',
       '输在', '没人', '谁也', '只能', '错过', '埋下', '改变', '决定', '掉进', '翻身',
       '崩溃', '牺牲', '铁饭碗', '后悔', '如果', '除非', '唯一', '最后的', '不再']
NOISE = ['参考文献', 'http', '出版', '译者', '注释', 'PAGE']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--chapters-dir', required=True)
    ap.add_argument('--per-chapter', type=int, default=20)
    ap.add_argument('--out', default='golden_digest.txt')
    args = ap.parse_args()

    out = []
    for fn in sorted(os.listdir(args.chapters_dir)):
        m = re.match(r'(ch\d+)', fn)
        if not m or not fn.endswith('.txt'):
            continue
        raw = open(os.path.join(args.chapters_dir, fn), encoding='utf-8', errors='ignore').read()
        raw = re.sub(r'\[\d+\]|\[J\]|\[M\]', '', raw)
        picked, seen = [], set()
        for s in re.split(r'(?<=[。！？])', raw):
            s = s.strip()
            if not (15 < len(s) < 90):
                continue
            if any(x in s for x in NOISE):
                continue
            if any(k in s for k in KEY) and s[:12] not in seen:
                seen.add(s[:12])
                picked.append(s)
        out.append(f'===== {m.group(1)} =====\n' + '\n'.join(picked[:args.per_chapter]))
        print(f'{m.group(1)}: 摘录 {min(len(picked), args.per_chapter)} 句')

    with open(args.out, 'w', encoding='utf-8') as f:
        f.write('\n\n'.join(out))
    print('digest 已存:', args.out)


if __name__ == '__main__':
    main()
