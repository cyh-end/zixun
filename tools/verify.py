#!/usr/bin/env python3
"""资讯站跑完自检。

用途：每天任务跑完后自动验一遍，坏了当场红，不用等人打开手机发现页面是空的。
跑法：python3 tools/verify.py            —— 全量检查
      python3 tools/verify.py --quiet    —— 只报失败（给定时任务用）
退出码：0 全部通过 / 1 有失败项
"""

import json
import os
import sys
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUIET = "--quiet" in sys.argv

ok, bad = [], []


def check(name, cond, detail=""):
    (ok if cond else bad).append((name, detail))


def read_json(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


# 1. records.jsonl 能逐行解析
records, broken = [], []
path = os.path.join(ROOT, "data/records.jsonl")
with open(path, encoding="utf-8") as f:
    for i, line in enumerate(f, 1):
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except Exception as e:
            broken.append(f"第 {i} 行: {e}")
check("records.jsonl 逐行可解析", not broken, "; ".join(broken[:3]))

# 2. 必填字段齐全
need = {"id", "date", "domain", "title", "body"}
missing = [r.get("id", "?") for r in records if not need.issubset(r)]
check("每条记录字段齐全", not missing, f"缺字段: {missing[:3]}")

# 3. id 不重复（幂等验证）
ids = [r.get("id") for r in records]
dup = {i for i in ids if ids.count(i) > 1}
check("id 无重复", not dup, f"重复: {sorted(dup)[:3]}")

# 4. 其他数据文件能解析
for rel in ("data/brief.json", "data/indicators.json"):
    try:
        read_json(rel)
        check(f"{rel} 可解析", True)
    except Exception as e:
        check(f"{rel} 可解析", False, str(e))

# 5. 有音频的记录，本地 mp3 副本是否在
#    本机是部分检出（audio/ 被 sparse-checkout 排除，音频只在远端与线上），此时跳过
audio_dir = os.path.join(ROOT, "audio")
if os.path.isdir(audio_dir) and any(f.endswith(".mp3") for f in os.listdir(audio_dir)):
    miss_audio = [
        r.get("id")
        for r in records
        if r.get("audio") and not os.path.exists(os.path.join(audio_dir, f"{r['id']}.mp3"))
    ]
    check("音频本地副本齐全", not miss_audio, f"缺音频: {miss_audio[:3]}")
else:
    ok.append(("音频本地副本齐全", "跳过：本机为部分检出，音频不在本地"))

# 6. index.html 存在，且不比数据旧（说明跑过 build）
idx = os.path.join(ROOT, "index.html")
if os.path.exists(idx):
    newer = os.path.getmtime(idx) >= os.path.getmtime(path) - 5
    check("index.html 已按最新数据重建", newer,
          f"index.html {datetime.fromtimestamp(os.path.getmtime(idx)):%m-%d %H:%M} "
          f"早于 records {datetime.fromtimestamp(os.path.getmtime(path)):%m-%d %H:%M}")
else:
    check("index.html 存在", False)

# 7. 今天有更新（抓取是否真的跑了）
today = date.today().isoformat()
latest = max((r.get("date", "") for r in records), default="")
check("今天已有新记录", latest >= today,
      f"最新日期 {latest}；若日报跑在云电脑，本机需先 git pull 再自检")

# 输出
if not QUIET:
    for n, d in ok:
        print(f"  ✓ {n}" + (f"  ({d})" if d else ""))
for n, d in bad:
    print(f"  ✗ {n}" + (f"  → {d}" if d else ""))

total = len(ok) + len(bad)
print(f"\n自检 {total - len(bad)}/{total} 通过，记录 {len(records)} 条，最新 {latest or '无'}")
sys.exit(1 if bad else 0)
