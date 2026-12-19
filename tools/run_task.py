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


def ensure_watch():
    """每天第一次入库前自动跑一次论文观察池；失败只提示，不阻断流程。"""
    import datetime, os.path
    today = datetime.date.today().strftime("%Y%m%d")
    pool = os.path.join(ROOT, "data", "watch", f"{today}_papers.json")
    if os.path.exists(pool):
        return
    print("\n▶ 论文观察池（当日首次）")
    r = subprocess.run([PY, "tools/paper_watch.py"], cwd=ROOT)
    if r.returncode != 0:
        print("⚠ 论文观察池抓取失败，已跳过（不影响出稿）")


def ensure_aihot():
    """每天第一次入库前跑一次 AIHOT 雷达（影子模式，只落 data/watch/aihot/）；失败只提示。"""
    import datetime
    today = datetime.date.today().strftime("%Y%m%d")
    out = os.path.join(ROOT, "data", "watch", "aihot", f"{today}_candidates.json")
    if os.path.exists(out):
        return
    print("\n▶ AIHOT 雷达（当日首次，影子模式）")
    r = subprocess.run([PY, "tools/aihot_pull.py"], cwd=ROOT)
    if r.returncode != 0:
        print("⚠ AIHOT 雷达失败，已跳过（不影响出稿）")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True, help="任务产出的 JSON（数组或 {cards:[]}）")
    ap.add_argument("--task", required=True, help="任务名，写进 table 的 task 字段")
    ap.add_argument("--skip-audio", action="store_true", help="跳过音频生成（调试用）")
    a = ap.parse_args()

    ensure_watch()
    ensure_aihot()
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