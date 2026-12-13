(function () {
const INTEL = window.INTEL || {};
const seedProducts = (INTEL.products || []).filter(function(p){ return (p.tier||"hot") !== "new"; })
                        .concat((INTEL.products || []).filter(function(p){ return (p.tier||"hot") === "new"; }));
const seedGuides = INTEL.guides || [];
const seedIdeas = INTEL.ideas || [];
const seedTech = INTEL.tech || [];
const CATEGORY_LABEL = (INTEL.labels||{}).CATEGORY_LABEL || {};
const PAY_LABEL = (INTEL.labels||{}).PAY_LABEL || {};
const ACCESS_LABEL = (INTEL.labels||{}).ACCESS_LABEL || {};
const SOURCE_TYPE_LABEL = (INTEL.labels||{}).SOURCE_TYPE_LABEL || {};
const GUIDE_TOPIC_LABEL = (INTEL.labels||{}).GUIDE_TOPIC_LABEL || {};
const TECH_DOMAIN_LABEL = (INTEL.labels||{}).TECH_DOMAIN_LABEL || {};

/* =====================================================================
 * 常量
 * ===================================================================== */

/* =====================================================================
 * 产品数据（真实产品，示例级整理；营收估值以公开披露为准）
 * ===================================================================== */

/* ===== 新增：最新 / 细分赛道产品（2026 年核实，tier="new"） ===== */

/* ===== AI 新想法（概念/未成型阶段，含多源信源） ===== */

/* ===== 玩法分享库（真实平台来源；链接为对应平台/官方页面） ===== */

/* ===== AI 技术拆解（日常高频功能 → 背后原理；每篇都附可点开的原文） ===== */

/* =====================================================================
 * 状态
 * ===================================================================== */
const STORE_KEY = "ai_board_v1_marks";
let state = { products: seedProducts, guides: seedGuides, ideas: seedIdeas, tech: seedTech, marks: {}, note: {} };
try {
  const raw = JSON.parse(localStorage.getItem(STORE_KEY) || "{}");
  state.marks = raw.marks || {};
  state.note = raw.note || {};
} catch (e) {}

/* 已读：localStorage 为主、cookie 兜底，读取取并集；写入只动单个 id，不清表 */
const READ_CK = "radar_read_v1";
function cookieReadIds() {
  try {
    const m = document.cookie.match(new RegExp("(?:^|; )" + READ_CK + "=([^;]*)"));
    return m ? (JSON.parse(decodeURIComponent(m[1])) || []) : [];
  } catch (e) { return []; }
}
function saveCookieRead() {
  try {
    const ids = Object.keys(state.marks).filter(k => state.marks[k].read);
    document.cookie = READ_CK + "=" + encodeURIComponent(JSON.stringify(ids)) + ";path=/;max-age=31536000;SameSite=Lax";
  } catch (e) {}
}
cookieReadIds().forEach(id => { state.marks[id] = Object.assign({}, state.marks[id] || {}, { read: true }); });
function saveState() { localStorage.setItem(STORE_KEY, JSON.stringify({ marks: state.marks, note: state.note })); saveCookieRead(); }
function markOf(id) { return state.marks[id] || {}; }
function setMark(id, patch) { state.marks[id] = Object.assign({}, markOf(id), patch); saveState(); render(); }
function setNote(id, text) { state.note[id] = text; saveState(); }

let currentView = "products";
let filters = {
  products: { tier:"all", category:"all", platform:"all", pay:"all", access:"all", status:"all" },
  guides:   { topic:"all", source:"all", sourceType:"all", status:"all" },
  ideas:    { kind:"all", status:"all" },
  tech:     { domain:"all", status:"all" }
};
let collapsed = {};
let readOpen = { products:false, guides:false, ideas:false, tech:false };

/* =====================================================================
 * 排序 / 筛选
 * ===================================================================== */
function sortProducts(list) {
  return [...list].sort((a, b) => {
    const ma = markOf(a.id), mb = markOf(b.id);
    const hotA = a.updates.some(u => u.hot && !ma.readUpdate);
    const hotB = b.updates.some(u => u.hot && !mb.readUpdate);
    if (ma.pin !== mb.pin) return ma.pin ? -1 : 1;
    if (hotA !== hotB) return hotA ? -1 : 1;
    if (!!ma.tried !== !!mb.tried) return ma.tried ? 1 : -1;
    if ((ma.like || ma.star) !== (mb.like || mb.star)) return (mb.like || mb.star) ? 1 : -1;
    return 0;
  });
}
function sortGuides(list) {
  const order = { public:0, login:1, restrict:2 };
  return [...list].sort((a, b) => {
    const ma = markOf(a.id), mb = markOf(b.id);
    const sa = ma.like ? 2 : (ma.star ? 1 : 0), sb = mb.like ? 2 : (mb.star ? 1 : 0);
    if (sa !== sb) return sb - sa;
    if (!!ma.read !== !!mb.read) return ma.read ? 1 : -1;
    return order[a.sourceType] - order[b.sourceType];
  });
}
function filterProducts(list) {
  const f = filters.products;
  return list.filter(p => {
    const m = markOf(p.id);
    const tier = p.tier || "hot";
    if (f.tier !== "all" && tier !== f.tier) return false;
    if (f.category !== "all" && p.category !== f.category) return false;
    if (f.platform === "web" && !p.web) return false;
    if (f.platform === "ios" && !p.ios) return false;
    if (f.platform === "android" && !p.android) return false;
    if (f.pay !== "all" && p.pay !== f.pay) return false;
    if (f.access !== "all" && p.access !== f.access) return false;
    if (f.status === "tried" && !m.tried) return false;
    if (f.status === "untried" && m.tried) return false;
    if (f.status === "fav" && !(m.like || m.star)) return false;
    if (f.status === "hot" && !p.updates.some(u => u.hot && !m.readUpdate)) return false;
    return true;
  });
}
function filterGuides(list) {
  const f = filters.guides;
  return list.filter(g => {
    const m = markOf(g.id);
    if (f.topic !== "all" && g.topic !== f.topic) return false;
    if (f.source !== "all" && g.source !== f.source) return false;
    if (f.sourceType !== "all" && g.sourceType !== f.sourceType) return false;
    if (f.status === "read" && !m.read) return false;
    if (f.status === "unread" && m.read) return false;
    if (f.status === "fav" && !(m.like || m.star)) return false;
    return true;
  });
}

function sortTech(list) {
  return [...list].sort((a, b) => {
    const ma = markOf(a.id), mb = markOf(b.id);
    if (ma.pin !== mb.pin) return ma.pin ? -1 : 1;
    const sa = ma.like ? 2 : (ma.star ? 1 : 0), sb = mb.like ? 2 : (mb.star ? 1 : 0);
    if (sa !== sb) return sb - sa;
    if (!!ma.read !== !!mb.read) return ma.read ? 1 : -1;
    return 0;
  });
}
function filterTech(list) {
  const f = filters.tech;
  return list.filter(x => {
    const m = markOf(x.id);
    if (f.domain !== "all" && x.domain !== f.domain) return false;
    if (f.status === "read" && !m.read) return false;
    if (f.status === "unread" && m.read) return false;
    if (f.status === "fav" && !(m.like || m.star)) return false;
    return true;
  });
}

/* =====================================================================
 * 渲染：筛选栏
 * ===================================================================== */
function renderFilterBar() {
  const bar = document.getElementById("rFilterBar");
  let html = "";
  if (currentView === "products") {
    const f = filters.products;
    html += group("板块", [["all","全部"],["hot","热门精选"],["new","最新新锐"]], f.tier, "tier");
    html += group("品类", [["all","全部"], ...Object.entries(CATEGORY_LABEL)], f.category, "category");
    html += group("平台", [["all","全部"],["web","Web 优先"],["ios","iOS"],["android","Android"]], f.platform, "platform", "more");
    html += group("付费", [["all","全部"], ...Object.entries(PAY_LABEL)], f.pay, "pay", "more");
    html += group("可达性", [["all","全部"], ...Object.entries(ACCESS_LABEL)], f.access, "access", "more");
    html += group("个人状态", [["all","全部"],["untried","未体验"],["tried","已体验"],["fav","收藏/喜欢"],["hot","有热议更新"]], f.status, "status", "more");
    html += `<button class="more-toggle" id="rMoreBtn">更多筛选（平台 / 付费 / 可达性 / 状态）</button>`;
  } else if (currentView === "guides") {
    const f = filters.guides;
    html += group("主题", [["all","全部"], ...Object.entries(GUIDE_TOPIC_LABEL)], f.topic, "topic");
    html += group("来源平台", [["all","全部"],["抖音","抖音"],["小红书","小红书"],["知乎","知乎"],["微博","微博"],["B 站","B 站"],["微信公众号","公众号"]], f.source, "source");
    html += group("可见性", [["all","全部"], ...Object.entries(SOURCE_TYPE_LABEL)], f.sourceType, "sourceType");
    html += group("阅读状态", [["all","全部"],["unread","未读"],["read","已读"],["fav","收藏/喜欢"]], f.status, "status");
  } else if (currentView === "ideas") {
    const f = filters.ideas;
    html += group("形态", [["all","全部"],["软件","软件"],["软硬结合","软硬结合"]], f.kind, "kind");
    html += group("个人状态", [["all","全部"],["unread","未读"],["read","已读"],["fav","收藏/喜欢"]], f.status, "status");
  } else if (currentView === "tech") {
    const f = filters.tech;
    html += group("原理分类", [["all","全部"], ...Object.entries(TECH_DOMAIN_LABEL)], f.domain, "domain");
    html += group("个人状态", [["all","全部"],["unread","未读"],["read","已读"],["fav","收藏/喜欢"]], f.status, "status");
  } else {
    html = '<div class="field">聚合视图：仅展示你点过喜欢或收藏的条目。</div>';
  }
  bar.innerHTML = html;
  const moreBtn = document.getElementById("rMoreBtn");
  if (moreBtn) moreBtn.onclick = () => {
    bar.classList.toggle("open");
    moreBtn.textContent = bar.classList.contains("open") ? "收起筛选" : "更多筛选（平台 / 付费 / 可达性 / 状态）";
  };
  bar.querySelectorAll(".chip").forEach(chip => {
    chip.onclick = () => {
      const bucket = filters[currentView] || filters.products;
      bucket[chip.dataset.key] = chip.dataset.val;
      render();
    };
  });
}
function group(label, options, current, key, extra) {
  const chips = options.map(([v, t]) => `<span class="chip ${current === v ? "on" : ""}" data-key="${key}" data-val="${v}">${t}</span>`).join("");
  return `<div class="filter-group${extra ? " " + extra : ""}"><span class="filter-label">${label}</span><div class="filter-chips">${chips}</div></div>`;
}

/* =====================================================================
 * 渲染：列表
 * ===================================================================== */
/* 列表头部：未读/共 + 全部标为已读（作用于当前筛选可见的条目） */
let markAllIds = [];
function setReadHint(hint, base, list) {
  const unread = list.filter(x => !markOf(x.id).read).length;
  markAllIds = list.map(x => x.id);
  hint.innerHTML = `${base}<span class="read-count">未读 ${unread} / 共 ${list.length}</span><button class="read-all" id="markAllBtn">全部标为已读</button>`;
  const btn = document.getElementById("markAllBtn");
  if (btn) btn.onclick = () => {
    if (!confirm(`把当前 ${markAllIds.length} 条全部标为已读？`)) return;
    markAllIds.forEach(id => { state.marks[id] = Object.assign({}, state.marks[id] || {}, { read: true }); });
    saveState(); render();
  };
}

function render() {
  renderFilterBar();
  const grid = document.getElementById("rGrid");
  grid.dataset.view = currentView;
  const hint = document.getElementById("rSortHint");

  if (currentView === "products") {
    const nNew = state.products.filter(p => (p.tier || "hot") === "new").length;
    const base = `共 ${state.products.length} 款（热门精选 ${state.products.length - nNew} / 最新新锐 ${nNew}）。排序：置顶 → 有热议未读更新 → 未体验 → 已体验下沉。`;
    const list = sortProducts(filterProducts(state.products));
    setReadHint(hint, base, list);
    grid.innerHTML = list.length ? foldList("products", list, productCard) : emptyHtml();
    bindFolds(); bindProductCards();
  } else if (currentView === "guides") {
    const base = "排序：喜欢 → 收藏 → 未读 → 公开免登录优先；已读下沉。";
    const list = sortGuides(filterGuides(state.guides));
    setReadHint(hint, base, list);
    grid.innerHTML = list.length ? foldList("guides", list, guideCard) : emptyHtml();
    bindFolds(); bindGuideCards();
  } else if (currentView === "ideas") {
    const base = "排序：收藏 → 未读 → 已读下沉；每条都带多平台信源，点开看完整论证。";
    const list = sortIdeas(filterIdeas(state.ideas));
    setReadHint(hint, base, list);
    grid.innerHTML = list.length ? foldList("ideas", list, ideaCard) : emptyHtml();
    bindFolds(); bindIdeaCards();
  } else if (currentView === "tech") {
    const base = "排序：置顶 → 收藏/喜欢 → 未读 → 已读下沉。每条都从日常在用的功能讲起，先讲现象，再讲原理，末尾附原文可点开。";
    const list = sortTech(filterTech(state.tech));
    setReadHint(hint, base, list);
    grid.innerHTML = list.length ? foldList("tech", list, techCard) : emptyHtml();
    bindFolds(); bindTechCards();
  } else {
    hint.textContent = "聚合视图：仅展示你点过喜欢或收藏的条目。";
    markAllIds = [];
    const fp = state.products.filter(p => { const m = markOf(p.id); return m.like || m.star; });
    const fg = state.guides.filter(g => { const m = markOf(g.id); return m.like || m.star; });
    const fi = state.ideas.filter(x => { const m = markOf(x.id); return m.like || m.star; });
    const ft = state.tech.filter(x => { const m = markOf(x.id); return m.like || m.star; });
    grid.innerHTML =
      `<div style="grid-column:1/-1;font-weight:600;font-size:14px;margin-top:4px;">产品（${fp.length}）</div>` +
      (fp.length ? fp.map(productCard).join("") : `<div class="empty" style="grid-column:1/-1;">暂无收藏的产品</div>`) +
      `<div style="grid-column:1/-1;font-weight:600;font-size:14px;margin-top:12px;">玩法（${fg.length}）</div>` +
      (fg.length ? fg.map(guideCard).join("") : `<div class="empty" style="grid-column:1/-1;">暂无收藏的玩法</div>`) +
      `<div style="grid-column:1/-1;font-weight:600;font-size:14px;margin-top:12px;">新想法（${fi.length}）</div>` +
      (fi.length ? fi.map(ideaCard).join("") : `<div class="empty" style="grid-column:1/-1;">暂无收藏的想法</div>`) +
      `<div style="grid-column:1/-1;font-weight:600;font-size:14px;margin-top:12px;">技术拆解（${ft.length}）</div>` +
      (ft.length ? ft.map(techCard).join("") : `<div class="empty" style="grid-column:1/-1;">暂无收藏的拆解</div>`);
    bindProductCards(); bindGuideCards(); bindIdeaCards(); bindTechCards();
  }
}
function emptyHtml() { return `<div class="empty">当前筛选下没有条目</div>`; }

/* 未读在上，已读收进折叠块（默认收起，点标题展开） */
function foldList(view, list, cardFn) {
  const unread = list.filter(x => !markOf(x.id).read);
  const read = list.filter(x => markOf(x.id).read);
  let h = unread.length ? unread.map(cardFn).join("") : `<div class="empty" style="grid-column:1/-1;">没有未读条目</div>`;
  if (read.length) {
    h += `<div class="read-fold${readOpen[view] ? " open" : ""}">
      <button class="read-fold-head" data-fold="${view}">
        <span>已读 · ${read.length} 条</span>
        <span class="read-fold-caret">${readOpen[view] ? "收起" : "展开"}</span>
      </button>
      <div class="read-fold-body">${read.map(cardFn).join("")}</div>
    </div>`;
  }
  return h;
}
function bindFolds() {
  document.querySelectorAll(".read-fold-head").forEach(btn => {
    btn.onclick = () => { readOpen[btn.dataset.fold] = !readOpen[btn.dataset.fold]; render(); };
  });
}


function logoHtml(p, cls) {
  const bg = p.bg ? ` style="background:${p.bg};color:#fff;"` : "";
  const img = p.bg ? "" : `<img src="assets/${p.id}.png" alt="${p.name}" loading="lazy" onerror="this.remove()">`;
  return `<div class="${cls}"${bg}>${img}<span>${p.logoText}</span></div>`;
}

function meterCells(level, kind){
  let out = "";
  for(let i=1;i<=5;i++) out += `<i class="mb${i<=level?" on":""} ${kind}"></i>`;
  return out;
}

function meterRow(p){
  return `<div class="meters">
      <div class="meter" title="热度：${p.heatNote||""}"><span class="meter-k">热度</span><span class="meter-b">${meterCells(p.heat,"heat")}</span></div>
      <div class="meter" title="排名：${p.rankNote||""}"><span class="meter-k">排名</span><span class="meter-b">${meterCells(p.rank,"rank")}</span></div>
    </div>`;
}

/* 卡片右上角的阅读状态：未读可一键标已读，已读点一下退回未读 */
function readChip(m, cls) {
  return m.read
    ? `<span class="tag lock read-badge${cls || ""}" data-act="unread" title="点一下回到未读">已读</span>`
    : `<span class="tag read-tog${cls || ""}" data-act="read" title="标为已读">未读</span>`;
}
function productCard(p) {
  const m = markOf(p.id);
  const hasBadge = p.updates.some(u => u.hot && !m.readUpdate && String(u.time) >= "2026-09");
  const payTag = p.pay === "free" ? `<span class="tag free">${PAY_LABEL[p.pay]}</span>` : `<span class="tag paid">${PAY_LABEL[p.pay]}</span>`;
  const platforms = [p.web && "Web", p.ios && "iOS", p.android && "Android"].filter(Boolean).join(" / ");
  return `
  <div class="card" data-id="${p.id}" data-type="product">
    ${m.pin ? `<span class="pin-flag">📌 置顶</span>` : ""}

    <div class="card-topline">
      ${hasBadge ? `<span class="badge-dot rb-static" title="有未读热议更新"></span>` : ""}
      ${meterRow(p)}
      ${readChip(m, " rb-static")}
    </div>
    <div class="card-top">
      ${logoHtml(p, "logo-box")}
      <div class="card-head">
        <div class="card-title">${p.name}</div>
        <div class="tag-cluster">${payTag}<span class="tag">${ACCESS_LABEL[p.access]}</span>${platforms ? `<span class="tag">${platforms}</span>` : ""}</div>
      </div>
    </div>
    <div class="card-blurb prod-blurb">${p.blurb || CATEGORY_LABEL[p.category]}</div>
    <div class="actions">
      <button class="btn ${m.pin ? "on" : ""}" data-act="pin">置顶</button>
      <button class="btn ${m.like ? "on" : ""}" data-act="like">喜欢</button>
      <button class="btn ${m.star ? "on" : ""}" data-act="star">收藏</button>
      <button class="btn ${m.tried ? "on" : ""}" data-act="tried">已体验</button>
      <span class="card-more" data-act="detail">详情 →</span>
    </div>
  </div>`;
}

function guideCard(g) {
  const m = markOf(g.id);
  const stTag = `<span class="tag ${g.sourceType === "public" ? "free" : g.sourceType === "restrict" ? "lock" : "paid"}">${SOURCE_TYPE_LABEL[g.sourceType]}</span>`;
  const cover = g.coverUrl
    ? `<div class="cover"><img src="${g.coverUrl}" alt="${g.title}" loading="lazy" onerror="this.parentNode.classList.add('cover-text');this.remove()"></div>`
    : `<div class="cover cover-text"><span class="cover-topic">${GUIDE_TOPIC_LABEL[g.topic]}</span><span class="cover-mark">AI</span></div>`;
  return `
  <div class="card guide-card" data-id="${g.id}">
    ${readChip(m)}
    ${cover}
    <div class="card-title">${g.title}</div>
    <div class="card-blurb">${g.intro || g.summary}</div>
    <div class="tag-row"><span class="tag">${g.source}</span>${stTag}<span class="tag">${GUIDE_TOPIC_LABEL[g.topic]}</span></div>
    <div class="actions">
      <button class="btn ${m.like ? "on" : ""}" data-act="like">喜欢</button>
      <button class="btn ${m.star ? "on" : ""}" data-act="star">收藏</button>
      <a class="link-out guide-open" data-act="open" href="${g.link}" target="_blank" rel="noopener">打开原文 ↗</a>
    </div>
  </div>`;
}

/* =====================================================================
 * 卡片事件（产品卡片无 hover 浮层）
 * ===================================================================== */
function bindProductCards() {
  document.querySelectorAll('.card[data-type="product"]').forEach(card => {
    const id = card.dataset.id;
    card.onclick = (e) => { if (!e.target.closest("button") && !e.target.closest(".read-badge") && !e.target.closest(".read-tog")) goDetail(id); };
    card.querySelectorAll("button, .read-badge, .read-tog").forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        const act = btn.dataset.act;
        if (act === "pin") setMark(id, { pin: !markOf(id).pin });
        else if (act === "like") setMark(id, { like: !markOf(id).like });
        else if (act === "star") setMark(id, { star: !markOf(id).star });
        else if (act === "tried") setMark(id, { tried: !markOf(id).tried });
        else if (act === "detail") goDetail(id);
        else if (act === "unread") setMark(id, { read: false });
        else if (act === "read") setMark(id, { read: true });
      };
    });
  });
}
function bindGuideCards() {
  document.querySelectorAll('.card[data-id]').forEach(card => {
    if (card.dataset.type === "product" || card.dataset.type === "idea" || card.dataset.type === "tech") return;
    const id = card.dataset.id;
    card.querySelectorAll("button, .read-badge, .read-tog").forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        const act = btn.dataset.act;
        if (act === "like") setMark(id, { like: !markOf(id).like });
        else if (act === "star") setMark(id, { star: !markOf(id).star });
        else if (act === "unread") setMark(id, { read: false });
        else if (act === "read") setMark(id, { read: true });
        else if (act === "open") { setMark(id, { read: true }); openGuide(id); }
      };
    });
    const link = card.querySelector(".guide-open");
    if (link) card.onclick = (e) => {
      if (e.target.closest("button") || e.target.closest("a") || e.target.closest(".read-badge") || e.target.closest(".read-tog")) return;
      openGuide(id);
    };
  });
}
/* 玩法卡不再用 hover 浮窗，简介直接写在卡里 */

