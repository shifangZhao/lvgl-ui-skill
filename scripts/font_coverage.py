#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查 LVGL 字体文件是否覆盖指定文本。

解析 lv_font_*.c 里的 cmaps：
  - FORMAT0_TINY：连续区间
  - SPARSE_TINY：range_start + unicode_list 偏移

用法：
  python font_coverage.py ui/generated/guider_fonts --text "已连接在线离线"
  python font_coverage.py ui/generated/guider_fonts --file runtime.txt --size 12
  python font_coverage.py ui/generated/guider_fonts --text "待同步" --json

退出码：0 全部覆盖，1 存在缺字，2 参数或文件错误。
"""

import argparse
import glob
import json
import os
import re
import sys


def setup_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


CMAP_BLOCK = re.compile(
    r"static\s+const\s+lv_font_fmt_txt_cmap_t\s+cmaps\s*\[\s*\]\s*=\s*\{(.*?)\n\};",
    re.S,
)
CMAP_ENTRY = re.compile(
    r"\{\s*\.range_start\s*=\s*(0x[0-9a-fA-F]+|\d+)\s*,"
    r"\s*\.range_length\s*=\s*(0x[0-9a-fA-F]+|\d+)\s*,"
    r".*?\.unicode_list\s*=\s*(\w+)\s*,.*?\.type\s*=\s*(\w+)\s*\}",
    re.S,
)
LIST_DECL = re.compile(
    r"(?:static\s+)?const\s+uint(?:16|32)_t\s+(unicode_list_\d+)\s*\[\s*\]\s*=\s*\{(.*?)\};",
    re.S,
)


def parse_font(path):
    """返回 (字号, 码点集合)。解析失败返回 (None, set())。"""
    with open(path, encoding="utf-8", errors="replace") as f:
        src = f.read()

    # 字号取扩展名前最后一段数字，如 lv_font_simsun_16_cjk.c 的 16。
    m = re.search(r"_(\d+)(?=[^/]*\.c(?:\.c)?$)", os.path.basename(path))
    size = int(m.group(1)) if m else None

    lists = {}
    for name, body in LIST_DECL.findall(src):
        raw = re.findall(r"0x[0-9a-fA-F]+|\d+", body)
        lists[name] = [int(v, 0) for v in raw]

    block = CMAP_BLOCK.search(src)
    if not block:
        return size, set()

    codepoints = set()
    for start, length, ulist, ctype in CMAP_ENTRY.findall(block.group(1)):
        start = int(start, 0)
        length = int(length, 0)
        if "SPARSE" in ctype:
            for offset in lists.get(ulist, []):
                codepoints.add(start + offset)
        else:
            codepoints.update(range(start, start + length))
    return size, codepoints


def collect_texts(args):
    parts = []
    if args.text:
        parts.append(args.text)
    for path in args.file or []:
        try:
            with open(path, encoding="utf-8") as f:
                parts.append(f.read())
        except OSError as e:
            print("读取文本失败：%s" % e, file=sys.stderr)
    text = "".join(parts)
    # 去掉控制字符，保留可打印与中文
    return {ch for ch in text if ord(ch) >= 32}


def main():
    setup_stdout()
    ap = argparse.ArgumentParser(description="LVGL 字体覆盖检查")
    ap.add_argument("font_dir", help="字体目录，或单个字体 .c 文件")
    ap.add_argument("--text", default="", help="要检查的文本")
    ap.add_argument("--file", action="append", help="从 UTF-8 文本文件读取，可重复")
    ap.add_argument("--size", type=int, action="append",
                    help="只检查指定字号，可重复")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    if not args.text and not args.file:
        print("需要 --text 或 --file 提供要检查的文本。", file=sys.stderr)
        return 2

    if os.path.isdir(args.font_dir):
        paths = sorted(glob.glob(os.path.join(args.font_dir, "lv_font_*.c")))
    else:
        paths = [args.font_dir]

    if not paths:
        print("没有找到字体文件：%s" % args.font_dir, file=sys.stderr)
        return 2

    wanted = collect_texts(args)
    results = []
    missing_any = False

    for path in paths:
        size, codepoints = parse_font(path)
        if size is None and args.size and len(args.size) == 1:
            size = args.size[0]
        if size is None:
            continue
        if args.size and size not in args.size:
            continue
        if not codepoints:
            results.append({
                "file": os.path.basename(path), "size": size,
                "glyphs": 0, "missing": sorted(wanted), "parsed": False,
            })
            missing_any = True
            continue

        missing = sorted(ch for ch in wanted if ord(ch) not in codepoints)
        if missing:
            missing_any = True
        results.append({
            "file": os.path.basename(path),
            "size": size,
            "glyphs": len(codepoints),
            "missing": missing,
            "parsed": True,
        })

    if args.json:
        print(json.dumps({"wanted": len(wanted), "fonts": results},
                         ensure_ascii=False, indent=2))
    else:
        print("待检查字符 %d 个" % len(wanted))
        for r in results:
            if not r["parsed"]:
                print("  %2s 号  %s  无法解析 cmap" % (r["size"], r["file"]))
                continue
            miss = "".join(r["missing"]) if r["missing"] else "（无）"
            print("  %2s 号  %-44s 字符 %4d  缺失: %s"
                  % (r["size"], r["file"], r["glyphs"], miss))

    return 1 if missing_any else 0


if __name__ == "__main__":
    sys.exit(main())
