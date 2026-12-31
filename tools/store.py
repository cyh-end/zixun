#!/usr/bin/env python3
"""所有资讯任务的统一入口：把产出归一化后追加到 data/records.jsonl（一张表）。

用法：
  # 某个任务产出了一个 JSON（数组或 {cards:[...]}），落表
  python3 tools/store.py add --file /tmp/new.json --task 行业情报

  # 看看表里有什么
  python3 tools/store.py stats

规则：
  - 以 id 为唯一键，重复的整条替换，不产生第二条
  - 必填字段缺失直接拒收，并打印缺哪条哪项，不写半条
  - 只追加，不改历史；表按季度切分由 archive 处理
"""
import argparse, json, os, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORDS = os.path.join(ROOT, "data", "records.jsonl")
DEDUP_CFG = os.path.join(ROOT, "data", "dedup.json")
REQUIRED = ["id", "date", "domain", "title", "body", "key"]
DOMAINS = {"广告", "投资", "科技", "商业", "制度", "大模型", "AI产品", "观点", "先锋实验"}
# 三层只在「投资」「商业」内部生效（投资另加 上市/观点），其他分类 track 一律留空
TRACKED = {"投资", "商业"}
TRACKS = {"软件", "硬件", "软硬结合"}
INVEST_EXTRA = {"上市", "观点"}   # 投资线的两个非三层轨道
SUB_LINES = {"事件", "指标"}   # 制度下的两条线
RISK_LEVELS = {"风险", "重大风险"}          # 卡片上的风险标识（2026-12-30 立，不单开 tab）
RISK_KINDS = {"安全", "市场", "社会", "监管"}  # 安全与滥用 / 经济与市场 / 社会与就业 / 治理与合规
RISK_WEEKLY_CAP = 3                        # 每周最多 3 条风险标注，防止坏消息通胀


def load():
    rows = []
    if not os.path.exists(RECORDS):
        return rows
    with open(RECORDS, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def save(rows):
    tmp = RECORDS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, RECORDS)   # 原子替换，写坏了也不会清空旧表



PAPER_HOSTS = ("arxiv.org", "openreview.net", "proceedings.neurips.cc", "proceedings.mlr.press",
               "aclanthology.org", "ieeexplore.ieee.org", "dl.acm.org", "nature.com",
               "science.org", "ieee-iedm.org", "hotchips.org")
OFFICIAL_HOSTS = ("huggingface.co", "github.com", "openai.com", "deploymentsafety.openai.com",
                  "anthropic.com", "claude.com", "deepmind.google", "blog.google", "ai.google",
                  "ai.google.dev", "research.google", "qwenlm.github.io", "qwen.ai", "moonshot.ai",
                  "sensetime.com", "samsung.com", "nvidia.com", "apple.com", "meta.com",
                  "about.fb.com", "research.meta.ai", "microsoft.com", "bytedance.com",
                  "seed.bytedance.com", "mistral.ai", "thinkingmachines.ai", "transluce.org",
                  "hai.stanford.edu", "metr.org", "sakana.ai", "modal.com", "cognition.com",
                  "factory.com", "vercel.com", "elevenlabs.io", "suno.com", "hunyuan.tencent.com",
                  "amazon.science", "databricks.com", "grok.com")
SOCIAL_HOSTS = ("x.com", "twitter.com")


def _src_level(url):
    if not url:
        return 0
    u = url.lower()
    if any(h in u for h in PAPER_HOSTS):
        return 2
    if any(h in u for h in OFFICIAL_HOSTS):
        return 1
    return 0