/* =====================================================================
 * 详情页
 * ===================================================================== */

/* =====================================================================
 * AI 新想法：排序 / 筛选 / 卡片
 * ===================================================================== */
function sortIdeas(list) {
  return [...list].sort((a, b) => {
    const ma = markOf(a.id), mb = markOf(b.id);
    if (ma.pin !== mb.pin) return ma.pin ? -1 : 1;
    const sa = ma.like ? 2 : (ma.star ? 1 : 0), sb = mb.like ? 2 : (mb.star ? 1 : 0);
    if (sa !== sb) return sb - sa;
    if (!!ma.read !== !!mb.read) return ma.read ? 1 : -1;
    return 0;
  });
}
function filterIdeas(list) {
  const f = filters.ideas;
  return list.filter(x => {
    const m = markOf(x.id);
    if (f.kind !== "all" && x.kind !== f.kind) return false;
    if (f.status === "read" && !m.read) return false;
    if (f.status === "unread" && m.read) return false;
    if (f.status === "fav" && !(m.like || m.star)) return false;
    return true;
  });
}
function ideaCard(x) {
  const m = markOf(x.id);
  return `
  <div class="card idea-card" data-id="${x.id}" data-type="idea">
    ${m.pin ? `<span class="pin-flag">📌 置顶</span>` : ""}
    ${readChip(m)}
    <div class="idea-title">${x.title}</div>
    <div class="idea-hook">${x.hook}</div>
    <div class="idea-brief">${x.heat} · ${x.stage}</div>
    <div class="idea-src">${x.kind} · ${x.sources.length} 条信源（${x.sources.map(s => s.name.split("：")[0].slice(0, 10)).slice(0, 2).join(" / ")}）</div>
    <div class="actions">
      <button class="btn ${m.pin ? "on" : ""}" data-act="pin">置顶</button>
      <button class="btn ${m.like ? "on" : ""}" data-act="like">喜欢</button>
      <button class="btn ${m.star ? "on" : ""}" data-act="star">收藏</button>
      <span class="card-more" data-act="detail">看想法详情 →</span>
    </div>
  </div>`;
}
function bindIdeaCards() {
  document.querySelectorAll('.card[data-type="idea"]').forEach(card => {
    const id = card.dataset.id;
    card.onclick = (e) => { if (!e.target.closest("button") && !e.target.closest(".read-badge") && !e.target.closest(".read-tog")) goIdea(id); };
    card.querySelectorAll("button, .read-badge, .read-tog").forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        const act = btn.dataset.act;
        if (act === "pin") setMark(id, { pin: !markOf(id).pin });
        else if (act === "like") setMark(id, { like: !markOf(id).like });
        else if (act === "star") setMark(id, { star: !markOf(id).star });
        else if (act === "read") setMark(id, { read: !markOf(id).read });
        else if (act === "detail") goIdea(id);
      };
    });
  });
}
function goIdea(id) { setMark(id, { read: true }); location.hash = "#/radar/i/" + id; }

