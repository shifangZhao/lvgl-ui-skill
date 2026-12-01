#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GUI Guider 工程布局自检。

检查四类问题：
  1. 文本溢出：估算文本宽度超过控件可用宽度
  2. 行高不足：控件高度小于 字号 x 1.32
  3. 同级重叠：同一父节点下的子控件矩形相交
  4. 越界：控件超出安全区

可选第五类：
  --check-touch 时，检查可点控件的点击热区是否小于 40×40。
  热区 = 视觉尺寸 + 2 × ext_click_pad（节点或 MAIN 样式里的字段）。

跳过名单（内置前缀 + --skip）内的控件不参与以上检查，
用于遮罩、装饰线和注册字库用的隐藏标签。

坐标算法：
  子控件坐标相对父对象的内容区。内容区原点 = 父对象原点 +
  border_width + padding。样式里支持 pad_left/padding_left 和 pad_all。
  不处理 flex/grid 的运行时结果，只检查静态 left/top。

用法：
  python audit_layout.py project.guiguider
  python audit_layout.py project.guiguider --safe 10,40,230,300
  python audit_layout.py project.guiguider --width 240 --height 320
  python audit_layout.py project.guiguider --json
  python audit_layout.py project.guiguider --skip mask,bg,hot_1
  python audit_layout.py project.guiguider --check-touch

越界检查：给了 --safe 按安全区检查；没给 --safe 时，若能从工程设置或
--width/--height 得到屏幕尺寸，则按屏幕边界 (0,0,w,h) 检查；都没有则跳过。

