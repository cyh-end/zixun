#!/usr/bin/env python3
"""只留最近 7 天：裁 records.jsonl，删对应音频。

口径（2026-12-10 确认）：资讯与音频都只保留最近 7 天，超期硬删，不做归档。
唯一例外是 data/indicators.json（指标基线），本脚本不碰。
"""
import json, os, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORDS = os.path.join(ROOT, "data", "records.jsonl")
AUDIO = os.path.join(ROOT, "audio")
WINDOW_DAYS = 7


def main():
    rows = []
    with open(RECORDS, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    if not rows:
        print("表是空的，跳过裁剪")
        return

    # 保留窗口按「入库日期」算（created 前 10 位），与 build.py 同口径
    base = max((r.get("created") or "")[:10] or r["date"] for r in rows)
    def pdate(r):
        return (r.get("created") or "")[:10] or r["date"]
    base_d = datetime.date.fromisoformat(base)
    kept, dropped = [], []
    for r in rows:
        delta = (base_d - datetime.date.fromisoformat(pdate(r))).days
        (kept if delta < WINDOW_DAYS else dropped).append(r)

    # 音频：只留被保留条目的 mp3
    removed_audio = []
    keep_ids = {r["id"] for r in kept}
    if os.path.isdir(AUDIO):
        for name in os.listdir(AUDIO):
            if not name.endswith(".mp3"):
                continue
            rid = name[:-4]
            if rid not in keep_ids:
                os.remove(os.path.join(AUDIO, name))
                removed_audio.append(name)

    if dropped:
        with open(RECORDS, "w", encoding="utf-8") as f:
            for r in kept:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"裁剪：删 {len(dropped)} 条（保留 {len(kept)} 条，基准 {base}）；"
          f"删音频 {len(removed_audio)} 个")


if __name__ == "__main__":
    main()
