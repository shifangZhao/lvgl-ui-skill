#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""显示带宽与缓冲预算。

回答三个问题：
  1. 整帧传输要多久，理论帧率上限是多少
  2. 分块刷新一块要多久
  3. 双缓冲占多少 RAM

用法：
  python ui_budget.py --width 240 --height 320 --spi 21000000 --lines 20
  python ui_budget.py --width 320 --height 480 --bpp 16 --spi 40000000 --json

数值为理论值，不含命令开销、DMA 启动、渲染时间。
"""

import argparse
import json
import sys


def setup_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def fmt_time(seconds):
    if seconds < 1e-3:
        return "%.1f us" % (seconds * 1e6)
    return "%.2f ms" % (seconds * 1e3)


def main():
    setup_stdout()
    ap = argparse.ArgumentParser(description="显示带宽与缓冲预算")
    ap.add_argument("--width", type=int, default=240, help="屏幕宽，默认 240（示例值）")
    ap.add_argument("--height", type=int, default=320, help="屏幕高，默认 320（示例值）")
    ap.add_argument("--bpp", type=int, default=16, help="每像素位数，RGB565 为 16")
    ap.add_argument("--spi", type=int, default=21000000,
                    help="SPI 时钟，单位 Hz，默认 21MHz（示例值）")
    ap.add_argument("--lines", type=int, default=20, help="每块行数，默认 20（经验值）")
    ap.add_argument("--buffers", type=int, default=2, help="缓冲数量，1 或 2")
    ap.add_argument("--overhead", type=float, default=0.15,
                    help="命令与启动开销系数，默认 0.15")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.width <= 0 or args.height <= 0 or args.spi <= 0:
        print("width/height/spi 必须为正数。", file=sys.stderr)
        return 2
    if args.lines <= 0 or args.lines > args.height:
        print("lines 必须在 1 到 height 之间。", file=sys.stderr)
        return 2
    if args.buffers not in (1, 2):
        print("buffers 只能是 1 或 2。", file=sys.stderr)
        return 2

    bytes_per_px = args.bpp / 8.0
    frame_bytes = args.width * args.height * bytes_per_px
    frame_time = frame_bytes * 8.0 / args.spi
    real_frame = frame_time * (1 + args.overhead)
    fps_theory = 1.0 / frame_time if frame_time else 0
    fps = 1.0 / real_frame if real_frame else 0

    chunk_bytes = args.width * args.lines * bytes_per_px
    chunk_time = chunk_bytes * 8.0 / args.spi
    real_chunk = chunk_time * (1 + args.overhead)
    chunk_count = (args.height + args.lines - 1) // args.lines
    chunk_fps = 1.0 / real_chunk if real_chunk else 0

    buf_ram = chunk_bytes * args.buffers
    full_buf_ram = frame_bytes * args.buffers

    result = {
        "width": args.width,
        "height": args.height,
        "bpp": args.bpp,
        "spi_hz": args.spi,
        "frame_bytes": int(frame_bytes),
        "frame_time_ms": round(frame_time * 1e3, 2),
        "real_frame_ms": round(real_frame * 1e3, 2),
        "fps_limit": round(fps, 1),
        "fps_theory_limit": round(fps_theory, 1),
        "chunk_lines": args.lines,
        "chunk_bytes": int(chunk_bytes),
        "chunk_time_ms": round(chunk_time * 1e3, 2),
        "real_chunk_ms": round(real_chunk * 1e3, 2),
        "chunk_count": chunk_count,
        "chunk_transfer_fps_limit": round(chunk_fps, 1),
        "buffer_ram_bytes": int(buf_ram),
        "full_buffer_ram_bytes": int(full_buf_ram),
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("分辨率      %d x %d  %d bpp" % (args.width, args.height, args.bpp))
        print("SPI 时钟    %.2f MHz" % (args.spi / 1e6))
        print("整帧        %d B  %s  理论上限 %.1f fps"
              % (frame_bytes, fmt_time(frame_time), fps_theory))
        print("计入开销    %s  实际上限 %.1f fps"
              % (fmt_time(real_frame), fps))
        print("分块        %d 行  %d B  %s  仅传输上限 %.1f 块/秒（不等于整屏 fps）"
              % (args.lines, chunk_bytes, fmt_time(chunk_time), chunk_fps))
        print("分块数量    %d" % chunk_count)
        print("缓冲 RAM    %d B（%d 块 x %d 行）"
              % (buf_ram, args.buffers, args.lines))
        print("全屏缓冲    %d B（参考，不建议）" % full_buf_ram)

        if fps < 20:
            print("提示：整帧上限低于 20 fps，不要使用全屏位移动画。")
        if real_chunk > 0.012:
            print("提示：单块耗时超过 12ms，考虑减小行数或提高 SPI。")
        if buf_ram > 64 * 1024:
            print("提示：缓冲超过 64KB，确认 RAM 预算。")

    return 0


if __name__ == "__main__":
    sys.exit(main())
