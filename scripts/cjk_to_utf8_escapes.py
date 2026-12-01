#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 C 源码字符串字面量里的中文转成 UTF-8 字节转义。

LVGL 只接受 UTF-8。源文件是 GBK 时，中文以 GBK 字节编进固件，
运行期会显示成方框。本脚本把双引号字符串里的非 ASCII 字符转成
\\xNN 形式，注释和字符常量保持原样。

中文后面紧跟 ASCII 十六进制数字时，会用 "" 断开转义，避免 C 的
十六进制转义贪婪吞掉后面的字符。例如 "温度1A" 会输出
"\\xE6\\xB8\\xA9\\xE5\\xBA\\xA6""1A"。

只处理普通窄字符串（"..."）。宽字符串 L"..."、u"..."、U"..."
和多行续行字符串请手工处理，脚本不会改动。

用法：
  python cjk_to_utf8_escapes.py user/src/app.c --check
  python cjk_to_utf8_escapes.py user/src/app.c --write
  python cjk_to_utf8_escapes.py user/src/*.c --write --encoding gbk

退出码：0 无需处理或已写入，1 检查模式发现未转义中文，2 参数或文件错误。
"""

import argparse
import glob
import os
import sys


def setup_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def escape_char(ch):
    return "".join("\\x%02X" % b for b in ch.encode("utf-8"))


def convert_line(line, in_block):
    """返回 (新行, 是否仍在块注释, 转换个数, 是否有非 ASCII 字符串)。"""
    out = []
    i = 0
    n = len(line)
    converted = 0
    has_cjk = False

    while i < n:
        if in_block:
            end = line.find("*/", i)
            if end < 0:
                out.append(line[i:])
                return "".join(out), True, converted, has_cjk
            out.append(line[i:end + 2])
            i = end + 2
            in_block = False
            continue

        ch = line[i]
        nxt = line[i + 1] if i + 1 < n else ""

        if ch == "/" and nxt == "/":
            out.append(line[i:])
            break

        if ch == "/" and nxt == "*":
            out.append("/*")
            i += 2
            in_block = True
            continue

        if ch == '"':
            out.append('"')
            i += 1
            while i < n:
                c = line[i]
                if c == "\\":
                    if i + 1 < n:
                        out.append(line[i:i + 2])
                        i += 2
                    else:
                        out.append(c)
                        i += 1
                    continue
                if c == '"':
                    out.append('"')
                    i += 1
                    break
                if ord(c) > 127:
                    out.append(escape_char(c))
                    converted += 1
                    has_cjk = True
                    # C 的 \x 转义会贪婪吃掉后面的十六进制数字。
                    # 用相邻字符串字面量断开，语义不变。
                    if i + 1 < n and line[i + 1] in "0123456789abcdefABCDEF":
                        out.append('""')
                else:
                    out.append(c)
                i += 1
            continue

        if ch == "'":
            out.append(ch)
            i += 1
            while i < n:
                c = line[i]
                out.append(c)
                i += 1
                if c == "\\" and i < n:
                    out.append(line[i])
                    i += 1
                    continue
                if c == "'":
                    break
            continue

        out.append(ch)
        i += 1

    return "".join(out), in_block, converted, has_cjk


def process_file(path, encoding, write):
    """返回 (转换数或 None, 待处理行号, 文件结束时是否仍在块注释)。"""
    try:
        with open(path, encoding=encoding, newline="") as f:
            lines = f.readlines()
    except OSError as e:
        print("读取失败：%s" % e, file=sys.stderr)
        return None, 0, []

    out_lines = []
    in_block = False
    total = 0
    pending = []

    for idx, line in enumerate(lines, 1):
        new_line, in_block, count, has_cjk = convert_line(line, in_block)
        out_lines.append(new_line)
        total += count
        if has_cjk:
            pending.append(idx)

    if write and total:
        try:
            with open(path, "w", encoding=encoding, newline="") as f:
                f.writelines(out_lines)
        except OSError as e:
            print("写入失败：%s" % e, file=sys.stderr)
            return None, total, pending

    return total, pending, in_block


def expand(paths):
    result = []
    for p in paths:
        if any(c in p for c in "*?["):
            result.extend(sorted(glob.glob(p)))
        else:
            result.append(p)
    return result


def main():
    setup_stdout()
    ap = argparse.ArgumentParser(description="C 字符串中文转 UTF-8 字节转义")
    ap.add_argument("files", nargs="+", help="源文件路径，支持通配符")
    ap.add_argument("--check", action="store_true", help="只检查，不修改")
    ap.add_argument("--write", action="store_true", help="原地写入")
    ap.add_argument("--encoding", default="gbk", help="源文件编码，默认 gbk")
    args = ap.parse_args()

    if not args.check and not args.write:
        args.check = True
    if args.check and args.write:
        print("--check 与 --write 不能同时使用。", file=sys.stderr)
        return 2

    files = expand(args.files)
    if not files:
        print("没有匹配到文件。", file=sys.stderr)
        return 2

    pending_total = 0
    converted_total = 0
    failed = False

    for path in files:
        if not os.path.isfile(path):
            print("文件不存在：%s" % path, file=sys.stderr)
            failed = True
            continue

        total, pending, _ = process_file(path, args.encoding, args.write)
        if total is None:
            failed = True
            continue

        converted_total += total
        pending_total += len(pending)
        name = os.path.basename(path)
        if pending:
            if args.write:
                print("%s：转换 %d 处，行 %s"
                      % (name, total, ",".join(map(str, pending[:20]))))
            else:
                print("%s：%d 行含未转义中文，行 %s"
                      % (name, len(pending), ",".join(map(str, pending[:20]))))
        elif total:
            print("%s：转换 %d 处" % (name, total))

    if failed:
        return 2
    if args.check and pending_total:
        print("共 %d 行需要处理。" % pending_total)
        return 1
    if args.write:
        print("共转换 %d 处。" % converted_total)
    else:
        print("没有未转义的中文字符串。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
