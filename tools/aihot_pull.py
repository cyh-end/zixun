#!/usr/bin/env python3
"""AIHOT 雷达：把 AIHOT 当线索层，不当依据层。

用法：
  python3 tools/aihot_pull.py               # 影子模式：只落 data/watch/aihot/YYYYMMDD_candidates.json
  python3 tools/aihot_pull.py --inbox       # 另写一份 data/inbox/aihot_YYYYMMDD.json 给人工/Agent 挑
  python3 tools/aihot_pull.py --days 2      # 放宽去重窗口

取什么：只取标题、原文链接、来源号、类目、时间；摘要留作人工快速判断，字段名标 _unverified，
        禁止直接进正文（AIHOT 的摘要和推荐理由不是一手源，也不是我们的判断）。

丢掉什么：所有"我们有它没有"之外的条目。去重对象是 data/records.jsonl 近 7 天表内条目
        和 data/inbox/ 当日已产出的 JSON。

边界（见 01_规则/08_AIHOT雷达.md）：
  - 只补 大模型 / AI产品 / 科技 / 商业 四条线；广告、制度、投资估值不指望它。
  - 个人非商业用途免费；对外商业、客户交付、公开镜像需书面授权。
  - 失败只 warning，退出码 0，不阻断日报。

数据源：https://aihot.news/feed.xml（精选 50 条，RSS 2.0）。接口要求 gzip，故显式带 Accept-Encoding。
"""
import argparse, datetime, gzip, json, os, re, sys, unicodedata, urllib.request, urllib.error
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATCH = os.path.join(ROOT, "data", "watch", "aihot")
INBOX = os.path.join(ROOT, "data", "inbox")
RECORDS = os.path.join(ROOT, "data", "records.jsonl")

FEED = "https://aihot.news/feed.xml"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

# AIHOT 类目 → 我们的一级 tab（只映射能接住的，其余留空表示"不接"）
CAT_MAP = {
    "AI 模型": "大模型",
    "AI 产品": "AI产品",
    "论文": "科技",
    "行业动态": "商业",
    "教程": "",
    "观点": "",
}
# 只补这四条线
OPEN_LINES = {"大模型", "AI产品", "科技", "商业"}

# 我们白名单与官方老源（命中即高可信，仍要回原文核，不因域名免检）
KNOWN_OFFICIAL = {
    "openai.com", "anthropic.com", "claude.com", "blog.google", "ai.google", "ai.google.dev",
    "deepmind.google", "research.google", "meta.com", "about.fb.com", "research.meta.ai",
    "huggingface.co", "github.com", "arxiv.org", "microsoft.com", "nvidia.com", "apple.com",
    "bytedance.com", "seed.bytedance.com", "mistral.ai", "suno.com", "databricks.com",
    "amazon.science", "thinkingmachines.ai", "transluce.org", "hai.stanford.edu", "metr.org",
    "sakana.ai", "modal.com", "cognition.com", "factory.com", "vercel.com", "elevenlabs.io",
    "hunyuan.tencent.com", "deploymentsafety.openai.com",
}
SOCIAL = {"x.com", "twitter.com"}
DEGRADED = {"ithome.com", "mp.weixin.qq.com", "techcrunch.com", "the-decoder.com", "latent.space"}

# 公司名不能单独作为"同一事件"的证据：一条标题里出现 Perplexity，不代表说的是 Perplexity 的哪件事
VENDOR = {
    "databricks", "perplexity", "suno", "factory", "vercel", "grok", "transluce",
    "thinkingmachines", "cognition", "sakana", "modal", "elevenlabs", "hunyuan", "qwen",
    "deepseek", "tencent", "baidu", "bytedance", "openai", "anthropic", "google", "meta",
    "claude", "gemini", "chatgpt", "gpt", "nvidia", "microsoft", "apple", "amazon",
}


def log(m):
    print(f"[aihot] {m}")


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Encoding": "gzip",
        "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        if raw[:2] == b"\x1f\x8b" or r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return raw.decode("utf-8", "ignore")


def cdata(x):
    x = x.strip()
    m = re.match(r"^<!\[CDATA\[(.*)\]\]>$", x, re.S)
    return m.group(1) if m else x


def unescape(s):
    for a, b in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'")):
        s = s.replace(a, b)
    return s


