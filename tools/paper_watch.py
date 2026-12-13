#!/usr/bin/env python3
"""论文观察池：每天抓一次，给大模型线提供候选与声量信号；每周出观察清单。

用法：
  python3 tools/paper_watch.py            # 抓取 + 落 data/watch/YYYYMMDD_papers.json（顺带按需清理）
  python3 tools/paper_watch.py --weekly   # 用最近 7 天的池子生成周报 md
  python3 tools/paper_watch.py --prune    # 手工清理超过 30 天的文件

数据源：
  - Hugging Face 每日论文 API（https://huggingface.co/api/daily_papers）：标题、摘要、投票数、GitHub 仓库与 star、组织
  - arXiv recent 列表页（cs.CL / cs.CV / cs.LG / cs.AI）：当日新提交，只用于补充「没上 HF 榜」的候选（arXiv API 在本机 503，所以抓列表页）

判定：至少两个声量信号才算候选，单信号的留在池里但标 shortlisted=false。
失败不阻断日报：任何一路抓取失败只记 warning，脚本仍以 0 退出。
"""
import argparse, datetime, json, os, re, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATCH = os.path.join(ROOT, "data", "watch")
KEEP_DAYS = 30
PRUNE_EVERY_DAYS = 14

UA = {"User-Agent": "Mozilla/5.0 (compatible; zixun-paper-watch/1.0)"}

BIG_LABS = {
    "openai": "OpenAI", "anthropic": "Anthropic", "google": "Google", "deepmind": "DeepMind",
    "meta": "Meta", "fair": "Meta", "microsoft": "Microsoft", "nvidia": "NVIDIA",
    "bytedance": "字节", "seed": "字节 Seed", "alibaba": "阿里", "qwen": "阿里 Qwen",
    "deepseek": "DeepSeek", "moonshot": "月之暗面", "kimi": "月之暗面", "zhipu": "智谱",
    "sensetime": "商汤", "sensetime research": "商汤", "shanghai ai": "上海 AI Lab",
    "mistral": "Mistral", "ai2": "Ai2", "allen institute": "Ai2", "tencent": "腾讯",
    "baidu": "百度", "huawei": "华为", "apple": "Apple", "amazon": "Amazon",
}
CATS = ["cs.CL", "cs.CV", "cs.LG", "cs.AI"]


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def log(msg):
    print(f"[paper_watch] {msg}")


AMBIGUOUS = {"meta", "seed", "google", "apple", "amazon", "fair", "kimi"}


def detect_lab(text):
    t = text.lower()
    for k, v in BIG_LABS.items():
        if k in AMBIGUOUS:
            if re.search(rf"\b{re.escape(k)}\b", t):
                return v
        elif k in t:
            return v
    return ""


def hf_daily():
    d = json.loads(fetch("https://huggingface.co/api/daily_papers"))
    out = []
    for i, it in enumerate(d, 1):
        p = it.get("paper", {})
        org = (p.get("organization") or {}).get("fullname") or ""
        lab = detect_lab(org + " " + p.get("title", ""))
        out.append({
            "id": p.get("id", ""),
            "title": p.get("title", ""),
            "org": org or lab,
            "lab_hint": lab,
            "rank": i,
            "upvotes": p.get("upvotes") or 0,
            "comments": it.get("numComments") or 0,
            "repo": p.get("githubRepo") or "",
            "stars": p.get("githubStars") or 0,
            "summary": (p.get("summary") or "")[:600],
            "url": f"https://arxiv.org/abs/{p.get('id', '')}",
        })
    return out


def arxiv_recent(cat, limit=40):
    html = fetch(f"https://arxiv.org/list/{cat}/recent")
    ids = re.findall(r"<a href =\"?/abs/(\d{4}\.\d{4,5})\"?", html)
    titles = re.findall(r"<div class='list-title mathjax'><span class='descriptor'>Title:</span>\s*(.*?)\s*</div>", html, re.S)
    out = []
    for i in range(min(limit, len(ids), len(titles))):
        out.append({"id": ids[i], "title": re.sub(r"\s+", " ", titles[i]).strip(), "cat": cat})
    return out


def score(item, extra_signals):
    """声量信号：宁严勿宽，凑两个才进写稿候选。"""
    sig = []
    if item["upvotes"] >= 20:
        sig.append(f"HF 投票 {item['upvotes']}")
    if item["rank"] and item["rank"] <= 8 and item["upvotes"] >= 5:
        sig.append("HF 今日前 8 且有人投")
    if item["stars"] >= 100:
        sig.append(f"GitHub {item['stars']} star")
    if (item["lab_hint"] or any(k in item["org"].lower() for k in BIG_LABS)) and item["repo"]:
        sig.append("大厂出品 + 有开源仓库")
    if extra_signals and item["lab_hint"]:
        sig.append("大厂 + arXiv 新提交")
    return sig