function renderIdeaDetail(id) {
  const x = state.ideas.find(v => v.id === id);
  if (!x) { location.hash = "#/radar/ideas"; return; }
  const m = markOf(id);
  const srcHtml = x.sources.map(s =>
    `<a class="src-item" href="${s.url}" target="_blank" rel="noopener"><span class="src-badge">${s.type}</span><span class="src-name">${s.name}</span><span class="src-go">打开 ↗</span></a>`
  ).join("");
  const sec = (title, body) => `
    <div class="section"><div class="section-head"><span class="section-title">${title}</span></div><div class="section-body">${body}</div></div>`;
  const article = `
    <div class="section">
      <div class="section-body article-body">
        ${x.points.map((pt, i) => `<p class="${i === 0 ? "art-lead" : ""}">${pt}</p>`).join("")}
        <p><span class="art-in">为什么现在被密集讨论。</span>${x.why}</p>
        <p><span class="art-in">谁在关注、他们想解决什么。</span>${x.audience}</p>
        <p><span class="art-in">落地的卡点在哪。</span>${x.blockers}</p>
      </div>
    </div>`;
  document.getElementById("rDetail").innerHTML = `
    <div class="hero idea-detail">
      <div class="hero-top">
        <div class="hero-main">
          <div class="hero-name">${x.title}</div>
          <div class="hero-sub">${x.hook}</div>
          <div class="tag-row">
            <span class="tag">${x.kind}</span>
            <span class="tag hot">${x.heat}</span>
            <span class="tag">${x.stage}</span>
          </div>
        </div>
        <div class="hero-links">
          <button class="btn-lg ${m.pin ? "on" : ""}" data-imark="pin">📌 置顶</button>
          <button class="btn-lg ${m.like ? "on" : ""}" data-imark="like">喜欢</button>
          <button class="btn-lg ${m.star ? "on" : ""}" data-imark="star">收藏</button>
          <button class="btn-lg ${m.read ? "on" : ""}" data-imark="read">${m.read ? "已读" : "标记已读"}</button>
        </div>
      </div>
    </div>
    ${article}
    ${sec(`信源（${x.sources.length} 条，跨平台交叉验证）`, srcHtml + `<div class="growth-note">信源口径：均为公开可查的报道/报告/官方数据，链接可直接打开；判断为基于多源交叉的整理，不是单一媒体的转述。</div>`)}
    ${sec("我的笔记（仅本地保存）", `<textarea class="note-area" id="noteArea">${state.note[id] || ""}</textarea>`)}
  `;
  document.querySelectorAll("[data-imark]").forEach(btn => {
    btn.onclick = () => {
      const k = btn.dataset.imark;
      setMark(id, { [k]: !markOf(id)[k] });
      renderIdeaDetail(id);
    };
  });
  const note = document.getElementById("rNote");
  if (note) note.oninput = () => setNote(id, note.value);
}

