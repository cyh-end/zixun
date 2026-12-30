#!/usr/bin/env python3
"""观点线扫描名单：给出当天该扫谁、该用什么检索式，并记录谁被写成稿。

用法：
  python3 tools/watchlist.py list                     # 看全名单
  python3 tools/watchlist.py due                      # 今天该扫的名单 + 检索式（A 全扫，B 单双日轮扫）
  python3 tools/watchlist.py hit --name 孙正义 --id 20261230-12   # 记录一次成稿
  python3 tools/watchlist.py add --name 某某 --org 某机构 --tier C  # 引用链补充的新名字
"""
import argparse, json, os, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WL = os.path.join(ROOT, "data", "watchlist.json")

def load():
    with open(WL, encoding="utf-8") as f:
        return json.load(f)

def save(d):
    d["updated"] = datetime.date.today().isoformat()
    with open(WL, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)

def due(today=None):
    d = load()
    today = today or datetime.date.today()
    odd = today.isocalendar()[1] % 2 == 1
    out = []
    for p in d["people"]:
        t = p.get("tier", "C")
        if t == "A" or (t == "B" and odd) :
            out.append(p)
    return out

def cmd_due(args):
    today = datetime.date.today()
    print(f"# {today} 观点线扫描名单（A 全扫 / B 单双日 / C 只在引用链触发）")
    for p in due(today):
        q = f'{p["name"]} {p["org"]} 观点 访谈'.strip()
        print(f'- [{p["tier"]}] {p["name"]}（{p["org"]}）　检索式：{q}')
    print(f"\n共 {len(due(today))} 人。每人最多取 1 条；同一人 7 天内不重复；"
          f"旧说法只回溯 8–30 天，超过 30 天不引用。")

def cmd_list(args):
    d = load()
    for p in d["people"]:
        print(f'{p["tier"]}\t{p["name"]}\t{p["org"]}\t{p.get("last_hit") or "—"}\t{p.get("hit_count",0)}')
    print(f'共 {len(d["people"])} 人')

def cmd_hit(args):
    d = load()
    for p in d["people"]:
        if p["name"] == args.name:
            p["last_hit"] = datetime.date.today().isoformat()
            p["hit_count"] = p.get("hit_count", 0) + 1
            save(d)
            print(f'记录：{p["name"]} 第 {p["hit_count"]} 次成稿（{args.id}）')
            return
    print(f'名单里没有 {args.name}，先 add 再加 hit', file=sys.stderr)
    sys.exit(1)

def cmd_add(args):
    d = load()
    if any(p["name"] == args.name for p in d["people"]):
        print("已在名单里"); return
    d["people"].append({"name": args.name, "org": args.org or "", "lang": args.lang or "zh",
                        "tier": args.tier or "C", "channel": "", "last_hit": "", "hit_count": 0})
    save(d)
    print(f'加入候选：{args.name}')

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("due")
    sub.add_parser("list")
    h = sub.add_parser("hit"); h.add_argument("--name", required=True); h.add_argument("--id", default="")
    a = sub.add_parser("add"); a.add_argument("--name", required=True)
    a.add_argument("--org", default=""); a.add_argument("--tier", default="C"); a.add_argument("--lang", default="zh")
    args = ap.parse_args()
    {"due": cmd_due, "list": cmd_list, "hit": cmd_hit, "add": cmd_add}[args.cmd](args)

if __name__ == "__main__":
    main()
