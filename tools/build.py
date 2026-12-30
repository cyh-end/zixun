#!/usr/bin/env python3
"""一次拼装出唯一的 index.html：外壳（资讯 + 情报两个模块）+ 数据内联。

源文件：
  src/shell.template.html   外壳（含两个数据注入点与三个 RADAR 占位）
  src/radar/radar.css       情报模块样式
  src/radar/radar.html      情报模块结构
  src/radar/radar.js        情报模块逻辑
  modules/radar/data/intel.json   情报数据
  data/records.jsonl        资讯表
  data/brief.json / indicators.json / questions.json   资讯摘要等
"""
import json, os, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELL = os.path.join(ROOT, "src", "shell.template.html")
RCSS = os.path.join(ROOT, "src", "radar", "radar.css")
RHTML = os.path.join(ROOT, "src", "radar", "radar.html")
RJS = os.path.join(ROOT, "src", "radar", "radar.js")
INTEL = os.path.join(ROOT, "modules", "radar", "data", "intel.json")
RECORDS = os.path.join(ROOT, "data", "records.jsonl")
BRIEF = os.path.join(ROOT, "data", "brief.json")
IND = os.path.join(ROOT, "data", "indicators.json")
QUES = os.path.join(ROOT, "data", "questions.json")
NOTEBOOK = os.path.join(ROOT, "data", "notebook.json")
HARDWARE = os.path.join(ROOT, "data", "hardware.json")
OUTP = os.path.join(ROOT, "index.html")
WINDOW_DAYS = 3


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def load_records():
    rows = []
    for line in read(RECORDS).splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def news_data():
    rows = load_records()
    if not rows:
        raise SystemExit("records.jsonl 是空的")
    for r in rows:
        r["pdate"] = (r.get("created") or "")[:10] or r["date"]
    rows.sort(key=lambda r: r["id"])
    rows.sort(key=lambda r: r["pdate"], reverse=True)
    base = datetime.date.fromisoformat(rows[0]["pdate"])
    kept = [r for r in rows
            if (base - datetime.date.fromisoformat(r["pdate"])).days < WINDOW_DAYS]
    brief = json.loads(read(BRIEF))
    ind = json.loads(read(IND)) if os.path.exists(IND) else {"indicators": []}
    qs = json.loads(read(QUES)) if os.path.exists(QUES) else {}
    nb = json.loads(read(NOTEBOOK)) if os.path.exists(NOTEBOOK) else []
    for e in nb:
        kept.append({
            "id": "nb-" + e["no"],
            "domain": "认知拓展",
            "title": e["title"],
            "stand": e.get("brief", ""),
            "body": e.get("body") or [e.get("brief", "")],
            "url": e["url"],
            "source": "第 %s 期" % e["no"],
            "tags": ["认知拓展", "信息经济学" if e["no"]=="01" else "长文"],
            "date": e["date"],
            "pdate": e["date"],
            "pin": True,
        })
    return {
        "updated": brief.get("updated", ""),
        "transition": brief.get("transition", ""),
        "brief": {"lede": brief.get("lede", ""), "points": brief.get("points", [])},
        "cards": kept,
        "indicators": ind.get("indicators", []),
        "hardware": (json.loads(read(HARDWARE)) if os.path.exists(HARDWARE) else {"items": []}),
        "indUpdated": ind.get("updated", ""),
        "questions": qs,
    }, len(rows), len(kept)


def intel_data():
    d = json.loads(read(INTEL))
    d["products"] = list(d.get("products", [])) + list(d.get("newProducts", []))
    d.pop("newProducts", None)
    return d


def main():
    nd, n_all, n_keep = news_data()
    idl = intel_data()

    html = read(SHELL)
    html = html.replace("/*__RADAR_CSS__*/", read(RCSS), 1)
    html = html.replace("/*__RADAR_HTML__*/", read(RHTML), 1)
    html = html.replace("/*__RADAR_JS__*/", read(RJS), 1)
    html = html.replace("/*__DATA__*/ null", json.dumps(nd, ensure_ascii=False), 1)
    for ph in ("/*__INTEL__*/ null", "/*INTEL__*/ null"):
        if ph in html:
            html = html.replace(ph, json.dumps(idl, ensure_ascii=False), 1)
            break
    else:
        raise SystemExit("外壳里找不到 INTEL 占位")

    for name, key in (("CSS", "__RADAR_CSS__"), ("HTML", "__RADAR_HTML__"),
                      ("JS", "__RADAR_JS__"), ("资讯数据", "/*__DATA__*/ null"),
                      ("情报数据", "INTEL__*/ null")):
        if key in html:
            raise SystemExit(f"占位 {name} 未替换")

    with open(OUTP, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"资讯 {n_keep}/{n_all} 条 · 情报 产品{len(idl['products'])} "
          f"玩法{len(idl.get('guides', []))} 想法{len(idl.get('ideas', []))} "
          f"拆解{len(idl.get('tech', []))} · {os.path.getsize(OUTP)/1024:.0f} KB")


if __name__ == "__main__":
    main()
