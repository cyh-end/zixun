# AGENTS.md · 资讯站（zixun）AI 开发入口

> 项目说明见 `README.md`，规则详版在 `01_规则/`。本文件只写 AI 每次开工必须遵守的东西。

## 1. 开工三件事

1. 读 `README.md` 与 `01_规则/04_任务编排.md`。
2. 跑 `python3 tools/verify.py` 看当前状态（数据能否解析、首页是否最新）。
3. 复述本次要动的范围，确认后再改。

## 2. 禁区（文件级，想动先停，问过再动）

- `data/records.jsonl`、`data/indicators.json`、`data/brief.json` → 唯一事实源。只按规则追加/整条替换，不许重写文件结构、不许批量重排、不许删历史条目（裁旧由 `tools/prune.py` 按 7 天规则做）。
- `01_规则/` 六个文件 → 人的决定，AI 不许自行修改；发现规则与实现冲突先报告。
- `tools/run_task.py` 的任务顺序与失败隔离段 → 每天自动跑，改错会静默坏且当天发现不了。
- `_headers` → 部署缓存配置，改了线上表现立刻变。
- `audio/`、`index.html` → 生成物，由 `tools/` 脚本产出，不手改。

三条通用守则：不许改测试凑绿；不许擅自加依赖（pip 也算）；动了没验证不许说完成。

## 3. 验证

- 任何改动后必跑：`python3 tools/verify.py`
- 涉及页面的改动，再加肉眼看一眼 `index.html` 与 `_headers` 是否仍匹配。
