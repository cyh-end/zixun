#!/usr/bin/env python3
"""一个任务跑完的完整链路：落表 → 补音频 → 重建页面。

用法：
  python3 tools/run_task.py --file /tmp/new.json --task A_互联网软件
  python3 tools/run_task.py --file /tmp/new.json --task A_互联网软件 --skip-audio

单独补音频 / 单独建页面：
  python3 tools/make_audio.py --prefix 20261211
  python3 tools/build.py

失败处理：任一步非 0 退出即停，不静默降级（见 ~/.ai-rules/rules/任务失败重试规则.md）。
"""
import argparse, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def run(desc, cmd):
    print(f"\n▶ {desc}")
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        raise SystemExit(f"✗ {desc} 失败（exit {r.returncode}）")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True, help="任务产出的 JSON（数组或 {cards:[]}）")
    ap.add_argument("--task", required=True, help="任务名，写进 table 的 task 字段")
    ap.add_argument("--skip-audio", action="store_true", help="跳过音频生成（调试用）")
    a = ap.parse_args()

    if not os.path.exists(a.file):
        raise SystemExit(f"✗ 找不到 {a.file}")

    run("落表", [PY, "tools/store.py", "add", "--file", a.file, "--task", a.task])
    if not a.skip_audio:
        run("生成音频（只补缺的）", [PY, "tools/make_audio.py"])
    run("裁掉 7 天外的资讯与音频", [PY, "tools/prune.py"])
    run("刷新产品热度与排名", [PY, "tools/rank.py"])
    run("重建页面", [PY, "tools/build.py"])
    run("表内统计", [PY, "tools/store.py", "stats"])
    print("\n✓ 完成。音频地址需上传后回写 audio 字段再 build 一次（云主机部署后自动处理）。")


if __name__ == "__main__":
    main()