function techCard(x) {
  const m = markOf(x.id);
  return `
  <div class="card tech-card" data-id="${x.id}" data-type="tech">
    ${m.pin ? `<span class="pin-flag">📌 置顶</span>` : ""}
    ${readChip(m)}
    <div class="tech-meta"><span class="dot-domain">${TECH_DOMAIN_LABEL[x.domain]}</span><span>${x.product}</span></div>
    <div class="tech-title">${x.title}</div>
    <div class="tech-hook">${x.hook}</div>
    <div class="tech-after">先讲现象，再讲<b>为什么能实现</b>；末尾 ${x.sources.length} 条原文可直接点开。</div>
    <div class="actions">
      <button class="btn ${m.pin ? "on" : ""}" data-act="pin">置顶</button>
      <button class="btn ${m.like ? "on" : ""}" data-act="like">喜欢</button>
      <button class="btn ${m.star ? "on" : ""}" data-act="star">收藏</button>
      <span class="card-more" data-act="detail">看原理 →</span>
    </div>
  </div>`;
}
function bindTechCards() {
  document.querySelectorAll('.card[data-type="tech"]').forEach(card => {
    const id = card.dataset.id;
    card.onclick = (e) => { if (!e.target.closest("button") && !e.target.closest(".read-badge") && !e.target.closest(".read-tog")) goTech(id); };
    card.querySelectorAll("button, .read-badge, .read-tog").forEach(btn => {
      btn.onclick = (e) => {
        e.stopPropagation();
        const act = btn.dataset.act;
        if (act === "pin") setMark(id, { pin: !markOf(id).pin });
        else if (act === "like") setMark(id, { like: !markOf(id).like });
        else if (act === "star") setMark(id, { star: !markOf(id).star });
        else if (act === "unread") setMark(id, { read: false });
        else if (act === "read") setMark(id, { read: true });
        else if (act === "detail") goTech(id);
      };
    });
  });
}
function goTech(id) { setMark(id, { read: true }); location.hash = "#/radar/t/" + id; }