def parse_feed(xml):
    out = []
    for block in re.findall(r"<item>(.*?)</item>", xml, re.S):
        def pick(tag):
            m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", block, re.S)
            return cdata(m.group(1)) if m else ""

        title = unescape(pick("title")).strip()
        link = unescape(pick("link")).strip()
        desc = pick("description")
        cat = unescape(pick("category")).strip()
        pub = pick("pubDate").strip()
        author = unescape(pick("author")).strip()

        # 原文链接：description 里除 aihot.news 之外的第一条外链
        original = ""
        for href in re.findall(r'href="([^"]+)"', desc):
            if "aihot.news" not in href:
                original = href
                break
        if not original:
            for href in re.findall(r"https?://[^\s<\"]+", desc):
                if "aihot.news" not in href:
                    original = href.rstrip(")。，,")
                    break
        if not link:
            link = ("https://aihot.news/items/" + pick("guid")).strip()

        # 摘要：第一段纯文本，去掉"阅读原文 / via AIHOT"
        paras = [re.sub(r"<[^>]+>", "", p).strip() for p in re.findall(r"<p>(.*?)</p>", desc, re.S)]
        summary = ""
        for p in paras:
            p = unescape(p).strip()
            if p and not p.startswith("🔗") and not p.startswith("via AIHOT"):
                summary = p
                break

        out.append({
            "title": title,
            "url": original,
            "aihot_url": link,
            "category_aihot": cat,
            "source": re.sub(r"^noreply@aihot\.news \(?(.+?)\)?$", r"\1", author).strip(),
            "published_at": pub,
            "_summary_unverified": summary[:400],
        })
    return out


def domain(u):
    try:
        d = urlparse(u).netloc.lower()
    except Exception:
        return ""
    return re.sub(r"^www\.", "", d)


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"[^\w\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def bigrams(s):
    t = re.sub(r"\s+", "", s)
    return {t[i:i + 2] for i in range(len(t) - 1)} if len(t) > 1 else {t}


def words(s):
    return {w for w in s.split() if len(w) > 1}


STOP = {
    "the", "and", "for", "with", "from", "into", "that", "this", "are", "was", "has", "have",
    "new", "now", "how", "why", "what", "its", "their", "more", "than", "can", "will", "not",
    "ai", "model", "models", "release", "releases", "released", "launch", "launches", "update",
    "updates", "news", "blog", "openai", "anthropic", "google", "meta", "claude", "gemini",
    "chatgpt", "gpt", "nvidia", "microsoft", "apple", "amazon", "mistral", "deepmind", "x",
    "agent", "agents", "gpu", "cpu", "api", "app", "apps", "code", "data", "demo", "beta",
    "preview", "pro", "max", "mini", "plus", "chat", "search", "video", "image", "voice",
    "text", "tool", "tools", "team", "users", "open", "source", "free", "paid", "price",
    "pricing", "cost", "safety", "security", "research", "paper", "benchmark", "report",
    "feature", "features", "support", "supports", "available", "today", "week", "year",
}


def tokens(s):
    """拉丁词 + 版本号，去公司名与泛词，留下能区分事件的名词（产品名/版本）。"""
    s = unicodedata.normalize("NFKC", s or "").lower()
    out = set()
    for w in re.findall(r"[a-z][a-z0-9\-\.]*|\d+\.\d+|\d{2,}", s):
        w = w.strip("-.")
        if not re.search(r"[a-z]", w):  # 纯数字 / 纯版本号不足以判定同事件
            continue
        if len(w) < 3:
            continue
        if w in STOP:
            continue
        out.add(w)
    return out


def slug(u):
    try:
        p = urlparse(u).path.strip("/").split("/")[-1]
    except Exception:
        return ""
    return re.sub(r"\.(html?|php|aspx?)$", "", p).lower()


def sim(a, b, ta=None, tb=None):
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0.0
    ga, gb = bigrams(a), bigrams(b)
    j1 = len(ga & gb) / max(1, len(ga | gb))
    wa, wb = (ta if ta is not None else tokens(a)), (tb if tb is not None else tokens(b))
    j2 = len(wa & wb) / max(1, len(wa | wb)) if wa and wb else 0.0
    return max(j1, j2)


def idf_sets(items, corpus):
    """同一个稀有名词（df<=2）出现在两条标题里，几乎必然是同一事件。"""
    df = {}
    for txt in [i["title"] for i in items] + [r["title"] for r in corpus]:
        for t in tokens(txt):
            df[t] = df.get(t, 0) + 1
    return {t for t, c in df.items() if c <= 2}