def build_pool():
    today = datetime.date.today()
    pool = {"date": today.isoformat(), "fetched_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "sources": {}, "candidates": []}
    hf_ok = True
    try:
        hf = hf_daily()
        pool["sources"]["hf_daily_papers"] = len(hf)
    except Exception as e:
        hf_ok = False
        pool["sources"]["hf_daily_papers"] = f"FAIL {e}"
        log(f"HF 抓取失败：{e}")
        hf = []

    arx, arx_ok = {}, True
    for cat in CATS:
        try:
            for it in arxiv_recent(cat):
                arx[it["id"]] = it
            pool["sources"][cat] = "ok"
        except Exception as e:
            arx_ok = False
            pool["sources"][cat] = f"FAIL {e}"
            log(f"{cat} 抓取失败：{e}")

    for it in hf:
        it["signals"] = score(it, it["id"] in arx)
        it["shortlisted"] = len(it["signals"]) >= 2
        pool["candidates"].append(it)

    # 只在 arXiv、没上 HF 榜的，按大厂线索粗筛，标单信号
    hf_ids = {it["id"] for it in hf}
    for pid, it in arx.items():
        if pid in hf_ids:
            continue
        title = it["title"]
        lab = detect_lab(title)
        pool["candidates"].append({
            "id": pid, "title": title, "org": lab, "lab_hint": lab, "rank": None,
            "upvotes": 0, "comments": 0, "repo": "", "stars": 0, "summary": "",
            "url": f"https://arxiv.org/abs/{pid}",
            "signals": ([f"arXiv {it['cat']} 新提交"] + (["大厂/大机构出品"] if lab else [])),
            "shortlisted": False,
        })

    pool["stats"] = {"candidates": len(pool["candidates"]),
                     "shortlisted": sum(1 for c in pool["candidates"] if c["shortlisted"])}
    os.makedirs(WATCH, exist_ok=True)
    out = os.path.join(WATCH, f"{today.strftime('%Y%m%d')}_papers.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(pool, f, ensure_ascii=False, indent=1)
    log(f"写入 {out} · 候选 {pool['stats']['candidates']} · 达标 {pool['stats']['shortlisted']} · hf={hf_ok} arxiv={arx_ok}")
    return pool


def weekly():
    today = datetime.date.today()
    lo = today - datetime.timedelta(days=7)
    files = sorted(f for f in os.listdir(WATCH) if re.match(r"^\d{8}_papers\.json$", f))
    items = []
    for f in files:
        d = datetime.date.fromisoformat(f[:8].replace("2026", "2026", 1)) if False else datetime.date(int(f[:4]), int(f[4:6]), int(f[6:8]))
        if not (lo <= d <= today):
            continue
        pool = json.load(open(os.path.join(WATCH, f), encoding="utf-8"))
        for c in pool.get("candidates", []):
            if c.get("shortlisted"):
                c["seen"] = d.isoformat()
                items.append(c)
    items.sort(key=lambda x: (-len(x["signals"]), -(x["upvotes"] or 0)))
    week = today.isocalendar()
    path = os.path.join(WATCH, f"观察清单_{week.year}-W{week.week:02d}.md")
    lines = [f"# 论文观察清单 {week.year}·W{week.week:02d}",
             "",
             f"统计区间：{lo.isoformat()} ~ {today.isoformat()}，只列至少两个声量信号的论文。",
             ""]
    if not items:
        lines.append("本周没有达标候选。")
    for i, c in enumerate(items[:30], 1):
        lines += [f"## {i}. {c['title']}",
                  f"- 编号：{c['id']}　机构：{c.get('org') or '—'}　投票：{c.get('upvotes')}　star：{c.get('stars')}",
                  f"- 信号：{'、'.join(c['signals'])}",
                  f"- 链接：{c['url']}"]
        if c.get("summary"):
            lines.append(f"- 摘要摘录：{c['summary'][:200]}…")
        lines.append("")
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    log(f"周报写入 {path} · 条目 {len(items)}")


def prune(force=False):
    state = os.path.join(WATCH, ".prune_state")
    today = datetime.date.today()
    if not force and os.path.exists(state):
        last = datetime.date.fromisoformat(open(state).read().strip())
        if (today - last).days < PRUNE_EVERY_DAYS:
            return
    removed = 0
    for f in os.listdir(WATCH):
        p = os.path.join(WATCH, f)
        if not os.path.isfile(p) or f.startswith("."):
            continue
        if not (re.match(r"^\d{8}_papers\.json$", f) or f.startswith("观察清单_")):
            continue
        age = (today - datetime.date.fromtimestamp(os.path.getmtime(p))).days
        if age > KEEP_DAYS:
            os.remove(p); removed += 1
    open(state, "w").write(today.isoformat())
    log(f"清理超 {KEEP_DAYS} 天文件 {removed} 个")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--weekly", action="store_true")
    ap.add_argument("--prune", action="store_true")
    a = ap.parse_args()
    os.makedirs(WATCH, exist_ok=True)
    if a.weekly:
        weekly()
    elif a.prune:
        prune(force=True)
    else:
        try:
            build_pool()
        except Exception as e:
            log(f"抓取整体失败，不影响日报：{e}")
        prune()
        if datetime.date.today().weekday() == 0:
            weekly()