function renderTechDetail(id) {
  const x = state.tech.find(v => v.id === id);
  if (!x) { location.hash = "#/radar/tech"; return; }
  const m = markOf(id);
  const srcHtml = x.sources.map(s =>
    `<a class="src-item" href="${s.url}" target="_blank" rel="noopener"><span class="src-badge">${s.type}</span><span class="src-name">${s.name}</span><span class="src-go">打开原文 ↗</span></a>`
  ).join("");
  const sec = (title, body) => `
    <div class="section"><div class="section-head"><span class="section-title">${title}</span></div><div class="section-body">${body}</div></div>`;
  const article = `
    <div class="section">
      <div class="section-body article-body">
        <p class="art-lead">${x.lead}</p>
        <p><span class="art-in">为什么会这样。</span>${x.why}</p>
        ${x.how.map(t => `<p>${t}</p>`).join("")}
        <p><span class="art-in">怎么自己验证这个判断。</span>${x.verify}</p>
      </div>
    </div>`;
  document.getElementById("rDetail").innerHTML = `
    <div class="hero idea-detail">
      <div class="hero-top">
        <div class="hero-main">
          <div class="hero-name">${x.title}</div>
          <div class="hero-sub">${x.hook}</div>
          <div class="tag-row">
            <span class="tag">${TECH_DOMAIN_LABEL[x.domain]}</span>
            <span class="tag">${x.product}</span>
            <span class="tag">${x.sources.length} 条原文</span>
          </div>
        </div>
        <div class="hero-links">
          <button class="btn-lg ${m.pin ? "on" : ""}" data-imark="pin">📌 置顶</button>
          <button class="btn-lg ${m.like ? "on" : ""}" data-imark="like">喜欢</button>
          <button class="btn-lg ${m.star ? "on" : ""}" data-imark="star">收藏</button>
          <button class="btn-lg ${m.read ? "on" : ""}" data-imark="read">${m.read ? "已读" : "标记已读"}</button>
        </div>
      </div>
    </div>
    ${article}
    ${sec(`原文（${x.sources.length} 条，可直接点开）`, srcHtml + `<div class="tech-src-note">原文口径：官方文档与论文原文，链接均为公开可访问页面；正文为通俗转述，术语已尽量替换成日常说法，想看严谨表述请点原文。</div>`)}
    ${sec("我的笔记（仅本地保存）", `<textarea class="note-area" id="noteArea">${state.note[id] || ""}</textarea>`)}
  `;
  document.querySelectorAll("[data-imark]").forEach(btn => {
    btn.onclick = () => {
      const k = btn.dataset.imark;
      setMark(id, { [k]: !markOf(id)[k] });
      renderTechDetail(id);
    };
  });
  const note = document.getElementById("rNote");
  if (note) note.oninput = () => setNote(id, note.value);
}