def load_corpus(days=7):
    """近 N 天表内条目 + 当日 inbox 条目，作为去重对象。"""
    today = datetime.date.today()
    floor = (today - datetime.timedelta(days=days)).strftime("%Y%m%d")
    rows = []
    if os.path.exists(RECORDS):
        for line in open(RECORDS, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            key = (r.get("id") or "")[:8] or (r.get("date") or "").replace("-", "")
            if key and key < floor:
                continue
            rows.append({"id": r.get("id", ""), "title": r.get("title", ""),
                         "stand": r.get("stand", ""), "url": r.get("url", ""),
                         "src": "records.jsonl"})
    if os.path.isdir(INBOX):
        for fn in os.listdir(INBOX):
            if not fn.startswith(today.strftime("%Y%m%d")):
                continue
            try:
                data = json.load(open(os.path.join(INBOX, fn), encoding="utf-8"))
            except Exception:
                continue
            items = data if isinstance(data, list) else data.get("cards", [])
            for it in items:
                rows.append({"id": it.get("id", ""), "title": it.get("title", ""),
                             "stand": it.get("stand", ""), "url": it.get("url", ""),
                             "src": f"inbox/{fn}"})
    return rows


def dedupe(items, corpus, thr=0.42):
    rare = idf_sets(items, corpus)
    for it in items:
        it["_tok"] = tokens(it["title"])
        it["_slug"] = slug(it["url"])
        it["_dom"] = domain(it["url"])
    for it in items:
        best, best_id = 0.0, ""
        hit = ""
        for r in corpus:
            r["_tok"] = r.get("_tok") or tokens(r["title"])
            base = max(sim(it["title"], r["title"], it["_tok"], r["_tok"]),
                       sim(it["title"], f"{r['title']} {r.get('stand','')}", it["_tok"],
                           r["_tok"] | tokens(r.get("stand", ""))) * 0.95)
            both = it["_tok"] & r["_tok"]
            vendor_only = bool(both) and not (both - VENDOR)
            if vendor_only and not (it["_slug"] and it["_slug"] == slug(r.get("url", ""))):
                base = min(base, 0.3)  # 只重合了公司名，不足以判同事件
            shared = (both & rare) - VENDOR
            if shared:
                base = max(base, 0.5 + 0.12 * min(len(shared), 3))
            if it["_dom"] and it["_dom"] == domain(r.get("url", "")):
                base += 0.12
            if it["_slug"] and len(it["_slug"]) > 6 and it["_slug"] == slug(r.get("url", "")):
                base = max(base, 0.95)
            if vendor_only and base < 0.95:
                base = min(base, 0.35)
            if base > best:
                best, best_id = base, r["id"] or r["title"][:20]
        it["dedup"]["score"] = round(min(best, 1.0), 3)
        it["dedup"]["matched"] = best_id if best >= thr else ""
        it["dedup"]["is_new"] = best < thr
        it["dedup"]["shared"] = sorted((it["_tok"] & rare) & {t for r in corpus for t in r.get("_tok", set())})[:4]
    for it in items:
        for k in ("_tok", "_slug", "_dom"):
            it.pop(k, None)
    for r in corpus:
        r.pop("_tok", None)
    return items


def tag_kind(it):
    d = domain(it["url"])
    if d in SOCIAL:
        return "social"
    if d in KNOWN_OFFICIAL:
        return "official"
    if d in DEGRADED:
        return "degraded"
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inbox", action="store_true", help="另写 data/inbox/aihot_YYYYMMDD.json")
    ap.add_argument("--days", type=int, default=7, help="去重回看天数")
    ap.add_argument("--thr", type=float, default=0.42, help="判同事件的相似度阈值")
    a = ap.parse_args()

    today = datetime.date.today().strftime("%Y%m%d")
    try:
        xml = fetch(FEED)
        items = parse_feed(xml)
    except Exception as e:
        log(f"⚠ 抓取失败，已跳过（不影响出稿）：{type(e).__name__}: {e}")
        return 0
    if not items:
        log("⚠ 抓取返回 0 条，已跳过（不影响出稿）")
        return 0
    log(f"抓到精选 {len(items)} 条")

    for it in items:
        it["line"] = CAT_MAP.get(it["category_aihot"], "")
        it["kind"] = tag_kind(it)
        it["dedup"] = {}

    corpus = load_corpus(a.days)
    items = dedupe(items, corpus, a.thr)

    for it in items:
        it["take"] = bool(it["dedup"]["is_new"] and it["line"] in OPEN_LINES)

    new = [i for i in items if i["take"]]
    social = [i for i in new if i["kind"] == "social"]
    log(f"表内/当日对照 {len(corpus)} 条 → 新增候选 {len(new)} 条（其中 X 一手 {len(social)} 条）")
    for line in ["大模型", "AI产品", "科技", "商业"]:
        sub = [i for i in new if i["line"] == line]
        log(f"  {line}: {len(sub)} 条")
    skip = [i for i in items if not i["take"]]
    if skip:
        log(f"  丢弃 {len(skip)} 条（已覆盖 / 不接的线 / 教程·观点）")

    os.makedirs(WATCH, exist_ok=True)
    out = os.path.join(WATCH, f"{today}_candidates.json")
    payload = {"date": today, "source": FEED, "fetched_total": len(items),
               "new_candidates": len(new), "items": items}
    json.dump(payload, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(f"影子结果 → {out}")

    if a.inbox:
        os.makedirs(INBOX, exist_ok=True)
        p2 = os.path.join(INBOX, f"aihot_{today}.json")
        json.dump({"note": "线索层，仅供人工挑选；摘要 _summary_unverified 不得直接进正文",
                   "date": today, "items": [i for i in items if i["take"]]},
                  open(p2, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        log(f"待挑清单 → {p2}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
