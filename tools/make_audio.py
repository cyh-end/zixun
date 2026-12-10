#!/usr/bin/env python3
"""按表里的记录生成语音：一条资讯一个 mp3，内容 = 标题 + 正文各段。

用法：
  python3 tools/make_audio.py                  # 只补缺的（默认）
  python3 tools/make_audio.py --id 20261211-01 # 指定一条
  python3 tools/make_audio.py --prefix 20261211  # 指定某天
  python3 tools/make_audio.py --all            # 全部重生成

音色：VOICE 环境变量，默认 zh-CN-YunxiNeural（云希）；语速 RATE，默认 +6%。
不读分类、日期、来源、导语、标签——见 01_规则/01_数据与字段.md §6。
"""
import asyncio, json, os, sys, argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORDS = os.path.join(ROOT, "data", "records.jsonl")
OUT = os.path.join(ROOT, "audio")

VOICE = os.environ.get("VOICE", "zh-CN-YunxiNeural")
RATE = os.environ.get("RATE", "+6%")


def load():
    rows = []
    with open(RECORDS, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def script_of(rec):
    parts = [rec["title"] + "。"] + [p.rstrip("。") + "。" for p in rec["body"]]
    return "\n".join(parts)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id")
    ap.add_argument("--prefix")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    import edge_tts

    os.makedirs(OUT, exist_ok=True)
    rows = load()
    if a.id:
        rows = [r for r in rows if r["id"] == a.id]
    elif a.prefix:
        rows = [r for r in rows if r["id"].startswith(a.prefix)]
    elif not a.all:
        rows = [r for r in rows if not os.path.exists(os.path.join(OUT, r["id"] + ".mp3"))]

    if not rows:
        print("没有需要生成的音频")
        return

    for rec in rows:
        path = os.path.join(OUT, rec["id"] + ".mp3")
        await edge_tts.Communicate(script_of(rec), VOICE, rate=RATE).save(path)
        print(f'{rec["id"]}  {os.path.getsize(path)/1024:.0f} KB  {rec["title"][:20]}')


if __name__ == "__main__":
    asyncio.run(main())