function goDetail(id) { setMark(id, { read: true }); location.hash = "#/radar/p/" + id; }
function lastGrowthLabel(p) {
  const labs = (p.growth || []).map(g => g.label).filter(l => l && l !== "—");
  return labs.length ? labs[labs.length - 1] : "无公开数据";
}

function renderDetail(id) {
  const p = state.products.find(x => x.id === id);
  if (!p) { location.hash = "#/radar/products"; return; }
  const m = markOf(id);
  if (p.updates.some(u => u.hot) && !m.readUpdate) setMark(id, { readUpdate: true });

  const maxV = Math.max(...p.growth.map(g => g.v));
  const bars = p.growth.map((g, i) => `
    <div class="growth-col">
      <span class="growth-val">${g.label || g.v}</span>
      <span class="growth-bar ${i === p.growth.length - 1 ? "cur" : ""}" style="height:${Math.round(g.v / maxV * 100)}px;"></span>
    </div>`).join("");
  const months = p.growth.map(g => `<span class="growth-month">${g.m}</span>`).join("");

  const featuresHtml = p.features.map((f, i) => `
    <div class="feat-item">
      <div class="feat-name"><span class="feat-no">${i + 1}</span><span>${f.name}</span></div>
      ${f.desc ? `<div class="feat-desc">${f.desc}</div>` : ""}
      <ul class="feat-mods">${f.modules.map(mod => `<li>${mod}</li>`).join("")}</ul>
    </div>`).join("");

  const updates = [...p.updates].sort((a, b) => (a.time < b.time ? 1 : -1));
  const timeline = updates.length ? updates.map(u => `
    <div class="tl-item">
      <span class="tl-dot ${u.hot ? "hot" : ""}"></span>
      <div class="tl-time">${u.time} ${u.hot ? '<span class="tag hot">热议</span>' : ""}</div>
      <div class="tl-title">${u.title}</div>
      <div class="tl-body">${u.content}</div>
      ${u.changes && u.changes.length ? `<ul class="tl-changes">${u.changes.map(c => `<li>${c}</li>`).join("")}</ul>` : ""}
      ${u.feedback ? `<div class="tl-feedback">${u.feedback}</div>` : ""}
      ${u.compare ? `<div class="tl-compare">${u.compare}</div>` : ""}
      ${u.source ? `<div style="margin-top:6px;"><a class="link-out" href="${u.source}" target="_blank" rel="noopener">查看来源</a></div>` : ""}
    </div>`).join("") : `<div class="field">暂无更新记录</div>`;

  const platforms = [p.web && "Web", p.ios && "iOS", p.android && "Android"].filter(Boolean).join(" / ");

  const sec = (key, title, body) => `
    <div class="section ${collapsed[key] ? "collapsed" : ""}" data-sec="${key}">
      <div class="section-head" data-toggle="${key}">
        <span class="section-title">${title}</span>
        <span class="section-toggle">${collapsed[key] ? "展开 ▾" : "收起 ▴"}</span>
      </div>
      <div class="section-body">${body}</div>
    </div>`;

  document.getElementById("rDetail").innerHTML = `
    <div class="hero">
      <div class="hero-top">
        ${logoHtml(p, "hero-logo")}
        <div class="hero-main">
          <div class="hero-name">${p.name}</div>
          <div class="hero-sub">${p.company}　·　${CATEGORY_LABEL[p.category]}</div>
          <div class="hero-meters">
            <span class="hm-item"><span class="meter-k">热度</span><span class="meter-b">${meterCells(p.heat,"heat")}</span><span class="hm-note">${p.heatNote||""}</span></span>
            <span class="hm-item"><span class="meter-k">排名</span><span class="meter-b">${meterCells(p.rank,"rank")}</span><span class="hm-note">${p.rankNote||""}${p.rankEst?"（估算）":""}</span></span>
          </div>
          <div class="tag-row">
            <span class="tag">${PAY_LABEL[p.pay]}</span>
            <span class="tag">${ACCESS_LABEL[p.access]}</span>
            <span class="tag">${platforms}</span>
            ${m.tried ? '<span class="tag free">已体验</span>' : ""}
            ${(m.like || m.star) ? '<span class="tag paid">已收藏</span>' : ""}
            ${m.pin ? '<span class="tag hot">已置顶</span>' : ""}
          </div>
        </div>
        <div class="hero-links">
          <button class="btn-lg ${m.pin ? "on" : ""}" data-mark="pin">📌 置顶</button>
          <button class="btn-lg ${m.like ? "on" : ""}" data-mark="like">喜欢</button>
          <button class="btn-lg ${m.star ? "on" : ""}" data-mark="star">收藏</button>
          <button class="btn-lg ${m.tried ? "on" : ""}" data-mark="tried">已体验</button>
          <a class="btn-lg primary" href="${p.link}" target="_blank" rel="noopener">前往官网试用 ↗</a>
        </div>
      </div>

      <div class="kpi-row">
        <div class="kpi"><div class="kpi-label">收费模式</div><div class="kpi-value">${PAY_LABEL[p.pay]}</div></div>
        <div class="kpi"><div class="kpi-label">可达性</div><div class="kpi-value">${ACCESS_LABEL[p.access]}</div></div>
        <div class="kpi"><div class="kpi-label">最新增长数据</div><div class="kpi-value">${lastGrowthLabel(p)}</div></div>
        <div class="kpi"><div class="kpi-label">更新记录</div><div class="kpi-value">${p.updates.length} 条</div></div>
      </div>
    </div>

    ${sec("profile", "产品档案（简介 / 公司背景 / 客群需求 / 收费 / 盈利）", `
      <div class="profile-box">
        <div class="pf-item"><div class="pf-label">产品简介</div><div class="pf-text">${p.desc}</div></div>
        <div class="pf-item"><div class="pf-label">公司背景</div><div class="pf-text">${p.companyBg}</div></div>
        <div class="pf-item"><div class="pf-label">服务客群与需求</div><div class="pf-text">服务人群：${p.crowd}<br>解决需求：${p.need}</div></div>
        <div class="pf-item"><div class="pf-label">收费模式</div><div class="pf-text">${p.pricing}</div></div>
        <div class="pf-item"><div class="pf-label">盈利规模 / 估值</div><div class="pf-text">${p.revenue}</div></div>
      </div>`)}

    ${sec("features", "核心功能（逐项拆解）", featuresHtml)}

    ${sec("growth", "近 3 个月增长趋势", `
      <div class="growth-chart">${bars}</div>
      <div class="growth-month-row">${months}</div>
      <div class="growth-note">${p.growthNote}</div>`)}

    ${sec("competitive", "行业定位与竞争优势", `<div>${p.competitive}</div>`)}

    <div class="section" data-sec="updates">
      <div class="section-head" data-toggle="updates">
        <span class="section-title">重大更新记录（倒序，共 ${p.updates.length} 条）</span>
        <span class="section-toggle">${collapsed["updates"] ? "展开 ▾" : "收起 ▴"}</span>
      </div>
      <div class="section-body"><div class="timeline">${timeline}</div></div>
    </div>

    <div class="section">
      <div class="section-head"><span class="section-title">我的体验笔记（仅本地保存）</span></div>
      <div class="section-body"><textarea class="note-area" id="noteArea">${state.note[id] || ""}</textarea></div>
    </div>
  `;

  document.querySelectorAll("[data-toggle]").forEach(head => {
    head.onclick = () => {
      const key = head.dataset.toggle;
      collapsed[key] = !collapsed[key];
      head.closest(".section").classList.toggle("collapsed", collapsed[key]);
      head.querySelector(".section-toggle").textContent = collapsed[key] ? "展开 ▾" : "收起 ▴";
    };
  });
  document.querySelectorAll("[data-mark]").forEach(btn => {
    btn.onclick = () => {
      const k = btn.dataset.mark;
      setMark(id, { [k]: !markOf(id)[k] });
      renderDetail(id);
    };
  });
  const note = document.getElementById("rNote");
  if (note) note.oninput = () => setNote(id, note.value);
}