退出码：0 无问题，1 有问题，2 参数或文件错误。
"""

import argparse
import json
import re
import sys

# 文本宽度估算系数（单位：em）
CJK_ADV = 1.00
SPACE_ADV = 0.30
PUNCT_ADV = 0.28
DIGIT_ADV_NUM = 0.60
DIGIT_ADV_CJK = 0.50
LATIN_ADV = 0.52
LINE_HEIGHT = 1.32
DEFAULT_TEXT_PAD = 8
DEFAULT_MIN_TARGET = 40

TOUCH_TYPES = {
    "btn", "button", "slider", "switch", "roller", "dropdown",
    "textarea", "arc", "checkbox",
}

DEFAULT_SKIP = (
    "hint_cn", "hint_", "lvl_keys", "mask", "scrim", "bg", "skip",
    "hot", "ov", "overlay", "dot_", "line_",
)


def setup_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def is_cjk(ch):
    o = ord(ch)
    return (0x2E80 <= o <= 0x9FFF or 0x3000 <= o <= 0x303F
            or 0xF900 <= o <= 0xFAFF or 0xFF00 <= o <= 0xFFEF)


def text_width(text, size, family):
    """按字符类别累加宽度。"""
    width = 0.0
    for ch in text:
        if is_cjk(ch):
            width += size * CJK_ADV
        elif ch == " ":
            width += size * SPACE_ADV
        elif ch in ".,:;|'!()[]":
            width += size * PUNCT_ADV
        elif ch.isdigit():
            width += size * (DIGIT_ADV_NUM if "montserrat" in family.lower()
                             else DIGIT_ADV_CJK)
        else:
            width += size * LATIN_ADV
    return width


def as_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def style_get_int(st, keys, default=None):
    for key in keys:
        if key in st and st[key] is not None:
            return as_int(st[key], 0)
    return default


def content_origin(node, x, y):
    """父对象内容区原点：加边框和内边距。"""
    st = style_of(node)
    border = max(0, as_int(st.get("border_width"), 0))
    pad_all = style_get_int(st, ("pad_all", "padding_all"), 0)
    pl = style_get_int(st, ("pad_left", "padding_left"), pad_all)
    pt = style_get_int(st, ("pad_top", "padding_top"), pad_all)
    return x + border + max(0, pl), y + border + max(0, pt)


def text_padding(node, fallback):
    st = style_of(node)
    pl = style_get_int(st, ("pad_left", "padding_left"), 0)
    pr = style_get_int(st, ("pad_right", "padding_right"), 0)
    return max(fallback, pl + pr)


def node_rect(node, ox, oy):
    x = ox + as_int(node.get("left"))
    y = oy + as_int(node.get("top"))
    w = as_int(node.get("width"))
    h = as_int(node.get("height"))
    return x, y, w, h


def is_hidden(node):
    if node.get("visible") is False:
        return True
    flags = node.get("flag") or []
    return "LV_OBJ_FLAG_HIDDEN" in flags


def style_of(node, part="LV_PART_MAIN"):
    for st in node.get("style") or []:
        if st.get("part") == part and not st.get("disable"):
            return st
    return {}


def font_of(node):
    st = style_of(node)
    raw = st.get("font", 12)
    if isinstance(raw, str):
        m = re.search(r"(\d+)\s*$", raw)
        size = int(m.group(1)) if m else as_int(raw, 12)
    else:
        size = as_int(raw, 12)
    family = st.get("font_family") or ""
    return size, family


def make_skipper(extra):
    """按内置前缀和 --skip 名单生成跳过判断。"""
    exact = {s.strip() for s in extra if s.strip()}
    patterns = [re.compile("^" + re.escape(p)) for p in DEFAULT_SKIP]

    def skip(node):
        name = node.get("name") or ""
        if name in exact:
            return True
        if re.match(r"^g\d+$", name):
            return True
        return any(p.search(name) for p in patterns)

    return skip


def walk(node, ox, oy, screen, issues, stats, skip, safe, bounds,
         check_overlap, text_pad, check_touch, min_target):
    """递归遍历节点树，问题追加到 issues，计数写入 stats。"""
    if is_hidden(node):
        return

    x, y, w, h = node_rect(node, ox, oy)
    ntype = node.get("type") or ""
    name = node.get("name") or "?"

    if ntype not in ("scr", "cont", "obj", "list", "tab", "tile"):
        stats["widgets"] += 1

    text = node.get("text") or ""
    if text and ntype in ("label", "btn") and not skip(node):
        stats["labels"] += 1
        st = style_of(node)
        size, family = font_of(node)
        clean = re.sub(r"LV_SYMBOL_[A-Z_0-9]+", "@", text)
        letter_space = as_int(st.get("letter_space"), 0)
        lines = clean.split("\n") or [""]
        need = max(text_width(line, size, family)
                   + max(0, len(line) - 1) * letter_space
                   for line in lines)
        avail = w - text_padding(node, text_pad)
        if need > avail:
            issues.append({
                "screen": screen, "kind": "text_overflow", "node": name,
                "detail": "需要 %.0fpx，可用 %dpx，文本「%s」" % (need, avail, text),
            })
        if h < size * LINE_HEIGHT:
            issues.append({
                "screen": screen, "kind": "line_height", "node": name,
                "detail": "高度 %dpx，至少需要 %.0fpx（%d 号字）"
                          % (h, size * LINE_HEIGHT, size),
            })

    if ntype not in ("scr",) and not skip(node):
        limit = safe if safe else bounds
        if limit:
            x0, y0, x1, y1 = limit
            if x < x0 or y < y0 or x + w > x1 or y + h > y1:
                kind = "out_of_bounds"
                label = "安全区" if safe else "屏幕"
                issues.append({
                    "screen": screen, "kind": kind, "node": name,
                    "detail": "矩形 (%d,%d,%dx%d) 超出%s (%d,%d,%d,%d)"
                              % (x, y, w, h, label, x0, y0, x1, y1),
                })

    if check_touch and ntype in TOUCH_TYPES and not skip(node):
        st = style_of(node)
        ext = as_int(node.get("ext_click_pad"), 0)
        if ext == 0:
            ext = as_int(st.get("ext_click_pad"), 0)
        hot_w = w + 2 * ext
        hot_h = h + 2 * ext
        if hot_w < min_target or hot_h < min_target:
            issues.append({
                "screen": screen, "kind": "touch_target", "node": name,
                "detail": "视觉 %dx%d，热区 %dx%d，要求至少 %dx%d"
                          % (w, h, hot_w, hot_h, min_target, min_target),
            })

    kids = []
    for key in ("list", "child"):
        kids.extend(node.get(key) or [])

    cx, cy = content_origin(node, x, y)
    for child in kids:
        walk(child, cx, cy, screen, issues, stats, skip, safe, bounds,
             check_overlap, text_pad, check_touch, min_target)

    if check_overlap:
        for i in range(len(kids)):
            a = kids[i]
            if is_hidden(a) or skip(a):
                continue
            ax, ay, aw, ah = node_rect(a, cx, cy)
            for j in range(i + 1, len(kids)):
                b = kids[j]
                if is_hidden(b) or skip(b):
                    continue
                bx, by, bw, bh = node_rect(b, cx, cy)
                if ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
                    issues.append({
                        "screen": screen, "kind": "overlap",
                        "node": "%s / %s" % (a.get("name"), b.get("name")),
                        "detail": "(%d,%d,%dx%d) 与 (%d,%d,%dx%d)"
                                  % (ax, ay, aw, ah, bx, by, bw, bh),
                    })


def parse_safe(value):
    if not value:
        return None
    parts = [p.strip() for p in value.split(",")]
    if len(parts) != 4:
        raise ValueError("--safe 需要四个数字：x0,y0,x1,y1")
    return tuple(int(p) for p in parts)


def main():
    setup_stdout()
    ap = argparse.ArgumentParser(description="GUI Guider 工程布局自检")
    ap.add_argument("file", help=".guiguider 文件路径")
    ap.add_argument("--width", type=int, default=0,
                    help="屏幕宽度，默认取工程设置；给定时按屏幕边界检查越界")
    ap.add_argument("--height", type=int, default=0,
                    help="屏幕高度，默认取工程设置；给定时按屏幕边界检查越界")
    ap.add_argument("--safe", help="安全区 x0,y0,x1,y1；不填时按屏幕边界检查越界")
    ap.add_argument("--skip", default="", help="额外跳过的控件名，逗号分隔")
    ap.add_argument("--no-overlap", action="store_true", help="跳过重叠检查")
    ap.add_argument("--text-pad", type=int, default=DEFAULT_TEXT_PAD,
                    help="文本左右安全边距，默认 8px；标签自身 padding 更大时取较大值")
    ap.add_argument("--check-touch", action="store_true",
                    help="检查可点控件热区（视觉尺寸 + ext_click_pad）是否达标")
    ap.add_argument("--min-target", type=int, default=DEFAULT_MIN_TARGET,
                    help="点击热区最小边长，默认 40")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    if args.text_pad < 0 or args.min_target <= 0:
        print("--text-pad 不能为负，--min-target 必须为正。", file=sys.stderr)
        return 2

    try:
        with open(args.file, encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        print("读取失败：%s" % e, file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print("JSON 解析失败：%s" % e, file=sys.stderr)
        return 2

    screens = data.get("FrontJson") or []
    if not screens:
        print("FrontJson 为空，确认文件是否为 GUI Guider 工程。", file=sys.stderr)
        return 2

    # 屏幕尺寸：命令行优先，其次工程设置
    width = args.width
    height = args.height
    res = (data.get("projectSettings") or {}).get("resolution") or {}
    if width <= 0:
        width = as_int(res.get("width"))
    if height <= 0:
        height = as_int(res.get("height"))
    bounds = (0, 0, width, height) if width > 0 and height > 0 else None

    try:
        safe = parse_safe(args.safe)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2

    skip = make_skipper(args.skip.split(",") if args.skip else [])
    issues = []
    stats = {"widgets": 0, "labels": 0}

    for scr in screens:
        name = scr.get("name") or "?"
        walk(scr, 0, 0, name, issues, stats, skip, safe, bounds,
             not args.no_overlap, args.text_pad, args.check_touch,
             args.min_target)

    if args.json:
        print(json.dumps({
            "file": args.file,
            "screens": len(screens),
            "labels": stats["labels"],
            "widgets": stats["widgets"],
            "check_touch": args.check_touch,
            "issues": issues,
        }, ensure_ascii=False, indent=2))
    else:
        print("屏幕 %d  文本框 %d  控件 %d  问题 %d"
              % (len(screens), stats["labels"], stats["widgets"], len(issues)))
        for item in issues:
            print("  [%s] %s/%s  %s"
                  % (item["kind"], item["screen"], item["node"], item["detail"]))

    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
