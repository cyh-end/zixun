# zixun · 一个人的资讯站

每天自动抓取一批科技与商业方向的资讯，写成卡片，攒进一个页面，手机上随时能读。只给自己看，没有账号体系、没有分享、没有多用户。

## 页面长什么样

两个一级入口：**资讯** / **情报**，一个页面切换，不用开两个站。

- **资讯**：七个 tab —— 广告 / 投资 / 商业 / 大模型 / AI产品 / 制度 / 科技，外加「全部」。
- **情报**：四个板块 —— 产品库 / 玩法库 / AI 新想法 / AI 技术拆解，另有收藏视图。

- 投资、商业下面各挂二级筛选：软件 / 硬件 / 软硬结合，投资另有「上市」。
- 制度下面分 事件 与 指标，指标 tab 下方带一张数据表。
- 「今日核心」是可折叠模块，收起后随页面滚走。
- 只保留最近 7 天（超期直接删，含音频），已读状态存在浏览器本地，已读排最后。

每条卡片显示：领域、日期、来源、导语、正文、标签、原文链接、（开源的还有）开源地址、语音播放。

## 每天怎么跑

```
07:00（云主机 cron）跑全部任务
  → 落表 data/records.jsonl
  → 逐条生成 audio/<id>.mp3
  → 更新情报看板 intel.json（产品库 / 拆解）
  → prune 裁掉 7 天外条目与音频
  → build 出唯一 index.html
  → git push → Cloudflare Pages 自动部署
        ↓
Mac 开机 git pull，看的是同一份
```

任务清单见 `01_规则/04_任务编排.md`，每个任务的源清单和判断条件在 `02_任务/<任务名>/任务卡.md`。

## 目录

```
01_规则/     表结构、写作规范、分类配比、任务编排、指标口径
02_任务/     每个任务一张卡：抓什么、源、门槛、写法
tools/       store.py 唯一写入口 / run_task.py / make_audio.py / build.py / prune.py
src/         shell.template.html（外壳）+ radar/（情报模块三件套）
modules/radar/data/intel.json   情报板块数据
data/        records.jsonl 唯一的表 + brief/indicators/questions
audio/       一条资讯一个 mp3
index.html   生成物，不手改
```

## 自己跑一次

```bash
python3 tools/run_task.py --file data/inbox/xxx.json --task 科技
python3 tools/make_audio.py --prefix 20261210-
python3 tools/build.py
```

`run_task.py` 会校验字段、拒收不合规的条目，不写半条。