/* =====================================================================
 * 玩法弹窗
 * ===================================================================== */
const mask = document.getElementById("rModalMask");
const modalBody = document.getElementById("rModalBody");
function openGuide(id) {
  const g = state.guides.find(x => x.id === id);
  const m = markOf(id);
  setMark(id, { read: true });
  modalBody.innerHTML = `
    <div class="modal-head">
      <div>
        <h3>${g.title}</h3>
        <div class="tag-row" style="margin-top:6px;">
          <span class="tag">${g.source}</span>
          <span class="tag">${SOURCE_TYPE_LABEL[g.sourceType]}</span>
          <span class="tag">${GUIDE_TOPIC_LABEL[g.topic]}</span>
        </div>
      </div>
      <span class="modal-close" data-close>×</span>
    </div>
    <section><h4>内容摘要</h4><div class="field">${g.summary}</div></section>
    <section>
      <h4>个人标记</h4>
      <div class="actions">
        <button class="btn ${m.like ? "on" : ""}" data-mk="like">喜欢</button>
        <button class="btn ${m.star ? "on" : ""}" data-mk="star">收藏</button>
        <button class="btn on" data-mk="read">已读</button>
      </div>
    </section>
    <section><h4>我的笔记（仅本地保存）</h4><textarea class="note-area" id="noteArea">${state.note[id] || ""}</textarea></section>
    <section><a class="btn primary" href="${g.link}" target="_blank" rel="noopener">前往原文 ↗</a></section>
  `;
  modalBody.querySelectorAll("[data-close]").forEach(el => el.onclick = () => mask.classList.remove("show"));
  modalBody.querySelectorAll("[data-mk]").forEach(btn => {
    btn.onclick = () => {
      const k = btn.dataset.mk;
      setMark(id, { [k]: !markOf(id)[k] });
      const fresh = markOf(id);
      modalBody.querySelectorAll("[data-mk]").forEach(b => b.classList.toggle("on", !!fresh[b.dataset.mk]));
    };
  });
  const note = document.getElementById("rNote");
  if (note) note.oninput = () => setNote(id, note.value);
  mask.classList.add("show");
}
mask.onclick = (e) => { if (e.target === mask) mask.classList.remove("show"); };
document.addEventListener("keydown", e => { if (e.key === "Escape") mask.classList.remove("show"); });

