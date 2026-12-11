#!/usr/bin/env python3
"""从「一张表」生成页面：records.jsonl（全部）+ brief.json（今天的摘要）→ index.html

页面只渲染最近 7 天，更早的留在表里不动。
"""
import json, os, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, "src", "index.template.html")
RECORDS = os.path.join(ROOT, "data", "records.jsonl")
BRIEF = os.path.join(ROOT, "data", "brief.json")
IND = os.path.join(ROOT, "data", "indicators.json")
QUES = os.path.join(ROOT, "data", "questions.json")
OUTP = os.path.join(ROOT, "index.html")
WINDOW_DAYS = 7


def load_records():
    rows = []
    with open(RECORDS, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main():
    rows = load_records()
    if not rows:
        raise SystemExit("records.jsonl 是空的")

    # 「更新日期」= 入库那天的日期（created 的前 10 位），事件日期 date 保留在卡片里
    for r in rows:
        r["pdate"] = (r.get("created") or "")[:10] or r["date"]

    # 最新更新日期在前；同一天内按当天编排顺序（id 升序）
    rows.sort(key=lambda r: r["id"])
    rows.sort(key=lambda r: r["pdate"], reverse=True)
    base = datetime.date.fromisoformat(rows[0]["pdate"])
    kept = [r for r in rows
            if (base - datetime.date.fromisoformat(r["pdate"])).days < WINDOW_DAYS]

    brief = json.load(open(BRIEF, encoding="utf-8"))
    ind = json.load(open(IND, encoding="utf-8")) if os.path.exists(IND) else {"indicators": []}
    qs = json.load(open(QUES, encoding="utf-8")) if os.path.exists(QUES) else {}
    data = {
        "updated": brief.get("updated", ""),
        "transition": brief.get("transition", ""),
        "brief": {"lede": brief.get("lede", ""), "points": brief.get("points", [])},
        "cards": kept,
        "indicators": ind.get("indicators", []),
        "indUpdated": ind.get("updated", ""),
        "questions": qs,
    }

    tpl = open(TPL, encoding="utf-8").read()
    if "/*__DATA__*/ null" not in tpl:
        raise SystemExit("模板里找不到 /*__DATA__*/ null 占位")
    html = tpl.replace("/*__DATA__*/ null", json.dumps(data, ensure_ascii=False), 1)
    open(OUTP, "w", encoding="utf-8").write(html)

    print(f"表内 {len(rows)} 条，进页面 {len(kept)} 条（近 {WINDOW_DAYS} 天）· "
          f"{os.path.getsize(OUTP)/1024:.0f} KB")


if __name__ == "__main__":
    main()