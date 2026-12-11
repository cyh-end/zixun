#!/usr/bin/env python3
"""给产品库打「热度」「排名」两档 1-5 格，写回 modules/radar/data/intel.json。

口径：
- 热度 = 网页月访问量分档：≥10 亿=5 格，2–10 亿=4，5000 万–2 亿=3，800 万–5000 万=2，其余 1。
- 排名 = AI 应用类目全球位次：Similarweb「AI Chatbots and Tools」2026-11 真榜直接采用；
  未上榜的按流量锚点对数插值估算，页面标注「估算」。
"""
import io, json, math, re

INTEL = "modules/radar/data/intel.json"

EXT = {"chatgpt": 1, "gemini": 2, "claude": 3, "deepseek": 4, "perplexity": 9}

EST_TRAFFIC = {
    "midjourney": 0.25, "kling": 0.30, "runway": 0.16, "cursor": 0.45,
    "claudecode": 0.12, "copilotgh": 0.30, "notionai": 0.20, "coze": 0.14,
    "zhiai": 0.05, "afudoctor": 0.04, "pixverse": 0.30, "fishaudio": 0.02,
    "manus": 0.35, "harvey": 0.02, "sierra": 0.01, "cognition": 0.08,
    "workbuddy": 0.03, "codebuddy": 0.05, "qwenapp": 0.16,
    "operaai": 0.05, "dramawave": 0.05,
}

ANCH = [(59.0, 1), (25.0, 2), (14.0, 3), (2.96, 4), (1.58, 9), (0.706, 10)]


def parse_visits(label):
    if not label:
        return None
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*亿", label)
    if m:
        v = float(m.group(1))
        return v if v > 0 else None
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*万", label)
    if m:
        v = float(m.group(1)) / 10000.0
        return v if v > 0 else None
    return None


def traffic(p):
    g = p.get("growth") or []
    if g:
        v = parse_visits(g[-1].get("label"))
        if v:
            return v, "真值"
    if p["id"] in EST_TRAFFIC:
        return EST_TRAFFIC[p["id"]], "估算"
    return None, "无"


def est_rank(t):
    if not t:
        return 200
    ts = [a[0] for a in ANCH]
    lr = [math.log10(a[1]) for a in ANCH]
    if t >= ts[0]:
        return 1
    for i in range(len(ts) - 1):
        if ts[i] >= t >= ts[i + 1]:
            k = (lr[i + 1] - lr[i]) / (math.log10(ts[i + 1]) - math.log10(ts[i]))
            return max(1, round(10 ** (lr[i] + k * (math.log10(t) - math.log10(ts[i])))))
    k = (lr[-1] - lr[-2]) / (math.log10(ts[-1]) - math.log10(ts[-2]))
    return min(300, round(10 ** (lr[-1] + k * (math.log10(t) - math.log10(ts[-1])))))


def tier_heat(t):
    if not t: return 1
    if t >= 10: return 5
    if t >= 2: return 4
    if t >= 0.5: return 3
    if t >= 0.08: return 2
    return 1


def tier_rank(r):
    if r <= 3: return 5
    if r <= 10: return 4
    if r <= 30: return 3
    if r <= 100: return 2
    return 1


def fmt_visits(t):
    return ("约 %.1f 亿次/月" % t) if t >= 0.1 else ("约 %.0f 万次/月" % (t * 10000))


def main():
    d = json.load(io.open(INTEL, encoding="utf-8"))
    ps = d["products"] + d.get("newProducts", [])
    for p in ps:
        t, kind = traffic(p)
        p["heat"] = tier_heat(t)
        p["heatNote"] = fmt_visits(t) + ("（公开口径）" if kind == "真值" else "（估算）") if t else "无公开流量数据"
        if p["id"] in EXT:
            r = EXT[p["id"]]
            p["rank"], p["rankNo"], p["rankEst"] = tier_rank(r), r, False
            p["rankNote"] = "Similarweb AI 榜第 %d（2026-11）" % r
        else:
            r = est_rank(t)
            p["rank"], p["rankNo"], p["rankEst"] = tier_rank(r), r, True
            p["rankNote"] = "约第 %d 位（按流量估算）" % r
    io.open(INTEL, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1))
    for p in sorted(ps, key=lambda x: x["rankNo"]):
        print("%-4s %-26s 热%d 排%d  %s" % (p["id"], p["name"], p["heat"], p["rank"], p["rankNote"]))


if __name__ == "__main__":
    main()