def load_dedup_cfg():
    try:
        with open(DEDUP_CFG, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _pdate(r):
    d = r.get("pdate") or (r.get("created") or "")[:10] or r.get("date") or ""
    return d[:10]


def check_dup(rec, rows):
    """同一主体 7 天内只允许一条（见 01_规则/09_去重与保鲜.md）。"""
    cfg = load_dedup_cfg()
    days = int(cfg.get("window_days", 7))
    allow_subj = set(cfg.get("allow_subj") or [])
    allow_tasks = set(cfg.get("allow_tasks") or [])
    if rec.get("task") in allow_tasks:
        return
    key = (rec.get("key") or "").strip()
    subj = key.split("|")[0].strip()
    cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    for r in rows:
        if r.get("id") == rec.get("id"):
            continue
        d = _pdate(r)
        if not d or d < cutoff:
            continue
        rk = (r.get("key") or "").strip()
        if not rk:
            continue
        rs = rk.split("|")[0].strip()
        hit = "同事件" if rk == key else ("同主体" if (rs == subj and subj not in allow_subj) else "")
        if not hit:
            continue
        if (rec.get("chg") or "").strip():
            print(f'⚠ 放行 {rec["id"]}：与 {r["id"]}（{d}）{hit}重复，chg={rec["chg"].strip()[:40]}')
            continue
        raise ValueError(
            f'{rec["id"]} 与 {r["id"]}（{d}）{hit}重复，{days} 天内已有；'
            f'确属重大变更就在 JSON 里写 chg 说明变了什么（见 01_规则/09_去重与保鲜.md）')


def cmd_dup(args):
    rows = load()
    cfg = load_dedup_cfg()
    days = int(cfg.get("window_days", 7))
    cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    allow_subj = set(cfg.get("allow_subj") or [])
    groups = {}
    for r in rows:
        d = _pdate(r)
        if not d or d < cutoff:
            continue
        k = (r.get("key") or "").strip()
        if not k:
            continue
        subj = k.split("|")[0].strip()
        if subj in allow_subj:
            continue
        groups.setdefault(subj, []).append(r)
    dup = {k: v for k, v in groups.items() if len(v) > 1}
    if not dup:
        print(f"最近 {days} 天没有重复主体")
        return
    for subj, v in sorted(dup.items()):
        print(f'● {subj}')
        for r in sorted(v, key=lambda x: (x["id"])):
            print(f'   {r["id"]} {r["domain"]}/{r.get("track") or "-"} · {r["title"]} · key={r.get("key")}')
    print(f"共 {len(dup)} 个主体在 {days} 天内重复")


def check_firsthand(raw):
    urls = [raw.get("url", "")] + [r.get("u", "") for r in raw.get("refs", []) if isinstance(r, dict)]
    if any(h in (raw.get("url") or "").lower() for h in SOCIAL_HOSTS):
        if not any(u and not any(h in u.lower() for h in SOCIAL_HOSTS) for u in urls[1:]):
            raise ValueError(f'{raw["id"]} url 是社交平台，refs 里必须还有一条非社交链接（见 02a §2.1）')
    best = max((_src_level(u) for u in urls), default=0)
    if raw["domain"] == "大模型" and best == 0:
        raise ValueError(f'{raw["id"]} 大模型条目没有论文或官方一手源（见 01_规则/02a_一手源清单.md）')
    if raw["domain"] == "科技" and best == 0:
        print(f'⚠ {raw["id"]} 科技条目没有论文/官方一手源，只能算报道级')

def check_risk(raw, rows):
    """风险标识校验 + 每周配额。risk 为空则不占配额。"""
    risk = raw.get("risk")
    if not risk:
        return
    if not isinstance(risk, dict):
        raise ValueError(f'{raw["id"]} risk 必须是对象 {{level,kind,note}}')
    level = (risk.get("level") or "").strip()
    kind = (risk.get("kind") or "").strip()
    note = (risk.get("note") or "").strip()
    if level not in RISK_LEVELS:
        raise ValueError(f'{raw["id"]} risk.level 必须是 风险/重大风险')
    if kind not in RISK_KINDS:
        raise ValueError(f'{raw["id"]} risk.kind 必须是 安全/市场/社会/监管')
    if not note:
        raise ValueError(f'{raw["id"]} risk.note 不能为空（一句话说影响，≤40 字）')
    if len(note) > 40:
        raise ValueError(f'{raw["id"]} risk.note {len(note)} 字，超过 40 字')
    cutoff = (datetime.date.today() - datetime.timedelta(days=7)).isoformat()
    used = [r.get("id") for r in rows
            if r.get("risk") and (r.get("pdate") or (r.get("created") or "")[:10]) >= cutoff
            and r.get("id") != raw.get("id")]
    if len(used) >= RISK_WEEKLY_CAP and not (risk.get("over") and level == "重大风险"):
        raise ValueError(f'{raw["id"]} 本周风险标注已 {len(used)} 条（{",".join(used)}），'
                         f'超过每周 {RISK_WEEKLY_CAP} 条上限；确属重大风险可加 risk.over=true 覆盖')


def normalize(raw, task):
    errs = [k for k in REQUIRED if not raw.get(k)]
    if errs:
        raise ValueError(f'{raw.get("id","?")} 缺字段：{",".join(errs)}')
    if raw["domain"] not in DOMAINS:
        raise ValueError(f'{raw["id"]} domain 必须是 {"/".join(DOMAINS)}')
    track = (raw.get("track") or "").strip()
    if raw["domain"] == "投资":
        if track not in (TRACKS | INVEST_EXTRA):
            raise ValueError(f'{raw["id"]} 投资条目 track 必须是 软件/硬件/软硬结合/上市/观点')
    elif raw["domain"] == "商业":
        if track not in TRACKS:
            raise ValueError(f'{raw["id"]} {raw["domain"]}条目 track 必须是 {"/".join(TRACKS)}')
    elif raw["domain"] == "AI产品":
        if track not in ("", "AI产品", "拆解", "AI硬件"):
            raise ValueError(f'{raw["id"]} AI产品条目 track 必须是 AI产品/拆解 或留空')
    elif raw["domain"] == "制度":
        if track not in SUB_LINES:
            raise ValueError(f'{raw["id"]} 制度条目 track 必须是 事件/指标')
    elif track:
        raise ValueError(f'{raw["id"]} 只有投资/商业/制度条目能带 track，当前 domain={raw["domain"]}')
    # 时效闸门（2026-12-29 立）：事件发生超过 3 天就是旧闻，宁可不写。
    # 旧事重提必须有 chg 说明"今天到底变了什么"，否则不能靠挖老事件填线。
    # 「观点」「先锋实验」是回看型条目：观点要求「过去一周引起反响」，实验要求「跑完有结论」，
    # 天然滞后于当天，窗口单独放宽。其余线仍是 3 天硬闸（2026-12-30 起）。
    _key = raw["domain"] + ("/" + (raw.get("track") or "") if raw.get("track") else "")
    STALE_DAYS = {"观点": 7, "先锋实验": 45, "AI产品/AI硬件": 14}.get(_key, 3)
    try:
        d = datetime.date.fromisoformat(str(raw["date"])[:10])
    except ValueError:
        raise ValueError(f'{raw["id"]} date 必须是 YYYY-MM-DD，当前 {raw["date"]}')
    age = (datetime.date.today() - d).days
    if age > STALE_DAYS and not (raw.get("chg") or "").strip():
        raise ValueError(f'{raw["id"]} 事件日 {raw["date"]} 距今 {age} 天，超过 {STALE_DAYS} 天，属旧闻不收（真有大变化请在 chg 里写明）')
    title = raw["title"].strip()
    stand = raw.get("stand", "").strip()
    check_firsthand(raw)
    check_risk(raw, load())
    hi = [x.strip() for x in (raw.get("hi") or []) if isinstance(x, str) and x.strip()]
    if not hi:
        print(f'⚠ {raw["id"]} 缺重点句 hi（规范见 02_写作规范 §6）')
    elif len(hi) > 4:
        print(f'⚠ {raw["id"]} 重点句 {len(hi)} 条，超过 4 条上限')
    for x in hi:
        if len(x) > 48:
            print(f'⚠ {raw["id"]} 重点句 {len(x)} 字，超过 48 字：{x[:20]}…')
        if not any(x in p for p in raw["body"]):
            print(f'⚠ {raw["id"]} 重点句不在正文原句里，页面标不上：{x[:20]}…')
    if len(title) > 24:
        print(f'⚠ {raw["id"]} 标题 {len(title)} 字，超过 24 字上限（规范见 02_写作规范 §1）')
    if len(stand) > 300:
        print(f'⚠ {raw["id"]} 摘要 {len(stand)} 字，超过 300 字上限（规范见 02_写作规范 §2）')
    return {
        "id": raw["id"],
        "date": raw["date"],
        "track": track,
        "key": (raw.get("key") or "").strip(),
        "chg": (raw.get("chg") or "").strip(),
        "domain": raw["domain"],
        "task": task or raw.get("task", ""),
        "title": title,
        "stand": stand,
        "body": [p.strip() for p in raw["body"] if p.strip()],
        "source": raw.get("source", ""),
        "url": raw.get("url", ""),
        "repo": raw.get("repo", ""),
        "notes": raw.get("notes", []),
        "hi": hi,
        "refs": raw.get("refs", []),
        "tags": raw.get("tags", []),
        "risk": raw.get("risk") or {},
        "audio": raw.get("audio", ""),
        "created": raw.get("created") or datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def cmd_add(args):
    data = json.load(open(args.file, encoding="utf-8"))
    items = data if isinstance(data, list) else data.get("cards", [])
    rows = load()
    index = {r["id"]: i for i, r in enumerate(rows)}
    added = replaced = 0
    for raw in items:
        rec = normalize(raw, args.task)
        check_dup(rec, rows)
        if rec["id"] in index:
            rows[index[rec["id"]]] = rec
            replaced += 1
        else:
            rows.append(rec)
            index[rec["id"]] = len(rows) - 1
            added += 1
    save(rows)
    print(f"新增 {added} 条，替换 {replaced} 条，表内共 {len(rows)} 条")


def cmd_stats(args):
    rows = load()
    if not rows:
        print("表是空的")
        return
    by_task, by_track, by_domain = {}, {}, {}
    for r in rows:
        by_task[r.get("task", "?")] = by_task.get(r.get("task", "?"), 0) + 1
        t = r.get("track", "未标")
        by_track[t] = by_track.get(t, 0) + 1
        by_domain[r["domain"]] = by_domain.get(r["domain"], 0) + 1
    dates = sorted(r["date"] for r in rows)
    print(f"共 {len(rows)} 条 · {dates[0]} ~ {dates[-1]}")
    print("按任务：" + "　".join(f"{k} {v}" for k, v in by_task.items()))
    print("按轨道：" + "　".join(f"{k} {v}" for k, v in by_track.items()))
    print("按领域：" + "　".join(f"{k} {v}" for k, v in by_domain.items()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add"); a.add_argument("--file", required=True); a.add_argument("--task", default="")
    sub.add_parser("stats")
    sub.add_parser("dup")
    args = ap.parse_args()
    if args.cmd == "dup":
        cmd_dup(args); sys.exit(0)
    {"add": cmd_add, "stats": cmd_stats}[args.cmd](args)