/* =====================================================================
 * 路由
 * ===================================================================== */
function route() {
  const hash = (location.hash||"").replace(/^#\/radar\/?/, "") || "products";
  const listPage = document.getElementById("rListPage");
  const detailPage = document.getElementById("rDetailPage");

  const pMatch = hash.match(/^p\/(.+)$/);
  if (pMatch) {
    listPage.style.display = "none";
    detailPage.classList.add("show");
    const back2 = document.getElementById("rBack");
    back2.textContent = "← 返回产品库";
    back2.dataset.back = "products";
    renderDetail(pMatch[1]);
    window.scrollTo(0, 0);
    return;
  }
  const iMatch = hash.match(/^i\/(.+)$/);
  if (iMatch) {
    listPage.style.display = "none";
    detailPage.classList.add("show");
    const back = document.getElementById("rBack");
    back.textContent = "← 返回 AI 新想法";
    back.dataset.back = "ideas";
    renderIdeaDetail(iMatch[1]);
    window.scrollTo(0, 0);
    return;
  }
  const tMatch = hash.match(/^t\/(.+)$/);
  if (tMatch) {
    listPage.style.display = "none";
    detailPage.classList.add("show");
    const bt = document.getElementById("rBack");
    bt.textContent = "← 返回 AI 技术拆解";
    bt.dataset.back = "tech";
    renderTechDetail(tMatch[1]);
    window.scrollTo(0, 0);
    return;
  }
  detailPage.classList.remove("show");
  listPage.style.display = "block";

  const v = hash;
  currentView = ["products","guides","ideas","tech","favorites"].includes(v) ? v : "products";
  render();
}

window.RadarApp = { show: function () { route(); }, currentView: function () { return currentView; } };
})();