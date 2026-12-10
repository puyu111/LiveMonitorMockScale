# Anatomy — 文件级索引（简版）

> 完整的目录结构以根 [`README.md`](../README.md)、[`livepipe/README.md`](../livepipe/README.md)、
> [`mock_scale/docs/工程结构.md`](../mock_scale/docs/工程结构.md) 为准。
> 这里只记**容易找错入口**的文件；新增/改名时追加一行。

## 2026-12-10 新增：训练集 JEV 本机全量审查

| 路径 | 作用 |
|---|---|
| `data/jev-dataset-local/run.py` | 本机 JEV 批量入口：初始化本地 DB、`--session` 起 `jev.start_batch`、`--export` 导 decisions/reviews；内置图片尺寸归一化（白底补到 ≥280px）与本地 cache 优先 |
| `data/jev-dataset-local/download_pending.py` | 用 `~/.aws/credentials` + oss2 直连 OSS，按 DB 待审清单下载 `review/<name>.jpg` 到 `cache/`，并忽略已存在文件（断点续传） |
| `data/jev-dataset-local/mirror/<session>/review/index.jsonl` | 训练复核 index 的本地镜像，`run.py` 用 `REVIEW_TRAINING_ROOT` 指到这里，避免读 goofs 挂载 |
| `data/jev-dataset-local/final_verdicts.jsonl` | 每项最终状态（pass/reject/manual + confidence/score/noul/prompt_version），供回灌生产 |
| `data/jev-dataset-local/manual_pending.jsonl` | 29,146 项人工待审清单 |
| `data/jev-dataset-local/review.db` | 本机审查结果（decisions/reviews/jev_batch_jobs）；cache/mirror/logs/DB/JSONL 已 `.gitignore` |
| `scripts/import_jev_dataset_results.py` | 把本机 decisions/reviews JSONL 回灌生产 review.db：item_id 校验、sqlite backup 自动备份、reviews 人工优先 upsert、decisions 按 idempotency_key `INSERT OR IGNORE`、写 audit；支持 `--dry-run/--no-backup/--allow-missing` |

## 2026-12-09 新增：撞库单账号图数统计

| 路径 | 作用 |
|---|---|
| `scripts/report_match_room_account_images.py` | 扫 OSS `撞库结果/**/标记图/`，按直播间（场次×平台_频道）一 sheet 输出每个单账号的实际弹幕图数；`--root` 撞库结果根、`--out` xlsx 路径 |
| `撞库名单/单账号弹幕图数/撞库各直播间单账号弹幕图数.xlsx` | 产物（gitignore 目录；133 个有命中图房间 + 汇总，55,255 张；只含命中账号，未命中复核图不计）。09-07～09-10 的 24 行「平台_账号」已手工改为「平台_奇瑞汽车」，其余保持源目录名；重跑脚本会还原 |

## 2026-12-07 新增：新计划首轮 body-only + 自动补缺 + 产出保留

| 路径 | 作用 |
|---|---|
| `review_service/supplement.py` | `build_commands` 真实账号全部 body-only（不再 expand）；`build_refill_commands`/`_maybe_enqueue_auto_refill` 回调完成后自动补缺（缺口 0/连续 2 轮无增长/12 轮停）；`prune_plan_outputs` 每场次/平台保留最近 2 个 plan 产出 |
| `review_service/config.py` | `REVIEW_SUPPLEMENT_AUTO_REFILL`（默认 1）、`REVIEW_SUPPLEMENT_REFILL_MAX_ROUNDS`（12）、`REVIEW_SUPPLEMENT_KEEP_PLANS`（2） |
| `scripts/supplement_worker.py` / `scripts/supplement_agent.py` | 容忍 `batch_produce` 部分成功的 exit 3（stage `mock`/`mock_body`）；agent 把生成账号目录映射到 `mock:<name>` |
| `scripts/refill_supplement_mock.py` | cluster_copy 改为复用 `supplement.build_refill_commands`（cap-aware、跳过无自己图的生成账号） |
| `scripts/body_only_batch.py` | `batch_body` exit 0 但 0 产出时不再报错，按 `--count` 回退复制目标真图补满（用户名整簇不动）；work1/work2 已同步 |
| `scripts/setup_goofys_protection.sh` | 三台 OSS 挂载机统一安装 goofys 防挂：systemd unit（Restart=always/内存上限）、4G swap、`goofys-health.timer`（探针超时两次或 RSS≥1.8G 时懒卸载+重启） |

## 2026-12-06 新增：补图任务服务器（.168 / .169）

| 路径 | 作用 |
|---|---|
| `scripts/supplement_worker.py` | `.168` 本地任务 worker：直连 SQLite 领 `queued/callback`、跑命令、扫产出、`job_callback`；systemd `supplement-worker.service` |
| `scripts/repair_supplement_body_only.py` | 历史补图回修：目标原图 body-only 重写，新文件写 `<plan>__bodyonly/`，更新 file_rel |
| `scripts/body_only_batch.py` | 按账号批量 body-only（目标原图只换正文，用户名整簇不动） |
| `scripts/body_only_mock.py` | 真实账号补位：目标原图只换正文，用户名整簇/药丸/遮罩不动 |
| `review_service/docs/方案跑图.html` | 真图/旧mock/新方案（body-only）三列，四平台实际跑图 |
| `review_service/docs/真图vsMock图.html` | 真图/mock 对照，四平台 |
| `scripts/refill_until_tolerance.py` | 按 5% 缺口容忍自动决定跑几轮 mock 正文补缺；连续无增长即停 |
| `scripts/refill_supplement_mock.py` | 按补图计划每户缺口建 mock_body/mock_body_text job（全评论池/交付池），不重跑已出图 |
| `scripts/supplement_agent.py` | `.169` 远程任务 agent：不碰 DB；`POST jobs/claim` 领单、本地跑命令、`jobs/{id}/upload` 传 tar.gz、回调；systemd `supplement-agent.service` |
| `review_service/supplement.py` | 新增 `X-Executor-Token` 保护的 claim/progress/upload/callback；claim 下发 `supplement-plans/<plan_id>/targets_*.json` |
| `/etc/nginx/conf.d/supplement-internal.conf`（服务器） | 内网 vhost：`172.16.1.168:80`，`allow 172.16.1.169; deny all;` → `127.0.0.1:8765`；不碰公网域名 vhost |

## 2026-12-05 新增：审图返修方案（本地文档）

| 路径 | 作用 |
|---|---|
| `review_service/docs/补位假图等级标修补方案.html` | 补位假图等级标丢失的修补方案（P0 药丸移植/P1 同档底图/P2 平台化），含四平台真实截图；本地文档，含真实昵称 |
| `review_service/docs/审图返修方案.html` | 交付/撞库/补图不通过图的返修方案；含真实昵称截图，已 `.gitignore` |
| `review_service/docs/审图返修原型.html` | 可交互前端原型：筛选/多选/计划弹窗/进度/前后对比/导出闸门；含真实昵称，已 `.gitignore` |
| `review_service/docs/assets/audit/` | 方案用真实样例裁切（框多条 / 切字 / 贴边 / 对照） |

## 2026-12-05 新增：返修功能（真实页面）

| 路径 | 作用 |
|---|---|
| `review_service/rework.py` | 返修后端：候选（active + 不通过库 moved）、计划、local donor 执行器、crop 预览、导出检查 |
| `review_service/tests/test_rework.py` | 返修测试：re-time 替换、无干净帧转 manual、撞库命中同步、moved 不通过库还原 |
| `review_service/static/index.html` | 审图 tab 新增「返修」（`#/rework`）：筛选/计划/执行/前后对比/导出闸门 |
| `review_service/delivery.py` | 真图导出排除 `reviews.status='reject'`（669 张漏出修复） |

## 2026-12-05 新增：历史不通过迁移

| 路径 | 作用 |
|---|---|
| `scripts/migrate_reject_copy.py` | 把历史 moved 不通过转复制：复制回原件、`copied=1`、保留库副本；dry-run/apply、幂等 |

## 顶层

| 路径 | 作用 |
|---|---|
| `livepipe/` | ① 录屏 → 结构化评论 → 合格用户 → 交付树 |
| `mock_scale/` | ② 借底图批量出片 + 换评论正文 |
| `mock_scale/mock/make_spec.py` | 名单生成；`batch_produce`/`draw_text`（numpy/PIL）改成 `probe_corpus()` / `CorpusFit.feasible()` / `_font()` 内局部 import，review-service 的 `.venv-review` 不装 numpy 也能 import `generate_names`（2026-12-07） |
| `out/` | 各批次产物（已 `.gitignore`；交付树在 `out/<批次>/<平台>/all_users_*`；直播全量账号在 `seg*/users.jsonl`；撞库结果含 `标记图/`）。**2026-11-17 起实体在 `/run/media/puyu/C0DE6A4BDE6A39B4/out/`**：配置里路径已改成该绝对根，且都带 `base_dir: /run/media/puyu/C0DE6A4BDE6A39B4`（缺省表情表路径仍写相对 `out/…`） |
| `撞库名单/` | 活动方名单（xlsx；平台表头下面是人名）。**含个人信息，已 `.gitignore`** |
| `review_service/.env` / `.env.example` | 全仓环境配置：真实文件在 `review_service/.env`（已 gitignore，含 JEV key、OSS 路径等），模板在仓库根 `.env.example`；livepipe / review_service / scripts / mock_scale 入口自动加载（service → 仓库根顺序），真实环境变量优先 |
| `envconfig.py` | 仓库级 `.env` 加载与取值（标准库；默认 `review_service/.env` → `<repo>/.env`；`LMS_ENV_FILE` 可换/禁用；真实环境优先）；review_service 兼容 `REVIEW_ENV_FILE` |
| `conftest.py`（根） | 全仓测试隔离：设 `LMS_ENV_FILE=/dev/null`，禁止测试读开发机 `.env` |
| `review_service/tests/conftest.py` | 测试隔离：另设 `REVIEW_ENV_FILE=/dev/null`，禁止加载开发机 `.env` |
| `requirements.txt` | 全仓第三方依赖（numpy/opencv-headless/Pillow/openpyxl + rapidocr + torch/transformers 可选段）；`mock_scale/requirements.txt` 是它的子集 |
| `weights/` · `runs/` | YOLO 权重与训练产物（已 `.gitignore`） |

## livepipe 入口

| 路径 | 作用 |
|---|---|
| `livepipe/__main__.py` | `python -m livepipe {run,check,panels,match,steps,example}` |
| `livepipe/pipeline.py` | 管线步骤编排 |
| `livepipe/config/` | JSON → 配置 / 平台档案 / 参数解析 |
| `livepipe/parsing/` | OCR / 行 / 评论 / 表情 / 面板 / 标注图 / 自检 |
| `livepipe/tools/<name>/` | 独立工具实现；`livepipe/<name>.py` 是薄壳 |
| `livepipe/account_id.py` | 交付账号身份 = (昵称, 等级标 ◆N) |
| `livepipe/CONFIG.md` · `全流程说明.md` | 参数详解 / 从零跑一遍 |

## 2026-11-06 新增：撞库（名单 × 直播全量账号）

| 路径 | 作用 |
|---|---|
| `livepipe/tools/list_match/common.py` | 名单归一化、`ratio`/`partial` 相似度（前后缀/CJK 防误撞）、平台标签、目录名解析 |
| `livepipe/tools/list_match/sources.py` | 读 xlsx/csv/txt 名单；发现 `<平台>/all_users_*` 交付树；`load_stream_accounts` 读 `seg*/comments.jsonl`（**全部评论账号**，排除词/认人口径从 `users.json` 抄 filter；无 comments 时退回 `users.jsonl`）+ `judgments.jsonl` 回填正负面数；`merge_accounts` 合并两个账号宇宙 |
| `livepipe/tools/list_match/matching.py` | 平台内匹配（名单名 × 账号 → 命中/未命中 + 分数，标 `in_delivery`）；未命中的 `best` 与命中同形（目录/评论数/仅直播标记），供导图复核 |
| `livepipe/tools/list_match/report.py` | 写 `matches.json` / CSV / xlsx / README；`export_images` 复制交付命中图，并把未命中最近账号图放到 `标记图/未命中/` |
| `livepipe/tools/list_match/render.py` | 给 `in_delivery=False` 的命中/未命中最近账号从视频原帧现补交付口径图（正面账号只取正面，零正面按中性/负面；`--video-map` 重映射失效的素材路径，旧路径 stat 无权限也不影响；`owners` 保证跨段/重跑不重复） |
| `livepipe/tools/list_match/html.py` | 人看的 HTML 交付清单（KPI/占比条/可排序表格/未命中复核 + 最近图链接；场次与日期自动从配置 `name` 取） |
| `livepipe/tools/list_match/cli.py` | `match` 子命令参数与编排（默认直播全量 + 标记图 + HTML；`--delivered-only` / `--no-images` / `--no-html` / `--video-map`） |
| `撞库名单/内部名单/` | 33 张内部清单拆出的 `<MM-DD>/<slug>_<平台>[_<账号>].txt` + `映射配置.json`（场次→平台→账号→配置/output_dir；`映射结果.json` 是紧凑版） |
| `撞库名单/match_scheduler.py` | 撞库调度器：内部名单 txt × 交付树 → `livepipe match` → 汇总写回 `直播评论整理_v1(1).xlsx` 的 I/J/K/M；逐 txt 明细落 `撞库名单/撞库结果/明细.csv`，结果可缓存（`--force` 重跑） |
| `livepipe/tools/list_match/selftest.py` | 118 项纯函数自检 |
| `livepipe/tools/list_match/doc.py` | `--help` 的完整说明 |
| `livepipe/list_match.py` | 薄壳 → `tools/list_match/` |
| `livepipe/__main__.py` | 新增 `match` 子命令（其余命令不动） |

相关文档：`livepipe/README.md`「撞库」小节 · `livepipe/全流程说明.md` §7 · 根 `README.md`。

## 2026-11-07 新增：风云A9L+OTA升级直播（渠道）2026-09-05 配置

| 路径 | 作用 |
|---|---|
| `09-05风云A9L渠道_抖音.json` | 抖音 3 段（720×1568/1560）→ `out/2026-09-05风云A9L+OTA升级直播（渠道）/抖音` |
| `09-05风云A9L渠道_视频号.json` | 视频号内部录屏 4 段（1206×2622）→ 同批次 `视频号/`；行距 76.7、wrap_indent |

## 2026-11-07 新增：猎鹰智驾瑞虎9羌塘无人区（渠道）2026-09-05 配置

| 路径 | 作用 |
|---|---|
| `09-05猎鹰智驾_抖音.json` | 抖音 3 段（720×1560）→ `out/2026-09-05猎鹰智驾瑞虎9羌塘无人区（渠道）/抖音` |
| `09-05猎鹰智驾_快手.json` | 快手 3 段（720×1560，行距 55.0、x_ignore_from 470）→ 同批次 `快手/` |
| `09-05猎鹰智驾_视频号.json` | 视频号内部录屏 2 段（1080×2400，行距 81.7、y1=1250 避开顶部渐隐带）→ 同批次 `视频号/` |

## 2026-11-09 新增：猎鹰智驾瑞虎9羌塘无人区（渠道）2026-09-07 配置

| 路径 | 作用 |
|---|---|
| `09-07猎鹰智驾_抖音.json` | 抖音 6 段：上午 720×1560（3 段，行距 53.0、x_text 96）+ 下午 480×1068（3 段，行距 35.6、x_text 66）→ `out/2026-09-07猎鹰智驾瑞虎9羌塘无人区（渠道）/抖音` |
| `09-07猎鹰智驾_快手.json` | 快手 6 段：上午 480×1068（3 段，行距 36.8、x_text 95）+ 下午 1968×3150（3 段，行距 79.9、x_text 155、x2_from=content）→ 同批次 `快手/` |
| `09-07猎鹰智驾_视频号.json` | 视频号 6 段（592×1280，行距 41.5、x_text 34、rect y1=740、x_ignore_from 350）→ 同批次 `视频号/` |
| `out/2026-09-07猎鹰智驾瑞虎9羌塘无人区（渠道）/media/wx_eve_18-49-19-00_live.mp4` | 视频号末段只保留直播部分（`-t 738 -c copy`）：原文件 65.8min，直播在 737s 结束，之后是推荐页 |

## 2026-11-09 新增：猎鹰智驾瑞虎9羌塘无人区（渠道）2026-09-06 配置

| 路径 | 作用 |
|---|---|
| `09-06猎鹰智驾_抖音.json` | 抖音 4 段（720×1560，午/晚两场；行距 53.0、x_text 96、rect y1=780）→ `out/2026-09-06猎鹰智驾瑞虎9羌塘无人区（渠道）/抖音` |
| `09-06猎鹰智驾_快手.json` | 快手 3 段：移动档 2 段（720×1560，行距 55.0）+ 大档 1 段（1968×3150，行距 79.5、x2_from=content）→ 同批次 `快手/` |
| `09-06猎鹰智驾_视频号.json` | 视频号 4 段（592×1280，行距 41.5、x_text 34、wrap_indent、fan_badge_x_max 32）→ 同批次 `视频号/` |
| `out/2026-09-06猎鹰智驾瑞虎9羌塘无人区（渠道）/media/ks_eve_17-15-18-11_rot0.mp4` | 快手晚场修正副本：`ffmpeg -ss 258 -display_rotation 0 -c copy`（原文件 rotation=90 且开头 258s 画面侧躺）|

## 2026-11-08 新增：交付认人三档口径

| 路径 | 作用 |
|---|---|
| `livepipe/account_id.py` | 身份键三档：`username` / `nickname_level` / `nickname_level_if_masked`；`is_masked()`、`visible_name()`（星号前可见部分）、`level_of(..., masked_panels)` |
| `livepipe/config/panels.py` | `identity_panels()`（两档并集）、`masked_identity_panels()`（只打码拆等级）、`level_identity_declared()`（决定 `parse.badge_reread` 自动开关）；`selftest()` 7 项 |
| `livepipe/tools/user_filter/*` | `--identity-masked` → `group_accounts(..., masked_panels)` |
| `livepipe/tools/merge_segments/align.py` | 打码名只认「可见部分逐字相同 + 等级标一致」；`promote_prefix_level` 把数字药丸前缀补回 level |
| `livepipe/parsing/text/badges.py` | `normalize_username_alias` 段内同口径；打码名不走 `_tail_variant` 形近通道 |
| `livepipe/config/defaults.py` | `parse.badge_reread` 默认 `null`（按 `account_key` 自动绑定） |
| `livepipe/config/args.py` | `build_parse_args`：`badge_reread is None` ⇒ `level_identity_declared(cfg, seg)` |
| `livepipe/tools/remedy_badges/cli.py` | 复算前逐段印二次读数实际开关（`None` 时同一条判据） |

## 2026-11-10 新增：猎鹰智驾瑞虎9羌塘无人区（渠道）2026-09-09 配置

| 路径 | 作用 |
|---|---|
| `09-09猎鹰智驾_抖音.json` | 抖音 4 段（720×1560；行距 53.0、y_phase 35、x_text 96、rect [0,790,620,1390]、x_ignore_from 470）→ `out/2026-09-09猎鹰智驾瑞虎9羌塘无人区（渠道）/抖音` |
| `09-09猎鹰智驾_快手.json` | 快手 4 段：移动档 2 段（720×1560，行距 55.0、x_text 105、rect [0,770,720,1390]）+ 大档 2 段（1968×3150，行距 79.9、x_text 155、rect [0,1600,1968,3000]、x2_from=content）→ 同批次 `快手/` |
| `09-09猎鹰智驾_视频号.json` | 视频号 5 段（592×1280；行距 41.5、x_text 34、badge_span 44、rect [0,760,592,1128]、fan_badge_x_max 90）→ 同批次 `视频号/` |
| `out/2026-09-09猎鹰智驾瑞虎9羌塘无人区（渠道）/media/wx_morn_10-39-11-08_live.mp4` | 视频号上午末段只保留直播部分（PyAV stream copy，21.25min；原 29min） |
| `out/2026-09-09猎鹰智驾瑞虎9羌塘无人区（渠道）/media/wx_eve_15-41-16-02_live.mp4` | 视频号下午末段只保留直播部分（19.89min；原 21min） |
| `out/2026-09-09猎鹰智驾瑞虎9羌塘无人区（渠道）/media/ks_eve_15-55-16-02_live.mp4` | 快手下午末段只保留直播部分（6.79min；原 7.23min） |
| `/run/media/puyu/MyDisk/2026-09-09猎鹰智驾瑞虎9羌塘无人区（渠道）/` | 本批原始素材（外置盘，跑前确认已挂载） |

## 2026-11-10 新增：猎鹰智驾瑞虎9羌塘无人区（渠道）2026-09-10 配置

| 路径 | 作用 |
|---|---|
| `09-10猎鹰智驾_抖音.json` | 抖音 4 段（720×1560；行距 53.0、y_phase 22、x_text 96、rect [0,850,620,1380]、x_ignore_from 470）→ `out/2026-09-10猎鹰智驾瑞虎9羌塘无人区（渠道）/抖音` |
| `09-10猎鹰智驾_快手.json` | 快手 5 段：移动档 3 段（720×1560，行距 55.0、x_text 105、rect [0,780,720,1380]）+ 大档 2 段（1968×3150，行距 79.9、x_text 155、rect [0,1700,1968,3000]、x2_from=content、x_ignore_from **700** 丢「粉丝农场」小游戏卡）→ 同批次 `快手/` |
| `09-10猎鹰智驾_视频号.json` | 视频号 4 段（592×1280；行距 41.5、x_text 34、badge_span 44、rect [0,740,592,1128]、**x_ignore_from null**（本批无右侧卡）；`emoji.tables.wechat.build.enabled=true` ⇒ 远程 run.sh 自建表情表，因为上传脚本只传表 JSON 不传 img/）→ 同批次 `视频号/` |
| `/run/media/puyu/MyDisk/2026-09-10猎鹰智驾瑞虎9羌塘无人区（渠道）/` | 本批原始素材（外置盘，跑前确认已挂载）；视频号两个文件夹名误写成「快手」，内容是视频号 |

## 2026-11-10 新增：猎鹰智驾瑞虎9羌塘无人区（渠道）2026-09-08 配置

| 路径 | 作用 |
|---|---|
| `09-08猎鹰智驾_抖音.json` | 抖音 6 段（720×1560；行距 53.5、y_phase 42、x_text 96、rect [0,770,620,1380]、x2_from=content、x_ignore_from 470）→ `out/2026-09-08猎鹰智驾瑞虎9羌塘无人区（渠道）/抖音`；文件夹名误写「快手」，内容是抖音 |
| `09-08猎鹰智驾_快手.json` | 快手 **7 段**：移动档 3 段（720×1560，行距 55.0、x_text 105、rect [0,740,720,1380]）+ 大档 4 段（1968×3150，行距 80.0、x_text 155、rect [0,1600,1968,3000]、x2_from=content、x_ignore_from 1400）→ 同批次 `快手/` |
| `09-08猎鹰智驾_视频号.json` | 视频号 6 段（592×1280；行距 41.5、y_phase 22、x_text 34、badge_span 44、rect [0,675,592,1128]、fan_badge_x_max 32、x_ignore_from 350）→ 同批次 `视频号/` |
| `out/2026-09-08猎鹰智驾瑞虎9羌塘无人区（渠道）/media/ks_eve_16-11-17-06_a_upright.mp4` | 快手晚场首段前 260.6s（正立部分，`-t 260.6186 -c copy` 无损） |
| `out/2026-09-08猎鹰智驾瑞虎9羌塘无人区（渠道）/media/ks_eve_16-11-17-06_b_rot180.mp4` | 快手晚场首段余下 50.9min（原画面倒置，无 rotation 元数据）：`-ss 260.6186 -display_rotation 180 -c copy`，读取时自动转正 |
| `/run/media/puyu/MyDisk/2026-09-08猎鹰智驾瑞虎9羌塘无人区（渠道）/` | 本批原始素材（外置盘，跑前确认已挂载） |

## 2026-11-10 新增：艾瑞泽8CTCC职业联赛（上海站）（渠道七七）2026-09-13 配置

| 路径 | 作用 |
|---|---|
| `09-13艾瑞泽8CTCC_抖音.json` | 抖音 3 段（590×1280；行距 43.8、y_phase 37、x_text 83、badge_span 48、rect [0,672,590,1189]、x2_from=content、x_ignore_from null）→ `out/2026-09-13艾瑞泽8CTCC职业联赛（上海站）（渠道七七）/抖音` |
| `09-13艾瑞泽8CTCC_快手.json` | 快手 3 段（590×1280；行距 45.0、x_text 81、badge_span 47、rect [0,668,590,1189]、x2_from=window、x_ignore_from null）→ 同批次 `快手/` |
| `09-13艾瑞泽8CTCC_视频号.json` | 视频号 2 段（592×1280；行距 41.9、x_text 34、badge_span 44、fan_badge_x_max 32、rect [0,658,592,1190]、底部广告卡 overlay/skip）→ 同批次 `视频号/` |
| `out/2026-09-13…/media/dy_16-00-16-31_live.mp4` | 抖音末段只保留直播部分（`-t 1849.6 -c copy`；原 31.2min，直播在 1849.69s 结束） |
| `out/2026-09-13…/media/ks_15-15-16-31_live.mp4` | 快手末段只保留直播部分（`-t 4557.4 -c copy`；原 76.2min，直播在 4557.44s 结束） |
| `/run/media/puyu/MyDisk/2026-09-13艾瑞泽8CTCC职业联赛（上海站）（渠道七七）/` | 本批原始素材（外置盘，跑前确认已挂载） |
| `09-12CTCC_{抖音,快手,视频号}.json` | 同赛事 09-12 的旧配置（590/592×1280 但**缩放不同**：抖音行距 35、快手 45、视频号 33）⇒ 只能参考结构，数字不能照抄 |

## 2026-11-10 新增：艾瑞泽8CTCC职业联赛（上海站）（渠道七七）2026-09-12 配置

| 路径 | 作用 |
|---|---|
| `09-12CTCC_抖音.json` | 抖音 2 段（590×1280；行距 35.0、y_phase 20、x_text 78、badge_span 58、wrap_indent、wrap_gap_ratio 0.95、rect [0,655,590,1210]、x2_from=content、x_ignore_from 380、account_key=nickname_level_if_masked）→ `out/2026-09-12艾瑞泽8CTCC职业联赛（上海站）（渠道七七）/抖音` |
| `09-12CTCC_快手.json` | 快手 2 段（590×1280；行距 45.0、y_phase 26、x_text 81、badge_span 58、wrap_indent、wrap_gap_ratio 0.85、rect [0,680,590,1200]、x2_from=window、无 x_ignore_from、account_key=username、emoji_workers 1）→ 同批次 `快手/` |
| `09-12CTCC_视频号.json` | 视频号 1 段（592×1280；行距 33.0、y_phase 16、x_text 66、badge_span 44、wrap_indent、wrap_gap_ratio 0.85、rect [0,660,592,1190]、x_ignore_from 500、fan_badge_x_max 66、account_key=nickname_level_if_masked、底部广告卡 overlay/skip）→ 同批次 `视频号/` |
| `out/2026-09-12…/media/dy_eve_16-05-17-49_live.mp4` | 抖音末段只保留直播部分（PyAV stream copy，`-t` 到 1505.1s；原 103.8min；输入栏最后出现在 1505.34s） |
| `out/2026-09-12…/media/ks_eve_16-02-17-49_live.mp4` | 快手末段只保留直播部分（PyAV stream copy，`-t` 到 1738.0s；原 106.8min；输入栏最后出现在 1738.26s） |
| `out/2026-09-12…/media/wx_14-35-17-47_live.mp4` | 视频号单段只保留直播部分（PyAV stream copy，`-t` 到 6902.7s；原 193.6min，尾部约 78min 是广告页；`聊一聊` 最后出现在 6903.02s） |
| `/run/media/puyu/MyDisk/2026-09-12艾瑞泽8CTCC职业联赛（上海站）（渠道七七）/` | 本批原始素材（外置盘，跑前确认已挂载） |

## 2026-11-11 新增：艾瑞泽8CTCC职业联赛（上海站）（渠道七七）2026-09-15 配置

| 路径 | 作用 |
|---|---|
| `09-15艾瑞泽8CTCC_抖音.json` | 抖音 5 段（上午/下午两场；590×1280；行距 43.8、y_phase 26、x_text 84、badge_span 50、rect [0,668,590,1190]、x2_from=content、x_ignore_from 380）→ `out/2026-09-15艾瑞泽8CTCC职业联赛（上海站）（渠道七七）/抖音` |
| `09-15艾瑞泽8CTCC_快手.json` | 快手 4 段（590×1280；行距 45.0、y_phase 15、x_text 81、badge_span 47、rect [0,655,590,1200]、x2_from=window、无 x_ignore_from）→ 同批次 `快手` |
| `09-15艾瑞泽8CTCC_视频号.json` | 视频号 5 段（590×1280；行距 41.9、y_phase 14、x_text 64、badge_span 46、wrap_gap_ratio 0.75、rect [0,686,590,1190]、x_ignore_from 350、fan_badge_x_max 90）→ 同批次 `视频号` |
| `out/2026-09-15…/media/dy_morn_10-11-11-09_live.mp4` | 抖音上午末段裁到 2981.7s（输入栏最后 2981.91s） |
| `out/2026-09-15…/media/dy_eve_16-19-17-18_live.mp4` | 抖音下午末段裁到 2479.2s（输入栏最后 2479.38s） |
| `out/2026-09-15…/media/ks_morn_10-40-11-09_live.mp4` | 快手上午末段裁到 1235.5s（输入栏最后 1235.72s） |
| `out/2026-09-15…/media/ks_eve_15-36-17-18_live.mp4` | 快手下午末段裁到 5027.2s（输入栏最后 5027.37s） |
| `out/2026-09-15…/media/wx_morn_10-17-11-09_live.mp4` | 视频号上午末段裁到 2639.0s（输入栏最后 2639.22s） |
| `out/2026-09-15…/media/wx_eve_16-24-17-04_live.mp4` | 视频号下午末段裁到 2189.8s（输入栏最后 2190.02s） |
| `/run/media/puyu/MyDisk/2026-09-15艾瑞泽8CTCC职业联赛（上海站）（渠道七七）/` | 本批原始素材（外置盘，跑前确认已挂载） |

## 2026-11-11 新增：艾瑞泽8CTCC职业联赛（上海站）（渠道七七）2026-09-14 配置

| 路径 | 作用 |
|---|---|
| `09-14艾瑞泽8CTCC_抖音.json` | 抖音 3 段（590×1280；行距 43.8、y_phase 26、x_text 84、badge_span 50、rect [0,668,590,1190]、x2_from=content、x_ignore_from 380 丢右侧商品讲解卡）→ `out/2026-09-14艾瑞泽8CTCC职业联赛（上海站）（渠道七七）/抖音` |
| `09-14艾瑞泽8CTCC_快手.json` | 快手 3 段（590×1280；行距 45.0、y_phase 18、x_text 81、badge_span 47、rect [0,655,590,1200]、x2_from=window、无 x_ignore_from）→ 同批次 `快手` |
| `09-14艾瑞泽8CTCC_视频号.json` | 视频号 4 段（590×1280；行距 41.9、y_phase 14、x_text 64、badge_span 46、wrap_indent、wrap_gap_ratio 0.75、rect [0,686,590,1190]、x_ignore_from 350、fan_badge_x_max 90）→ 同批次 `视频号` |
| `out/2026-09-14…/media/dy_18-14-19-00_live.mp4` | 抖音末段只保留直播部分（PyAV 流拷贝到 2805.2s；输入栏最后出现在 2805.37s） |
| `out/2026-09-14…/media/ks_17-59-19-00_live.mp4` | 快手末段只保留直播部分（PyAV 流拷贝到 3711.8s；输入栏最后出现在 3711.97s） |
| `out/2026-09-14…/media/wx_18-38-19-00_live.mp4` | 视频号末段只保留直播部分（PyAV 流拷贝到 1335.1s；输入栏最后出现在 1335.30s） |
| `/run/media/puyu/MyDisk/2026-09-14艾瑞泽8CTCC职业联赛（上海站）（渠道七七）/` | 本批原始素材（外置盘，跑前确认已挂载） |

## 2026-11-11 约定：09-10 及以后配置的远程表情表

- 远程批次的表情表目录只有 `*-emoji.json`、没有 `img/`（上传脚本只传表文件）⇒
  所有 09-10 及以后的配置都显式打开 `emoji.tables.<平台>.build.enabled=true`，
  run.sh 的预建表步骤会在远程重建：抖音=官方 API（214 张）、快手=live.kuaishou.com（207 张）、
  视频号=codeload tarball（109 张）。
- 新建配置照此写；不想每次重下用 `LIVEPIPE_SKIP_EMOJI=1 ./run.sh …`。
- 10-31 素材在外置盘 `/run/media/puyu/A1B7-2982/`，不挂载时 `check` 会报视频不存在（与配置无关）。

## 2026-11-11 新增：奇瑞2026全球创新大会（CGIC 2026·芜湖）2026-10-19~24 配置

| 路径 | 作用 |
|---|---|
| `1019-1024奇瑞创新大会_抖音.json` | 抖音 4 段（590×1280；行距 43.8、y_phase 22、x_text 86、badge_span 74、wrap_gap_ratio 0.85、rect [0,672,590,1196]、x2_from=content、x_ignore_from 380 丢右侧商品讲解卡）→ `out/2026-1019-1024奇瑞创新大会/抖音` |
| `out/2026-1019-1024奇瑞创新大会/抖音/seg1..seg4/panels.json` | 四段共用的手写面板（[0,672,590,1196]；y1 取在列表顶部 ~70px 渐隐带之下） |
| `/run/media/puyu/MyDisk/2026-1019-1024奇瑞创新大会/抖音-奇瑞汽车/` | 本批原始素材（外置盘，跑前确认已挂载；只有抖音一个平台，4 段 7：58~13：15 连续录屏，末段末帧仍在直播、无需裁尾） |

## 2026-11-15 素材路径迁移（8 份配置）

| 配置 | 旧前缀 → 新前缀 |
|---|---|
| `09-05风云A9L渠道_抖音.json` · `09-05风云A9L渠道_视频号.json` | `/home/puyu/work/data/` → `/run/media/puyu/MyDisk/` |
| `09-06猎鹰智驾_{抖音,视频号,快手}.json` | `/home/puyu/work/data/` → `/run/media/puyu/MyDisk/` |
| `09-07猎鹰智驾_快手.json` · `09-07猎鹰智驾_视频号.json` | `/home/puyu/work/data/` → `/run/media/puyu/MyDisk/` |
| `09-07猎鹰智驾_抖音.json` | `~/LiveMonitorMockScale/data/` → `/run/media/puyu/MyDisk/` |

合计 34 个视频路径常量 + 8 处文件头注释；改完 `C.load` 严格模式全部通过，
所有 `input.videos` 都存在。`08-08CTCC*` / `10-31_*` / 风云A9L 年型车等仍在未挂载的
`/run/media/puyu/A1B7-2982`，没有同名新文件，未改。

## 2026-11-15 PLATFORM_CN 补档案名别名

| 路径 | 改动 |
|---|---|
| `livepipe/tools/export_user_images/common.py` | `PLATFORM_CN` 补 5 个档案名别名：`kuaishou_480` / `kuaishou_720` / `kuaishou_large` → 快手，`douyin_app_480` → 抖音，`weibo_app` → 微博（各带出处注释） |
| `livepipe/tools/verify_run/common.py` | 同名副本同步（两处要求逐项一致） |
| `livepipe/tools/export_user_images/selftest.py` | 补 5 条 `platform_dir` 断言（自检 57 项） |
| `out/` 24 个段级导出目录 | `mv` 成中文平台名（09-06~09-10 快手、09-07 抖音、09-22 微博）；manifest 的 `rel` 不含平台段，改名安全 |



| 路径 | 作用 |
|---|---|
| `livepipe/tools/verify_run/` | verify 实现：`common.py`（报告结构 / 读盘 / 交付口径复刻）、`checks.py`（按步骤核对）、`cli.py`、`doc.py`、`selftest.py` |
| `livepipe/verify_run.py` | 薄壳 → `tools/verify_run/` |
| `livepipe/__main__.py` | 新增 `verify` 子命令（与 run/check/panels/match 同级） |
| `livepipe/config/paths.py` · `io.py` | `_expand_videos(..., check=False)` / `load(..., check_videos=False)`：素材盘没挂载也能读配置（verify 只核对已落盘产物） |



| 路径 | 作用 |
|---|---|
| `撞库名单/split_account_lists.py` | 一次性拆分脚本：读 `撞库名单/【渠道】账号清单截止10.20.xlsx`，按「场次 × 平台」写到 `撞库名单/可用名单/`。源表每一块的 sheet / 表头行 / 列坐标在 `blocks()` 里显式列出，换表时按同样形状补 |
| `撞库名单/可用名单/` | 产物：每场 `<slug>.csv`（平台并排宽表，`livepipe match` 直接读）+ `<slug>_<平台>.txt`（一行一个昵称，配 `--platform`）+ `README.md` / `manifest.json`（人数、源表位置、对应 out 批次）。含真实昵称，随 `撞库名单/` 一起 gitignore |



| 路径 | 作用 |
|---|---|
| `09-16老章拆车_抖音.json` | 抖音 5 段（590×1280；行距 43.8、y_phase 10、x_text 84、badge_span 52、wrap_gap_ratio 0.85、rect [0,920,590,1190]、x2_from=content、x_ignore_from null、account_key=nickname_level_if_masked）→ `out/2026-09-16“汽车人老章”A9拆车（渠道七七）/抖音` |
| `09-16老章拆车_视频号.json` | 视频号 6 段（590×1280；行距 41.9、y_phase 15、x_text 64、badge_span 46、wrap_indent、wrap_gap_ratio 0.75、rect [0,740,590,1190]、x_ignore_from 350、fan_badge_x_max 90、account_key=nickname_level_if_masked）→ 同批次 `视频号/` |
| `out/2026-09-16…/media/dy_22-09-22-17_live.mp4` | 抖音末段只保留直播部分（PyAV 流拷贝到 131.7s；输入栏最后出现在 131.88s） |
| `out/2026-09-16…/media/wx_22-03-22-18_live.mp4` | 视频号末段只保留直播部分（PyAV 流拷贝到 515.1s；输入栏最后出现在 515.31s） |
| `/run/media/puyu/MyDisk/2026-09-16“汽车人老章”A9拆车（渠道七七）/` | 本批原始素材（外置盘，跑前确认已挂载；抖音 `老章说车` 5 段 + 视频号 `老章拆车` 6 段，均 590×1280，无旋转） |

## 2026-11-11 新增：奇瑞QQ3摩登版上市（渠道七七）2026-09-22 配置（多账号，一账号一份）

| 路径 | 作用 |
|---|---|
| `09-22奇瑞QQ3_抖音QQ汽车.json` | 抖音 6 段（616×1280；行距 45.5、y_phase 26、x_text 84、badge_span 50、wrap_gap_ratio 0.80、wrap_indent、rect [0,665,616,1205]、x2_from=content、x_ignore_from 395 丢右侧讲解卡、account_key=username）→ `out/2026-9-22奇瑞QQ3摩登版上市（渠道七七）/抖音/QQ汽车` |
| `09-22奇瑞QQ3_抖音奇瑞集团.json` | 抖音 1 段（590×1280；行距 43.5、y_phase 21、x_text 80、badge_span 50、wrap_gap_ratio 0.78、rect [0,665,590,1205]、x2_from=content、无 x_ignore_from）→ 同批次 `抖音/奇瑞集团` |
| `09-22奇瑞QQ3_视频号奇瑞QQ.json` | 视频号 7 段（590×1280；行距 41.5、y_phase 16、x_text 30、badge_span 44、wrap_indent、wrap_gap_ratio 0.78、rect [0,645,590,1190]、x2_from=window、account_key=nickname_level_if_masked）→ 同批次 `视频号/奇瑞QQ` |
| `09-22奇瑞QQ3_视频号奇瑞汽车.json` | 视频号 1 段（592×1280；行距 41.5、y_phase 15、x_text 30、wrap_gap_ratio 0.75、rect [0,650,592,1190]、底部广告卡 overlay）→ 同批次 `视频号/奇瑞汽车` |
| `09-22奇瑞QQ3_视频号奇瑞集团.json` | 视频号 1 段（**800×1280**；行距 **32.0**、y_phase 12、x_text 25、badge_span 44、wrap_gap_ratio 0.78、rect [0,690,800,1205]）→ 同批次 `视频号/奇瑞集团` |
| `09-22奇瑞QQ3_视频号奇瑞瑞享生活.json` | 视频号 1 段（**580×1280**；行距 40.5、y_phase 16、x_text 20、badge_span 44、wrap_gap_ratio 0.78、rect [0,645,580,1190]）→ 同批次 `视频号/奇瑞瑞享生活` |
| `09-22奇瑞QQ3_视频号EXEED星图汽车.json` | 视频号 1 段（590×1280；行距 41.5、y_phase 14、x_text 30、badge_span 44、wrap_gap_ratio 0.75、rect [0,665,590,1190]）→ 同批次 `视频号/EXEED星图汽车` |
| `09-22奇瑞QQ3_视频号风云新能源汽车.json` | 视频号 1 段（**888×1920**；行距 **57.5**、y_phase 18、x_text 48、badge_span 44、**wrap_gap_ratio 0.90**（续行 0.82）、rect [0,1050,888,1745]、emoji_workers 1）→ 同批次 `视频号/风云新能源汽车` |
| `09-22奇瑞QQ3_微博奇瑞QQ.json` | 微博 1 段（590×1280；自定义 `weibo_app` 档案：行距 **39.2**（=评论行距 78.5 的一半，见 buglog 2026-11-11）、y_phase 30、x_text 24、badge_span 44、`rank_pill`「榜N」在昵称右边、`wrap_at_text_left`、rect [0,645,590,1190]）→ 同批次 `微博/奇瑞QQ` |
| `out/2026-9-22…/media/dy_qq_22-03-23-18_live.mp4` | 抖音 QQ汽车末段只保留直播部分（PyAV 流拷贝到 3867.7s；输入栏最后出现在 3867.9s；原 74.5min） |
| `out/2026-9-22…/media/dy_jt_18-12-19-48_live.mp4` | 抖音 奇瑞集团单段只保留直播部分（裁到 4780.8s；输入栏最后 4781.0s；原 98.9min） |
| `out/2026-9-22…/media/wx_qq_21-51-22-15_live.mp4` | 视频号 奇瑞QQ 末段只保留直播部分（裁到 1172.6s；输入栏最后 1172.8s；原 24.3min） |
| `out/2026-9-22…/media/wx_qc_18-29-22-09_live.mp4` | 视频号 奇瑞汽车单段只保留直播部分（裁到 5141.7s；输入栏最后 5141.9s；原 241.1min 里只有前 85.7min 是直播） |
| `out/2026-9-22…/media/wx_fy_18-12-22-03_live.mp4` | 视频号 风云新能源汽车单段只保留直播部分（裁到 13677.8s；输入栏最后 13678.0s；原 231.1min） |
| `/run/media/puyu/MyDisk/2026-9-22奇瑞QQ3摩登版上市（渠道七七）/` | 本批原始素材（外置盘，跑前确认已挂载；抖音 2 账号 + 视频号 6 账号 + 微博 1 账号，共 20 段） |

## 2026-11-16 撞库结果落盘结构（全量 21 场）

| 路径 | 作用 |
|---|---|
| `out/<批次>/撞库结果/<场次>/` | 每场一套：`matches.json`、`命中明细.csv`、`未命中明细.csv`、`撞库结果.xlsx`、`README.md`、`撞库清单/*.html`、`标记图/` |
| `out/<批次>/撞库结果/<场次>/标记图/<平台>/<账号目录>/<账号目录-N>/*.jpg` | 命中账号的交付口径图（账号目录下按名单项再分一层） |
| `out/<批次>/撞库结果/<场次>/标记图/未命中/<平台>/<账号目录>/…` | 未命中名单的最近账号图，单独归档 |
| `out/2026-9-22奇瑞QQ3摩登版上市（渠道七七）/.撞库合并/` | 09-22 多账号批次的虚拟交付树（`<平台>/all_users_正面_3张以上` + `segN__<子账号>` 符号链接 + 合并 manifest/judgments）；`match` 的 live 根指到它，HTML 场次名要 `--title` 覆盖，否则取目录名「撞库合并」 |
| `out/10.31/撞库结果/` | 早期单层结果（无 `<场次>/` 层），不在 21 场全量里 |
| `out/2026-1019-1024奇瑞创新大会/撞库结果/10-20_主名单/` | 创新大会抖音场（素材 creation_time=2026-10-20 09:35）；名单用渠道表 10.20 sheet，视频前缀 `/root/livepipe_batches/1019-1024奇瑞创新大会_抖音/videos` → `/run/media/puyu/MyDisk/2026-1019-1024奇瑞创新大会` |

## 2026-11-16 新增：全球车的中国路 2026-09-30~10-06 配置（16 份）

| 路径 | 作用 |
|---|---|
| `09-30_全球车的中国路_{抖音,快手,视频号}.json` | 9.30 三平台（4/2/4 段）；「快手/」里是视频号、「视频号/」里是快手（已按画面换回）→ `out/2026-0930-1006全球车的中国路/09-30/<平台>` |
| `10-01_全球车的中国路_{抖音,快手,视频号}.json` | 10.01 三平台（5/3/4 段）→ 同批 `10-01/<平台>` |
| `10-02_全球车的中国路_{抖音,快手,视频号}.json` | 10.02 三平台（5/2/6 段；**「快手/1」是抖音**，归档到抖音配置）→ 同批 `10-02/<平台>` |
| `10-03_全球车的中国路_{抖音,快手,视频号}.json` | 10.03 三平台（3/2/4 段）→ 同批 `10-03/<平台>` |
| `10-04_全球车的中国路_{抖音,视频号}.json` | 10.04 两平台（各 1 段）→ 同批 `10-04/<平台>` |
| `10-06_全球车的中国路_{抖音,视频号}.json` | 10.06 两平台（各 3 段）→ 同批 `10-06/<平台>` |
| `/run/media/puyu/MyDisk/2026-0930-1006《全球车的中国路》/_live/` | 21 段裁到「直播已结束」之前的 stream-copy 副本（约 29GB），配置 `input.videos` 引用它 |
| `out/2026-0930-1006全球车的中国路/<MM-DD>/<平台>/segN/panels.json` | 16 份配置的 panel 副本（panels 步已跑，parse 前已就绪） |

- 平台档案：抖音 `douyin_app` 行距 44.0 · x_text 86；快手 `kuaishou` 42.0 · x_text 81 ·
  wrap_indent；视频号 `wechat_app` 41.0 · x_text 66 · badge_span 44 · fan_badge_x_max 66 ·
  x_ignore_from 440（丢「若主播7天」订阅卡）。
- 视频号 rect y1 按**场次横幅底 +3** 抬过 banner（`第N站（…）：…` 带冒号，否则被当评论）。

## 2026-11-16 新增：奇瑞「探秘局」2026-10-24 视频号配置（1 份）

| 路径 | 作用 |
|---|---|
| `10-24奇瑞探秘局_视频号.json` | 视频号 4 段（590×1280；seg2/seg4 用裁后副本）→ OSS `直播产生结果/2026-10-24奇瑞探秘局/视频号`；行距 41.5 / x_text 64 / rect [0,660,590,1190]；`input.videos` 读 OSS `web/1/…/直播录屏/奇瑞探秘局/10.24/`，结果写 `直播产生结果/2026-10-24奇瑞探秘局/`（2026-11-19 直写） |
| `out/2026-10-24奇瑞探秘局/media/` | seg2/seg4 裁掉「直播已结束」页的 stream-copy 副本（本地源；OSS 副本在 `奇瑞探秘局/10.24/_live/`） |
| `撞库名单/可用名单/10-24/` | 对应名单 `10-24_探秘局_昵称.txt`（19 个昵称，只有一列；`match` 需 `--platform 视频号`） |

## 2026-11-16 新增：奇瑞「探秘局」2026-10-25 视频号配置（1 份）

| 路径 | 作用 |
|---|---|
| `10-25奇瑞探秘局_视频号.json` | 视频号 2 段（590×1280；seg2 用裁后副本）→ OSS `直播产生结果/2026-10-25奇瑞探秘局/视频号`；行距 41.5 / x_text 64 / rect [0,660,590,1190]；`input.videos` 读 OSS `web/1/…/直播录屏/奇瑞探秘局/10.25/`，结果写 `直播产生结果/2026-10-25奇瑞探秘局/`（2026-11-19 直写） |
| `out/2026-10-25奇瑞探秘局/media/` | seg2 裁掉「直播已结束」页的 stream-copy 副本（本地源；OSS 副本在 `奇瑞探秘局/10.25/_live/`） |
| `撞库名单/可用名单/10-25/` | 对应名单 `10-25_探秘局_昵称.txt`（20 个昵称，只有一列；`match` 需 `--platform 视频号`） |

## 2026-11-16 新增：奇瑞创新大会 2026-10-19（6 个账号 × 6 份配置）

| 路径 | 作用 |
|---|---|
| `10-19奇瑞创新大会_抖音QQ汽车.json` | 抖音 QQ汽车 6 段（590×1280，行距 43.8 / x_text 86 / rect [0,600,590,1196]）→ `out/2026-10-19奇瑞全球创新大会/抖音/QQ汽车` |
| `10-19奇瑞创新大会_抖音奇瑞汽车.json` | 抖音 奇瑞汽车 5 段（同版式；12:05-12:26 缺 21min 素材）→ `…/抖音/奇瑞汽车` |
| `10-19奇瑞创新大会_抖音风云新能源.json` | 抖音 风云新能源 6 段（**大字号**：行距 58.5 / x_text 98 / rect [0,635,590,1196]）→ `…/抖音/风云新能源` |
| `10-19奇瑞创新大会_视频号奇瑞QQ.json` | 视频号 奇瑞QQ 5 段（41.5 / x_text 64 / rect [0,650,590,1190]）→ `…/视频号/奇瑞QQ` |
| `10-19奇瑞创新大会_视频号奇瑞汽车.json` | 视频号 奇瑞汽车 3 段（**592×1280**；rect [0,650,592,1190]）→ `…/视频号/奇瑞汽车` |
| `10-19奇瑞创新大会_视频号风云新能源汽车.json` | 视频号 风云新能源汽车 5 段（同 590 版式）→ `…/视频号/风云新能源汽车` |
| `out/2026-10-19奇瑞全球创新大会/media/` | 6 条末段裁掉「直播已结束」页的 stream-copy 副本（6 条流都在 ≈17:00 结束直播） |
| `out/2026-10-19奇瑞全球创新大会/<平台>/<账号>/segN/panels.json` | 6 份配置的 panel 副本 + `panels.resolved.json`（panels 步已跑） |

- 老配置 `1019-1024奇瑞创新大会_抖音.json` 的素材目录
  `/run/media/puyu/MyDisk/2026-1019-1024奇瑞创新大会/` 已不在盘上；10-19 这批是同一天
  更完整的录制（8h），归档到新场次目录，不复用旧 out 树。

## 2026-11-17 新增：直播看管 OSS 化技术方案

| 路径 | 作用 |
|---|---|
| `livepipe/docs/oss-migration.html` | 技术方案：录屏/结果统一 OSS、dypy 直写、bypy+goofys 环境基线、实测边界（写 9.4–12.5MB/s、冷读 6.6MB/s、小文件 10–13 个/s、无软/硬链、mtime 忽略）、目录契约、P0–P4 迁移计划；含 221GB OSS 存量与 82 段引用的真实映射审计 |

## 2026-11-17 新增：OSS P0 映射清单与开发日志

| 路径 | 作用 |
|---|---|
| `livepipe/tools/oss_ingest/` | OSS 入库工具（stdlib）：`manifest`/`audit`/`sync`/`verify`/`verify-media`/`ingest`/`check-env`/`--selftest`；`common.py` 负责根解析与共享计数口径，`manifest.py` 按事件根建索引并做全片/裁尾匹配 |
| `livepipe/oss_ingest.py` | 薄壳入口（`python3 livepipe/oss_ingest.py ...`） |
| `scripts/build_oss_inventory.py` | P0 编排：两批事件根（0930 50 个可用视频 / 10.19 30 个，跳过 0 字节与临时名）各建一次索引，生成 22 份 manifest、`index.json`、`audit.json`、`summary.json`、`p1-upload-list.csv`（10 列）；`generated_at` 固定，重跑字节一致；P0/P1 两套基线自动切换，`--verify-uploads` 按 dst 核字节 |
| `scripts/p1_upload.py` | P1 补传器：按 `p1-upload-list.csv` 逐条 `.part` → 字节校验 → `os.replace`；已存在且字节相符则跳过；`--dry-run` / `--verify-only`，结束写 `p1-upload-report.json` |
| `scripts/p15_repoint.py` | P1.5 切读：整段取 manifest 的 `segments[].oss`、裁尾取 `p1-upload-list.csv` 的 `src_abs→dst`，只替换配置文本里 `input.videos` 的 JSON 字符串；`--verify` 只核对、`--apply` 幂等写入并备份到 `out/p1.5/backup/<UTC>/`、`--rollback` 整体回滚 |
| `scripts/oss_sync.py` | P2 结果同步：本地结果目录 → OSS 增量复制；size 跳过 + `--sha256`、跳过软链/隐藏文件、直接写正式名（goofys rename 对含 `+` 目录会 404）、3 次重试、4 并发；`--dry-run` / `--verify-only` / `--report`，结尾 `OSS_SYNC_RESULT {json}` |
| `scripts/selftest_oss_sync.py` | `oss_sync.py` 离线自检（30 项：增量/重跑跳过/哈希/软链/隐藏/dry-run/verify/extras/`+` 目录） |
| `scripts/oss_download.py` | P3 下载链路：`live` 跑下载器写 OSS `.part` → 校验字节/时长 → 改名 + manifest，失败不留正式文件；`baidu` bypy 授权/列目录 + PCS 单请求顺序流式写 OSS `.part`（**不落本地暂存**），支持 `--resume` 续传，同一套收尾 |
| `scripts/p2_backfill.py` | P2 回填：外置/本地 out 事件树 → `直播产生结果`；两阶段 `deliverables`（json/all_users/撞库结果）→ `all`；全球车的中国路统一到 `2026-0930-1006《全球车的中国路》/<MM.DD>`；可断点续传 |
| `scripts/selftest_oss_download.py` | `oss_download.py` 离线自检（32 项：live 成功/幂等/失败/违约/字节闸门/dry-run；baidu 直写/非视频/来源/中途断流留 `.part`/缺 flag 拒绝/resume/dry-run） |
| `scripts/p4_cleanup.py` | P4 清盘：`shadow-start/status` 7 天影子期；`audit` 覆盖审计；`plan`；`apply`（影子期满+0 不可删+`--yes`）；`rollback-check`；`migrate-emoji`（表情表迁出外置 out + 改 base_dir） |
| `scripts/oss_relocate_prefix.py` | OSS 前缀迁移：服务端 CopyObject（3GB 秒级；本桶 CopyPart 超时不可用）、同大小跳过、`--verify-only`、报告；从不删源。2026-11-19 把 P1/P2 误写的前缀 `奇瑞汽车/直播看管/{直播录屏,直播产生结果}` 复制到 `web/1/奇瑞汽车/直播看管/` |
| `scripts/oss_purge_prefix.py` | 旧前缀清空（迁移收尾）：先全量 list 源/目标，源里每个对象必须在 `--ensure` 前缀有同名同字节副本（`*/` 占位除外），否则退出 2 一个不删；默认 dry-run，`--delete` 走 `batch_delete_objects`（1000 键/批，并发 8），删完整段源前缀必须为空 |
| `scripts/oss_diff_prefixes.py` | 双向前缀比对：按相对路径分 identical / metadata_diff（同大小异 ETag）/ size_diff / only_old / only_new；`--fill` 只把 only_old 服务端 CopyObject 补到新前缀（永不覆盖 size_diff/metadata_diff），补完重列确认仍缺数 |
| `livepipe/docs/p4-audit-summary.json` | P4 审计摘要（影子期、staging/local_out/external_out 覆盖数字、inputs 检查、表情表迁移、孤儿录屏、回滚检查） |
| `~/livepipe_assets/out/` | P4 后 livepipe 的表情表新家（4 套，base_dir 指向这里；不参与清盘） |
| `out/oss_inventory/2026-11-17/` | 交付物（`out/` 已 gitignore）：22 manifests + 4 份汇总 + 上传清单（P0 29 行 → P1 后 27 行）+ `p1-upload-report.json` / `p1-verify-report.json` |
| `livepipe/docs/oss-inventory-summary.json` | 提交用摘要（totals/acceptance/缺失段/裁尾分析，不含逐段 items） |
| `livepipe/docs/oss-p0-devlog.html` | 本次开发日志（真实数据、内联 SVG/CSS） |
| `livepipe/docs/oss-p1-devlog.html` | P1 补传日志（29 对象 / 46.52GB；落盘流程、实测速度、四层验收、逐条状态） |
| `livepipe/docs/oss-p15-devlog.html` | P1.5 切读日志（22 份配置 / 82 段改读 OSS；22/22 check；两个样片实跑） |
| `livepipe/docs/oss-p2-devlog.html` | P2 结果链路日志（oss_sync 工具、批处理接线、真实任务 664 文件 / 122.94MB 的对象+字节+SHA256 验收、goofys `+` 目录 rename 坑） |
| `livepipe/docs/oss-p3-devlog.html` | P3 下载链路日志（live 直写 3.2GB `.part` 收尾；bypy 目录 → 暂存 → OSS；失败不留正式文件；22 项自检） |
| `livepipe/docs/oss-p4-devlog.html` | P4 影子期与清盘审计日志（覆盖口径、表情表迁移、孤儿录屏补 OSS、回滚检查、7 天后命令） |
| `~/脚本/ssh/{batch_local,batch_remote}.py` | 队列脚本：收/回传核对通过后按 `oss_results_root`/`oss_sync`/任务 `oss_result` 调 `oss_sync.py`；`--oss-only` 只补同步（文件在仓库外）。`local_target()`：`output.dir` 为绝对路径时也取最后一个 `/out/` 后缀，落到 `out/<场次>/<平台>` 事件树 |

## 2026-11-20 约定：配置路径统一 `~/`

| 路径 | 作用 |
|---|---|
| 运行配置（根 `*.json`、`livepipe/*.json`、`livepipe/examples/*.json`、`mock_scale/**/*.config.json`、`mock_scale/mock/names/*.json`） | 路径一律写 `~/...`（2026-11-20 起），不再写 `/home/puyu/...`；外置盘挂载点 `/run/media/puyu/...` 保留 |
| `mock_scale/core/runconfig.py` | `path()` 现在先 `expanduser()`，配置里的 `~/` 才能正确展开 |

## 2026-11-20 新增：奇瑞创新大会 10.20 上午/下午、10.21 配置（22 份）

| 路径 | 作用 |
|---|---|
| `10-20上午奇瑞创新大会_*.json` | 10 份：抖音（奇瑞集团/奇瑞汽车电子/奇瑞汽车）、视频号（风云新能源 888×1920 / 奇瑞QQ / 奇瑞集团 / 奇瑞汽车 800×1280 紧凑档）、微博（风云新能源 720×1560 / 奇瑞QQ 590×1280 / 奇瑞汽车 750×1334） |
| `10-20下午奇瑞创新大会_*.json` | 6 份：抖音（风云新能源 / QQ汽车 / 奇瑞汽车，SVID 分段）、视频号（风云新能源⚠与抖音逐字节相同 / 奇瑞QQ / 奇瑞汽车） |
| `10-21奇瑞创新大会_*.json` | 6 份：抖音（风云新能源 6 段 / QQ汽车 7 段 / 奇瑞汽车 6 段）、视频号（风云新能源 6 段 / 奇瑞QQ 7 段 / 奇瑞汽车 3 段；视频号素材待下载） |
| 产物根（OSS） | `~/oss-bucket/web/1/奇瑞汽车/直播看管/直播产生结果/2026-10-20奇瑞全球创新大会/{上午,下午}/<平台>/<账号>/`、`.../直播产生结果/2026-10-21奇瑞全球创新大会/<平台>/<账号>/`；表情表在 `.../直播产生结果/out/<平台>_emoji/` |
| 平台档案 | 抖音 590×1280：43.8 / x_text 86 / rect [0,672,590,1196]；视频号手机：41.5 / 64 / [0,650,590,1190]；视频号 888×1920：62.5 / 96 / [0,1030,888,1740]；视频号 800×1280 紧凑：32.5 / 20 / [0,660,800,1180]；微博：590 档 39.2/24、720×1560 档 40/35、750×1334 档 52/33 |

## 2026-11-22 新增：五个新场次 27 份配置（素材仅在百度盘，入库后跑）

| 路径 | 作用 |
|---|---|
| `11-0{8,9}CTCC瑞虎8泉州站_{抖音,快手,视频号}.json` | CTCC 瑞虎8 泉州站（百度 `/直播录屏/11.8-11.9CTCC瑞虎8泉州站直播/11.0{8,9}/<平台>/`）→ OSS `直播录屏/<同路径>`、产物 `直播产生结果/<同路径>` |
| `11-1{0,1,2}双11瑞虎_{抖音,快手,视频号}.json` | 奇瑞双11 瑞虎（`/直播录屏/11.10-11.12奇瑞双11瑞虎直播/`；11.10 抖音在 `抖音/奇瑞/`） |
| `11-11风云T7_抖音.json` · `11-12风云T7_{抖音,视频号}.json` | 风云T7（`/直播录屏/11.10、11.12风云T7直播/`；11.11 单文件直接放日期根下，画面是抖音；11.12 抖音为大字号版） |
| `11-1{7,8,9}瑞虎9猎鹰700长测_{抖音,快手,视频号}.json` | 瑞虎9猎鹰700 长测（`/直播录屏/11.17-11.19瑞虎9猎鹰700长测/`；11.18 抖音 SVID 从 `_2` 起、视频号只 1 段） |
| 平台档案 | 抖音 43.8/84/50（T7 11.12 大字号 58.5/100/47）；快手 60 泡式 105/74、45 平铺 82/55、41.5 档 78/55；视频号 41.5/68/50 + wrap_indent |
| 尾部 | 除双11 11.10、T7 11.11、T7 11.12 抖音外，末段都结束在「直播已结束」页，配置头已标「跑前裁尾」 |
| `/tmp/`（一次性） | 远程版式测量用：`list_baidu.py` / `inventory.py` / `sample.py`（PCS Range 本地 HTTP 代理）/ `measure.py` / `slice.py` / `tails.py` / `tail_ocr.py` / `gen_configs.py` —— 未入仓 |

## 2026-11-23 修复：wechat_compact 平台档案名

| 路径 | 作用 |
|---|---|
| `livepipe/tools/export_user_images/common.py` | `PLATFORM_CN` 补 `wechat_compact→视频号`（决定 export 段级导出目录名） |
| `livepipe/tools/verify_run/common.py` | 同一份 `PLATFORM_CN` 同步（verify 按平台名找导出目录） |
| `livepipe/tools/list_match/common.py` | `PLATFORM_LABELS` 同步（撞库读交付树 manifest 的平台名） |
| `livepipe/tools/export_user_images/selftest.py` | 加 `platform_dir("wechat_compact")=="视频号"` 断言 |

## 2026-11-23 新增：奇瑞创新大会 10.22 / 10.23 / 10.24 配置（18 份）

| 路径 | 作用 |
|---|---|
| `10-22奇瑞创新大会_{抖音QQ汽车,抖音风云新能源,抖音奇瑞汽车}.json` | 10.22 抖音 3 账号（8/6/7 段，SVID_20261022_0824xx）→ 产物 `直播产生结果/2026-10-22奇瑞全球创新大会/抖音/<账号>` |
| `10-22奇瑞创新大会_{视频号奇瑞QQ,视频号风云新能源,视频号奇瑞汽车}.json` | 10.22 视频号 3 账号（7/6/4 段；风云目录名是 `风云新能源汽车`）→ 同场次 `视频号/<账号>` |
| `10-23奇瑞创新大会_*.json`（6 份） | 10.23 抖音 7/8/7 段、视频号 8/7/4 段 → `…/2026-10-23奇瑞全球创新大会/<平台>/<账号>` |
| `10-24奇瑞创新大会_*.json`（6 份） | 10.24 抖音 9/7/9 段、视频号 7/6/3 段 → `…/2026-10-24奇瑞全球创新大会/<平台>/<账号>` |
| 素材（百度盘） | `直播录屏/10.2{2,3,4}/<平台>/<账号>/`，合计 120 段（10.24/视频号/奇瑞探秘局 是重复素材，未建配置） |
| 版式 | 抖音：QQ/奇瑞汽车 590×1280（43.8 / x_text 86 / rect [0,672,590,1196]）、风云新能源 **616×1280（行距 46.0 / rect [0,672,616,1196]**）；视频号：奇瑞QQ/风云 590、奇瑞汽车 592（41.5 / x_text 64 / 上升 rect [0,650,<w>,1190]） |
| 尾部 | 18 个末段里 16 个 -20s/-4s 两帧都是「直播已结束」推荐页（配置头已标裁尾）；10.23 视频号奇瑞QQ 末尾仍在直播，10.24 视频号风云在最后 ~20s 结束 |
| 重复素材 | `10.25/1/` = `奇瑞探秘局/10.25/下午/`；`10.24/视频号/奇瑞探秘局/{1,2}` = `奇瑞探秘局/10.24/{上午,下午}`（同大小同 MD5），只按后者建配置 |

## 2026-11-25 新增：内部账号清单自动拆分 + 映射配置

| 路径 | 作用 |
|---|---|
| `撞库名单/split_internal_lists.py` | 通用拆分器：自动识别表头（`抖音` / `抖音-账号` / `快手9.00-13.00` / `视频号/13.00-20.00`），按「表头行 → 下一个表头行 / 小标题 / 录屏网盘标记」切块，支持上下多场与左右并排两场；输出 `内部名单/<MM-DD>/<slug>.csv` + `_<平台>.txt` + 多账号时 `_<平台>_<账号>.txt` |
| `撞库名单/内部名单/manifest.json` | 机读清单：源表 sheet / 表头行 / 列号 / 人数 / 文件 |
| `撞库名单/内部名单/映射配置.json` | 每块每平台每账号 → 运行配置 `file` / `name` / `output_dir`；未匹配写 `config_error` + `candidates` |
| `撞库名单/内部名单/映射结果.json` | 同一映射的紧凑版（sheet → 场次 → 平台 → 账号/人数/config/output_dir） |
| `撞库名单/内部名单/README.md` | 人看索引 + `livepipe match` 跑法 |
| 配置匹配 | 在仓库根 + `旧配置json/` 扫 `*.json`（正则取 `name`/`dir`），按日期 + 平台 + 账号 + 3-gram 场次名打分；无账号配置看账号名是否在配置文件名里 |

## 2026-11-27 新增：解析提速取证报告

| 路径 | 作用 |
|---|---|
| `reports/ocr-speed/index.html` | 自包含 HTML（标注图 base64 内嵌）：207 段真实产物、单帧成本、并行 OCR 的 Amdahl 上限、2 核并发实测、提速优先级 |
| `reports/ocr-speed/frame-comments.jpg` | 10-03 快手 seg2 t=3287 的真实标注图裁剪（HTML 已内嵌一份，可删） |

## 2026-11-27 新增：帧级多进程方案（不改代码）

| 路径 | 作用 |
|---|---|
| `reports/ocr-speed/index.html` | **方案主入口**：原提速报告 + §「整帧并行：16 核 1.62×，2 核仍无收益」+ §「行级颜色预筛：小切片骗了我们」+ §「3 级模板表：16 个模板门控，全表确认」（Top-16 快扫 + 命中后全表确认，24,063 行结果 100% 一致，表情阶段 7.4×；**状态：方案保留，未来再开发，未实施**）；首页 KPI、结论、提速表、页脚均已同步。实验脚本在 `/tmp/prefilter/`（未入仓） |
| `livepipe/docs/frame-workers-plan.html` | 独立版方案（同源内容，自包含 HTML）：机制图、实测、内存、选型与验收；与报告 §frames 保持同数字 |
| `livepipe/parsing/ocr/video_rows.py` | 原型实现（未提交）：`frame_workers>1` 时 ProcessPoolExecutor(spawn) + `_worker_init`（每 worker 一份 OCR 引擎/表情表）+ pending 窗口 2×N；`_process_frame` 与串行共用 |
| `livepipe/config/args.py` · `config/defaults.py` · `parsing/cli/parser.py` | `parse.frame_workers` / `--frame-workers`（默认 1，与旧行为逐字节一致） |

## 2026-11-29 新增：审图台 spec（导航 / 公共规范 / 单页）

| 路径 | 作用 |
|---|---|
| `spec/_导航地图.md` | 8 个页面清单、路由、P0/P1/P2、Mermaid 跳转图、全局 URL 参数与数据契约 |
| `spec/_公共规范.md` | 色板（浅/深）、字体字号、间距/圆角、布局断点、组件规则、键盘、内容规范、禁止事项 |
| `spec/01-登录与入口.md` | 审图员 token 换会话；管理员独立用户名密码；不存在/过期/吊销/密码错误分别拒绝并写审计 |
| `spec/02-批次总览.md` | 三类图 KPI、来源卡、批次表、健康条 |
| `spec/03-交付图审图.md` | 交付图 16,015 的树/网格/灯箱/原因/状态 |
| `spec/04-撞库标记图审图.md` | 撞库 14,875（命中/未命中）、名单→账号、CSV |
| `spec/05-训练复核.md` | 3,989 横条、不通过移到 `review/不通过/`、审完才 build |
| `spec/06-审核完成与导出.md` | 完成检查、dataset 门禁、CSV/XLSX/rejected.jsonl |
| `spec/07-审计与设置.md` | 审计日志；管理员新建/轮换/吊销 token、登录链接、健康、保留策略 |
| `spec/08-图片查看器.md` | 全局灯箱：三类图 + 补图结果；点击放大、← → 切图、键盘、差异 |
| `spec/09-补充图.md` | 补图计划：场次+平台、撞库优先/交付补位、min/avg、正态 + 假≤真、expand_produce 出片、前置门禁、真实用户池与验收 |
| `spec/10-补图结果.md` | 补图结果：按账号树/搜索筛选、真/假 badge、细分原因、不通过自动补、失败3转人工、真图可删、假≤真、前置门禁、接口与验收 |

## 2026-11-27 新增：审图服务方案（图片走 CDN）

| 路径 | 作用 |
|---|---|
| `reports/review-service/index.html` | 自包含 HTML 方案（594 KiB）：三类图（交付 / 撞库标记 / 训练复核）总账、架构图（浏览器 → CDN → OSS）、内容寻址与缩略图实测、审图服务 / 数据模型 / UI 示意、训练复核移动与完成门禁、登录验证与 token 管理、成本与验收；真实样例图（交付图、未命中标记图、训练横条）base64 内嵌，无外链资源 |
| `reports/review-service/prototype.html` | 单文件可交互原型（5.4 MiB，仅 PC）：先选场次+平台；登录分两条（审图员 token：有效/过期/吊销/不存在；管理员 `/admin/login` 用户名密码）+ 角色；管理员 token 管理（新建/轮换/吊销/登录链接）；总览 / 交付 / 撞库 / 训练 / 完成导出 / 审计 / 灯箱；全选待审 + 批量通过/不通过；`/supplement` 补图计划页（场次+平台、先撞库后交付、min/avg 正态、假≤真、前置门禁 2/2）；`/results` 补图结果（账号树、真/假 badge、通过/不通过、自动补、失败3转人工、原因细分、真图删除、灯箱放大与左右切图）；真实样例图 base64 内嵌；审核状态、审计、token、完成门禁存 localStorage。可直接打开，演示数据 |


## 2026-11-30 新增：审图台真实服务（review_service）

| 路径 | 作用 |
|---|---|
| `review_service/main.py` | FastAPI 路由：审图员 token / 管理员用户名密码登录、会话、工作区、列表、审核/批量、审计、CSV、token 管理、缩略图/原图、健康、扫描；`/api/stats`、`/api/items`、`/api/accounts`、`/api/export.csv` 支持 `time_slot`/`sub_account`（只缩交付，门禁按整个工作区） |
| `review_service/auth.py` | token SHA-256、Fernet 加密落库、PBKDF2 管理员密码、opaque 会话、登录限流/锁定、审计写入 |
| `review_service/db.py` | SQLite WAL schema：items/reviews/reviewers/admins/sessions/audit/meta |
| `review_service/indexer.py` | 扫描结果树（默认 OSS `直播产生结果`，auto 回落本地 `out/`）：交付 `all_users_正面_3张以上`（带 `time_slot` 时间目录、`sub_account` 子账号；日期 10-03→10.03 归一）、撞库 `标记图`（命中/未命中）、可选 dataset；跳过 `seg*/frames/panels/out`，交付/撞库遍历互相剪枝（交付不进 `撞库结果`/`标记图`，撞库不进 `all_users_*`），FUSE 上不逐文件 stat；数量较上次骤降 >40% 时保留旧索引并写 `index_warning`；后台线程 + 索引状态 |
| `review_service/images.py` | Pillow 按需 WebP 缩略图、缩略图缓存、CDN/local URL 适配点 |
| `review_service/config.py` | 环境变量配置（OUT/OSS_RESULTS/INDEX_SOURCE/DATASET/DATA_DIR/SECRET/SEED_DEMO/JEV_*/LOCAL_VERIFY_MAX_ROI_HEIGHT 等） |
| `review_service/supplement.py` | 补图计划/结果：计划生成、执行 job（blocked/queued/callback）、结果按账号审查、自动/人工补位、恢复、真图删除修剪；`file_ready` 保证无文件假图不可通过 |
| `review_service/dataset_ops.py` | 训练复核：不通过物理移动到 `不通过/`、撤销移回、rejected.jsonl 同步、完成门禁、dataset build（blocked/queued/done） |
| `review_service/PLAN-JEV.md` | JEV 审图 v1.1 冻结实施计划：三张表、rejects/jev 函数与路由契约、main/indexer 接线、前端四条路由、路径安全与验收 |
| `review_service/rejects.py` | 不通过库：交付/撞库人工拒绝物理移动 + manifest + 撤销 + 统计/CSV；扫描后 reconcile 防止迟到 UPSERT 重新激活 |
| `review_service/jev.py` | JEV 决策代理：三来源提示词版本/回滚、choice/score/noul 调用、决策落库、422/429/451/超时/缺 key 回退人工、raw_json 脱敏；兼容真实 `answers` 包裹并用 `legend` 把索引分折算到 0–10；网关 502 中的地区限制归类为 `region_unavailable`；服务端后台批量任务（`jev_batch_jobs`、并发池、进度/停止、连续失败熔断）与 https+代理 keep-alive 连接复用；auto 模式三分类（通过/未通过写 reviews、人工留队）、人工优先、一次性回填影子决策；三来源提示词改为绿框完整性 + 通过/未通过/人工语义（delivery-v4/marker-v3/dataset-v3）；`JEV_MANUAL_POLICY=reject` 把非 review 的人工项自动按未通过落库（含一次性回填），status 暴露 `manual_policy/manual_pending`；`/jev/scope` 返回审核状态通过/人工（未审）/未通过分布，启动页可点击跳筛选；`POST /jev/reset` 把已审项重置为未审（只删 JEV/本地校验行，人工保留）；批量任务按本批累计 pass/manual/reject 计数，进度弹窗实时显示；`POST /jev/local_verify` 读交付 `manifest.json` 的 `roi/content` 做本地确定性校验（无第二昵称/冒号、无重复文字、纯表情有效 → pass；绿框超过 `LOCAL_VERIFY_MAX_ROI_HEIGHT` 时查同段 `comments.jsonl`，只有内容可拆成两条已知评论才判合并；合并/重复/非正面 → reject；缺 manifest 保持原状），人工行永不覆盖，写 `actor_type=local`；`verdict=review`（模型明确要求人看）在 `_suggest`/`_effective_suggestion` 中始终留人工，不会被 `manual.max_score` 或 `JEV_MANUAL_POLICY=reject` 改写成未通过，`backfill_manual_rejects` 也跳过 review；本地校验新增 `_text_contrast`（ROI 灰度 p95−p10，`LOCAL_VERIFY_MIN_TEXT_CONTRAST` 默认 150）抓淡出/半透明评论 `text_faded`，重复短语只在片段是 `comments.jsonl` 整条已知评论时才判 `content_repeated`；纯 JEV 判图：`JEV_SEND_IMAGE=1` 时把整帧 base64 放进 `assets` 发 `jev-preview`，state 带 `图像=img1（指纹=sha1）`，指纹进幂等键，文件缺失/超限回退纯文本；`pass` 未达阈值不被 manual policy 打成未通过 |
| `review_service/training.py` | 训练复核独立模块：OSS `训练数据/` 数据集列表、从场次生成审图数据（`livepipe.dataset review`，按 `(场次,平台)` 建录屏索引重映射，含嵌套日期场次与 `_live` 区间回找）、任务表 `training_jobs`（`skipped_json` 记缺失段落）、local 执行器「先入队返回 + 后台 prepare/run」、`/api/training/jobs/{id}/log` 日志尾部、`/api/training/*` |
| `review_service/tests/` | `test_supplement.py` 补图单测；`test_dataset_ops.py` 训练移动/完成/build；`test_indexer.py` 遍历剪枝与扫描数量骤降保护；`test_training.py` 训练数据列表/视频映射/生成任务；`test_integration.py` 8799 隔离实例端到端 |
| `review_service/static/index.html` | PC 版前端：登录、两级入口（审图/训练复核 → 传统/JEV）、传统审图四级联动、训练复核（数据集列表/从场次生成/人工审图/建立数据集）、灯箱、批量、补图、完成导出、审计与 token；JEV 启动页提交服务端后台任务并轮询进度/停止/恢复任务横幅；新增「本地校验 manifest」卡片（dry-run 预览通过/不通过/未知/人工保留 → 确认应用），JEV 审图默认只看「人工」，筛选为 人工/通过/未通过 |
| `review_service/__main__.py` | `python -m review_service` 启动入口 |
| `review_service/README.md` | 启动、配置、数据布局、API、安全与已知限制 |
| `review_service/docs/JEV审图方案.html` | JEV 审图方案（HTML，含流程图、真实示例图与标准标注画法）：`POST https://jevmodel.org/v1/systemone`，choice/score/noul 预筛，影子模式 → 高置信自动通过，错误/低置信回人工；密钥只在服务端 |
| `review_service/docs/审图台入口方案.html` | 入口与训练数据方案 v2（HTML，含流程图 + 7 张页面原型）：一级 审图/训练复核，二级 传统/JEV；训练复核读 OSS `训练数据/`，为空时「选场次 → 生成审图数据 → 人工审图 → 建立数据集」；真实数据与改动清单 |
| `review_service/PLAN.md` | 多 agent 开发的冻结计划：接口契约、SQLite 表、工作流文件范围、验收清单 |

## 2026-12-03 新增：JEV 交付/撞库本地审图 + 补图结果网络审查

| 路径 | 作用 |
|---|---|
| `review_service/config.py` | 新增 `JEV_LOCAL_SOURCES`（默认 `delivery,marker`）：本地代码审图的来源；置空=全部走 JEV |
| `review_service/jev.py` | `decide()` 对 local 来源短路到 `_local_decide()`（读 manifest，不调用网络）；`local_verify_delivery` 支持 marker；`_marker_parts` / `_delivery_index_for` / `_manifest_entry_for_marker` 按「同场次/平台/账号目录/文件名」回查交付 manifest（文件缺失时退到同账号 manifest）；新增 `judge_image()` 供补图结果发图判图；`PROMPT_SOURCES` 增加 `supplement` 提示词（`supplement-v1`） |
| `review_service/supplement.py` | 新增 `jev_review_results()` 与 `POST /api/supplement/plan/{plan_id}/jev-review`：待审假图发 `jev-preview` 判图，通过/不通过写回结果（不通过沿用自动补位），`dry_run` 只统计 |
| `review_service/static/index.html` | 启动页：交付/撞库都显示「本地校验 manifest」，本地来源确认弹窗改为「本地审图」；状态条显示本地来源；补图结果页新增「JEV 审查待审」按钮（本账号 / 计划前 50） |
| `review_service/tests/test_jev.py` | 撞库本地校验、local decide 路由、PROMPT_SOURCES 校验；测试环境 `JEV_LOCAL_SOURCES` 显式置空以覆盖网络 stub |
| `review_service/tests/test_supplement.py` | 补图结果 JEV 网络判图：dry-run、assets、pass/reject 落库、自动补位 |
| `.env.example` / `review_service/README.md` | 新增 `JEV_LOCAL_SOURCES` 说明；本地校验覆盖撞库；补图 JEV 接口文档 |

## 2026-12-03 追加：撞库补图回查与原因码

| 路径 | 作用 |
|---|---|
| `review_service/jev.py` | `_marker_date_part` 从标记图路径提取日期（支持 `[<run>/]`）；`_marker_platform_dir` 找同级 `<批次>/<日期>/<平台>`；`_marker_rendered_accounts` 用 `stream_segments/load_seg_accounts/pick_comments` 建「账号目录→评论」索引；`_marker_rendered_entry` 用文件序号回查；`_manifest_entry_for_marker` 未命中不再提前返回，交付查不到时回落段记录；`_local_verify_row` 对 miss 保持 unknown（`marker_miss_needs_human`），补图跳过标签判断；`local_verify_delivery` 返回 `unknown_reasons` |
| `review_service/static/index.html` | `REASONS.marker_hit` / `marker_miss`（新增 wrong_person / should_match），`markerReasonList(kind)` 按命中/未命中取原因；本地校验预览显示未知原因明细 |
| `review_service/tests/test_jev.py` | 新增补图回查单测（seg `users.jsonl` + 文件序号 → 命中通过、未命中留人工） |
| `review_service/README.md` | 本地校验文档补充补图回查、未命中必须人工、unknown_reasons |

## 2026-12-03 追加：外置盘场次索引与补图命令真实根

| 路径 | 作用 |
|---|---|
| `review_service/indexer.py` | `_prune_walk` 跳过 `.` 开头的隐藏目录（外置盘 `.撞库合并` 不再索引成假场次）；`REVIEW_EXTRA_ROOTS` 合并额外结果根，按规范化路径去重 |
| `review_service/.env` | `REVIEW_INDEX_SOURCE=local` + `REVIEW_EXTRA_ROOTS=/run/media/puyu/C0DE6A4BDE6A39B4/out`（只读本地盘，不接 OSS） |
| `review_service/supplement.py` | 新增 `_item_root()`：用 `items.abs_path` 去掉 `rel_path` 反推语料真实根；`build_commands` 用它生成 `--source`，额外根场次不再错误指向 `repo/out` |

## 2026-12-03 追加：视频号灰字与标点冒号

| 路径 | 作用 |
|---|---|
| `review_service/config.py` | 新增 `LOCAL_VERIFY_MIN_TEXT_CONTRAST_WECHAT`（默认 60）：视频号最新评论行是半透明灰字，使用更低对比度阈值 |
| `review_service/jev.py` | `_colon_merges_comment(content, height, max_height)`：高框仍按冒号判合并；短框只有冒号前是长前缀（≥6 字符且 ≥4 汉字）才判合并，放过 `眼睛：…`、`15.2:1…` 这类标点冒号；`_local_verify_row` 按平台选择对比度阈值 |
| `.env.example` / `review_service/README.md` | 增加视频号阈值配置与短框冒号规则说明 |
| `review_service/tests/test_jev.py` | 新增视频号灰字不误判淡出、短框标点冒号不误判合并两个回归用例 |
| `review_service/static/index.html` | 补图计划表单/摘要/执行状态中文化：最低张数、平均张数、目标用户数、随机种子；状态映射为未提交/已阻塞/已入队/执行中/已完成/失败 |

## 2026-12-03 追加：补图正文与名字生成

| 路径 | 作用 |
|---|---|
| `review_service/supplement.py` | 计划支持 `mock_users/mock_fake_total`（shortage 时生成中文名用户）；命令拆 `expand/body/mock` 三段；`supplement_results.body_text` 与回调 `texts`/`report.json` 自动读取；生成用户不受「假≤真」限制；计划/结果 CSV 增加生成用户/正文列 |
| `mock_scale/core/batch_body.py` | 新增 `--only-synthesized`（只处理扩图 manifest 的 synthesized 条目）、`--spread`（按账号目录轮转）、`--seed`、`--max-base-reuse`、`--geom-source`（原语料几何按 `base_from` 映射到扩展图） |
| `mock_scale/core/upstream_geom.py` | manifest `segments[].out` 为不可读绝对路径时，按段名在平台目录下找 `segN/comments.jsonl` |
| `review_service/config.py` / `.env.example` | 新增 `REVIEW_SUPPLEMENT_BODY=1` |
| `review_service/tests/test_batch_body_selection.py` | 目录轮转、synthesized 过滤、base 复用上限三个单测 |

## 2026-12-03 追加：真实用户缺口 mock 正文

| 路径 | 作用 |
|---|---|
| `review_service/supplement.py` | `supplement_plans.mock_body`；cap_hit/min_unmet 用户打 `mock_body` 标记；命令新增 `mock_body`（batch_produce `--base-labels prefer_non_positive`，名字 = 真实账号，`exclude_dirs` 排除自己的交付目录）与 `mock_body_text`（batch_body 重写正文）；生成用户目标改为 `min_images`；计划详情返回 `pools.bodies` / `pools.mock_accounts`；CSV 增加 `mock_body` |
| `mock_scale/core/batch_produce.py` | 名单支持 `exclude_dirs`（Target.exclude_dirs，plan_round/尽力补位都过滤）；`--base-labels` 增加 `prefer_non_positive`（无标签图时回退 all）；`label_allowlist` 空集会显式报错（prefer 除外） |
| `mock_scale/core/batch_body.py` | batch_produce 清单的 `source` 参与 `--geom-source` 映射与 `_base_cap_filter` 底图复用计数 |
| `review_service/static/index.html` | 表单「缺口补法 · mock 正文」勾选；标记/筛选/摘要显示 mock 正文；新增「生成池」面板展示正文池与生成账户池 |
| `review_service/tests/test_batch_produce_names.py` | exclude_dirs 解析、prefer_non_positive 回退、plan_round 排除目录 |
| `review_service/tests/test_supplement.py` | mock_body 标记与命令、生成用户张数、计划池展示、dedupe 区分 expand/mock_body |

## 2026-12-03 追加：假图 ≤ 真图开关

| 路径 | 作用 |
|---|---|
| `review_service/supplement.py` | `supplement_plans.fake_le_real`（默认 1）；关闭时抽样不再按 2×真图截断并打 `over_real`；`_plan_allows_over_real` 驱动 materialize 截断、`_active_fake_cap`、`_trim_fakes`、`reachable_target`；计划 CSV 增加 `over_real` |
| `review_service/static/index.html` | 表单「假图约束 · 假图 ≤ 真图」勾选；摘要/KPI 显示开关；`over_real` 标记与筛选 |
| `review_service/tests/test_supplement.py` | 关约束后的抽样/over_real、假图多于真图的 materialize、删真图不裁剪、dedupe 区分 |

## 2026-12-03 追加：直播全部评论底图池

| 路径 | 作用 |
|---|---|
| `review_service/supplement.py` | `_all_comments_root` / `_all_comments_corpus` / `_manifest_user_dirs`：mock 正文优先用 `REVIEW_ALL_COMMENTS_ROOT` 下的全量评论池，否则交付池；命令带 `base_pool`/`base_source` |
| `review_service/config.py` / `.env.example` | 新增 `REVIEW_ALL_COMMENTS_ROOT`（布局 `<root>/<场次>/<日期>/<平台>/all_users_<全部标签>_1张以上/manifest.json`） |
| `review_service/static/index.html` | 计划摘要显示底图池口径；命令行显示「底图池：直播全部评论/交付池」 |
| `review_service/tests/test_supplement.py` | `test_mock_body_prefers_all_comments_pool`：全量池 source/geom/exclude_dirs/base_pool |

## 2026-12-03 追加：本机执行器与进度条

| 路径 | 作用 |
|---|---|
| `review_service/supplement.py` | `REVIEW_SUPPLEMENT_EXECUTOR=local`：后台单 worker 队列串行跑命令；`_run_local_command` 剥 `--quiet`、抓 `n/m` 推子进度；`_collect_local_produced` 回收产出；`fail_stale_local_jobs` 重启清理 |
| `review_service/supplement.py` | `supplement_jobs` 新增 `progress` / `progress_text` / `log_tail`；`_job_dict`、`_run_payload` 一并返回 |
| `review_service/main.py` | lifespan 启动时调用 `supplement.fail_stale_local_jobs(conn)` |
| `review_service/static/index.html` | local 任务显示进度条、百分比、阶段文本与日志尾巴；3 秒轮询 `/status` |
| `review_service/.env` / `.env.example` | 本机启用 `REVIEW_SUPPLEMENT_EXECUTOR=local`；模板说明 local/callback/none 三种模式 |
| `review_service/tests/test_supplement.py` | local 入队、命令成功/失败、产出回收、重启清理、body 输出优先 |
| `review_service/README.md` | 补图执行链补充本机执行器、进度落库与前端轮询说明 |

## 2026-12-03 追加：expand_plan 缺账补跑

| 路径 | 作用 |
|---|---|
| `review_service/supplement.py` | `build_commands` 在语料缺 `expand_plan.json` 时先插 `expand_plan` 段（`--mode plan`）；`_local_writes_oss` / `_is_under_path` 阻止本机执行器写 OSS 语料根 |
| `review_service/tests/test_supplement.py` | `test_build_commands_adds_plan_stage_when_missing`：缺账插段、有账跳过 |
| `review_service/tests/test_integration.py` | 按 stage 找 expand，断言首条为 expand_plan |
| `review_service/README.md` | 补图执行链补充 expand_plan 补账说明 |

## 2026-12-03 追加：expand 逐用户目标（targets-json）

| 路径 | 作用 |
|---|---|
| `mock_scale/expand/expand_produce.py` | P1 新增 `--targets-json {dir: target_total}`：只规划列出的用户、按目标总张数算缺口，覆盖 `--ratio/--min-images` 的默认 1.6×口径 |
| `review_service/supplement.py` | `build_commands` 每语料写 `targets_<slug>.json` 并先跑 `expand_plan` 段（已有账也重排），修复大户占底图、小户 0 张 |
| `review_service/tests/test_supplement.py` | `test_build_commands_plans_exact_targets`：targets JSON 只含要补用户且值等于 target，已有账仍重排 |
| `review_service/README.md` / `.env.example` | 补图执行链说明逐用户目标与 OSS 保护 |

## 2026-12-04 追加：rows.jsonl 行级直出 mock

| 路径 | 作用 |
|---|---|
| `mock_scale/rows/rows_mock.py` | 行级直出：交付原帧去绿框当画布 → 按 rows.jsonl 选行 → 擦气泡内墨迹（保底/描边/emoji）→ 写目标名（量测青色 + 自己完整徽章或贴左）→ 按可用宽度随机选正文 → 画交付同款绿框；输入 `--source/--targets/--out`，输出 `report.json` |
| `data/rows-mock/<date>/targets.json` | 每段逐用户缺口（来自 est need；含昵称，本地流转，勿提交） |
| `data/rows-mock/<date>/out/` | 生产图 `<用户目录>/rows_N.png` + `report.json`（本地，勿提交） |
| `data/rows-mock/validate.py` | 复核：完成数、正文填充率、绿框残留、同名重复 |
| `data/rows-mock/run_final_all.sh` | 六段并发跑批入口（09-30/10-01/10-02/10-03/10-04/10-06） |

## 2026-12-04 追加：rows_mock 全量直播数据模式

| 路径 | 作用 |
|---|---|
| `mock_scale/rows/rows_mock.py --frames <抖音根>` | 直接扫 `seg*/frames/*_roi.jpg` 当画布（实验用；这些帧其实是 OCR 调试图，生产不用） |
| `mock_scale/rows/rows_mock.py --passes N` | 每遍每画面最多出 1 张；多遍+`used_tc`/`used_rows` 保证同户同画面不重复、同画面不重复用同一行 |
| `data/rows-mock/2026-1019-1024/targets.json` | sup-390e0c22b5f3 的 193 户缺口合计 6,311（本地，含昵称） |
| `data/rows-mock/2026-1019-1024/out/` | 生产图 6,311 张 + `report.json` + `validation.json` |

## 2026-12-04 追加：直播帧从视频重抽（全量 12,060 帧）

| 路径 | 作用 |
|---|---|
| `mock_scale/rows/extract_live_frames.py` | 按 `seg*/frames/*_roi.jpg` 的 t + ffprobe pts 表从原视频抽干净帧；输出 `<out>/segN/frames/<t>.jpg` + `segN/rows.jsonl` 软链，直接喂 `rows_mock --frames` |
| `data/rows-mock/2026-1019-1024/pts/pts_N.txt` | 四段视频逐帧 pts（ffprobe frame=pts_time，本地导出） |
| `data/rows-mock/2026-1019-1024/videos.json` | seg→本机视频副本映射（/home/puyu/livepipe_videos/10.20上午/*.mp4） |
| `data/rows-mock/2026-1019-1024/frames/` | 12,060 张干净画布（1.8G，本地，含昵称勿提交） |
| `data/rows-mock/2026-1019-1024/out_live/` | 在 12,060 帧上跑出的 6,311 张，每张画布唯一 |

## 2026-12-05 追加：审图台最终交付导出

| 路径 | 作用 |
|---|---|
| `review_service/delivery.py` | 交付包导出：从补图计划结果/交付树收集真图+补图，按客户目录命名、q80 JPEG、后台 worker + 进度、`ZIP_STORED` 打包、保留最近 N 份 zip；`delivery_exports` 表 |
| `review_service/tests/test_delivery.py` | 6 条单测：目录/编号/zip、只导 pass、无计划回退、缺文件跳过、409、空结果失败 |
| `review_service/static/index.html` | 「补图结果」「完成与导出」页新增交付导出按钮、参数弹窗、进度轮询、历史下载 |
| `review_service/config.py` | 新配置 `REVIEW_DELIVERY_EXPORT_ROOT` / `REVIEW_DELIVERY_KEEP` |
| `review_service/db.py` | 启动时创建 `delivery_exports` 表 |
| `review_service/main.py` | 挂载 delivery router；启动时 `fail_stale_exports` |
| `review_service/README.md` / `.env.example` | 交付导出结构、接口与配置说明 |

## 2026-12-05 部署：live-audit.cantotimes.com（work1 47.93.88.128，服务器侧，不在仓库内）

| 路径 | 作用 |
|---|---|
| `/root/LiveMonitorMockScale` | work1 上的仓库副本；审图台从这里启动（不等于本机未提交改动） |
| `/root/LiveMonitorMockScale/.venv-review` | 服务专用 venv（fastapi/uvicorn/Pillow 等） |
| `/etc/systemd/system/review-service.service` | `python -m review_service`，`Restart=always`，enabled |
| `/etc/nginx/sites-available/live-audit.conf` | 80 → 443 301；443 TLS 反代 `127.0.0.1:8765`；已 symlink 到 sites-enabled |
| `/etc/nginx/ssl/live-audit.cantotimes.com.pem` / `.key` | DigiCert 证书（叶+中间，SAN 含 www），key 600；2027-02-27 到期 |
| `review_service/.env`（服务器） | `REVIEW_INDEX_SOURCE=oss`、OSS 结果/不通过根、`REVIEW_PUBLIC_BASE`、`REVIEW_COOKIE_SECURE=1`、`REVIEW_SUPPLEMENT_EXECUTOR=callback`、`REVIEW_DATASET_REVIEW_PYTHON=/root/miniconda3/envs/livemonitor/bin/python`（2026-12-05 生成审图数据修复） |
| `/root/miniconda3/envs/livemonitor/bin/python` | 有 `cv2/numpy` 的解释器；local 生成审图数据必须用它，服务 venv 只装 Web 依赖 |
| firewalld | 放行 `http`/`https`/`ssh`（`--permanent`）；默认只开 22 是外网打不开的根因 |
| `/root/supp/gen.py` | 从 `supplement_jobs.commands_json` 生成按语料分链的 `c0/c1/c2.sh`（work1；`.169` 只放 c1/c2 与 meta） |
| `/root/supp/c*.sh` / `c*.log` | 补图跑批分链脚本与日志；`--workers` 在启动前 sed 替换（168=2，169=1） |
| `/root/supp/backup/`（168） | 同步本机 `mock_scale` 前的服务器原文件备份 |
| `/root/supp/callback.json` | 本次 `done` 回调的 produced 载荷 |
| `172.16.1.169:/root/LiveMonitorMockScale` | 同版本仓库 + conda livemonitor + OSS 挂载；与 `.168` 内网互通，root 密码同 work1 |

## 2026-12-05 新增：补图字体/颜色方案（本地文档）

| 路径 | 作用 |
|---|---|
| `mock_scale/docs/补图字体与颜色方案.html` | 单文件图文方案：四平台字体宽度实测（Noto 1.128/1.005/1.057/1.169）、真实取色污染案例、**第 3 节本次跑出来的结果（2 张标注 + 8 张裁切）**、平台字体/色板与改动清单。**含真实昵称截图，已 `.gitignore`** |
| `mock_scale/docs/补图结果-2026-10-24抖音.html` | 补图结果画廊：906 真 / 1,158 假 / 37 户 KPI，按语料分组，每账号 1 张正文替换 + 1 张扩图裁切（52 张）。**含真实昵称截图，已 `.gitignore`** |

## 2026-12-05 新增：字体/颜色修正落地（代码 + 结果页）

| 路径 | 作用 |
|---|---|
| `mock_scale/core/platform_style.py` | 平台字体档案（`FONT_PROFILES`：字体候选/face/width_scale）+ 平台标准色（`PLATFORM_COLORS`）+ CIE76 ΔE 吸附（`snap_color`，ΔE≤6）。字体从 `~/.local/share/fonts/platform/` 取，缺失回退 Noto；**不提交字体文件** |
| `mock_scale/core/inkmask.py` | 新增 `text_core_color()`：排除 emoji 列 / 荧光绿框线，核心像素（最亮 25%）取中位数；`find_erase_region` 名字色按 profile 标准色吸附 |
| `mock_scale/core/body_text.py` | `measure_body(..., platform=)`：正文取色剔 emoji 框 + 高彩度列段，中位数 + 标准色吸附；新色若比旧色离标准色更远则保留旧值（防淡入帧回归） |
| `mock_scale/core/batch_body.py` | `--body-color-map`；补图线自动读 `<geom-source>/expand_plan.json` 的 `self_body_color`，逐用户钉死正文色；`process_one(..., platform=, body_color=)` |
| `mock_scale/expand/expand_produce.py` | plan 阶段 `user_body_color()`：抽该用户自己图的前 6 张量干净正文色，中位数写入 users/jobs 的 `self_body_color` |
| `mock_scale/eval/style_ab.py` | 结果页生成器：解析方案/结果画廊内嵌图，算颜色 A/B、同字高宽度比，写 HTML |
| `mock_scale/docs/补图字体与颜色-结果.html` | 落地结果页（含真实昵称截图，已 `.gitignore`） |

## 2026-12-07 新增：C71 批量补图运维脚本

| 路径 | 作用 |
|---|---|
| `scripts/batch_c71.py` | work1 上跑 C71 以后 67 个 plan：`--verify` 本地校验+历史交付回退 pass 并逐场排队；`--run` 重排 failed/not_run；`--wait` 等全部 job 终态；`--export` 分批导出（累计 manifest，已导出 plan 不重复） |
| `scripts/batch_c71_status.py` | 单行进度快照（verify N/67、plans 状态、假图数），给监控轮询用 |
| `scripts/fetch_batch_c71.py` | 按 `batch-c71-exports.json` 把 zip scp 到本地 `交付/`，`--delete-remote` 校验大小后删服务器副本 |
| `data/review-service/batch-c71.json` / `batch-c71-exports.json` | plan 清单 / 累计导出清单（work1，运行态数据） |

## 2026-12-08 新增：训练数据索引修复 + 缺失帧补跑

| 路径 | 作用 |
|---|---|
| `review_service/indexer.py` | `_iter_dataset` 逐文件 stat 容忍 FileNotFoundError（并累计 skips，>5% 判定 goofys 抖动、整轮 dataset 扫描作废保留旧索引）；`_walk_error` 对遍历中消失的目录只告警跳过，其余 OSError 仍抛；`_iter_dataset` 的 os.walk 也接 onerror |
| `livepipe/tools/dataset/sources.py` | `_video_meta` 打开视频失败按 5/15/30/60s 退避重试，仍失败则用 `localvideo.ensure_local_video` 直连下载后量一次，最后才抛 SystemExit（一次瞬时失败不再让整轮 review 退出） |
| `livepipe/tools/dataset/localvideo.py` | OSS 大视频直连下载：纯标准库 v1 签名 GET（不依赖 oss2），`OSS_MOUNT_ROOT` 下且 > `LIVEPIPE_VIDEO_DOWNLOAD_MIN_MB`（默认 1024）的对象流式下到 `LIVEPIPE_VIDEO_CACHE`（默认 `data/review-service/video-cache`，上限 `LIVEPIPE_VIDEO_CACHE_MAX_GB`=6），`ensure_local_video` 返回 `(路径, cleanup)`，下载失败回退 goofys 原路径；`LIVEPIPE_VIDEO_KEEP=1` 保留调试 |
| `livepipe/tools/dataset/review.py` | `render` 每个视频先 `ensure_local_video` 再 `iter_frames`（避开 goofys 顺序读 3GB 推高 RSS 触发健康检查重挂），取帧异常按 15/30/60/120/240s 退避重试 `LIVEPIPE_VIDEO_RETRIES`（默认 5）次，重试复用同一份本地下载；启动时 `clean_video_cache` |
| `scripts/retry_gen_job.py` | 用已完成 job 的保存命令新建一个跟踪 job（同一 out_dir，review 跳过磁盘已有图，只补缺失帧），完成后同步 `indexer.scan_all()`；在 work1 用 systemd-run 跑 |

## 2026-12-08 新增：11.27广州车展 入队

| 路径 | 作用 |
|---|---|
| `scripts/make_1127_configs.py` | 从 11-17 长测/10-20 微博模板生成 11-27/11-28广州车展 13 份 per-account 配置（素材=OSS 直播录屏/11.27广州车展，产物=直播产生结果/11.27广州车展/<日>/<平台>/<账号>；panels.manual 按段数复制模板 rect） |
| `11-27广州车展_*.json` / `11-28广州车展_*.json` | 13 份 livepipe 配置（抖音3+快手1+微博3+视频号3，11.28 抖音2+视频号1） |
| `~/脚本/ssh/batch_jobs1.json` | 追加 13 个 direct 任务（队列1，池化 worker 可帮工） |
| work1 `oss-download-1127*.service` | 百度盘 `/直播录屏/11.27广州车展` → OSS `直播录屏/11.27广州车展` 直写，58/58 视频补齐；11.28 重复的「平台 账号」目录已清（保留平台/账号 正式布局） |
| OSS `直播产生结果/11.27广州车展/<日>/<平台>/<账号>/segN/panels.json` | 58 个段的面板配置（`livepipe run <cfg> --only panels` 生成，platform/rect 与配置一致） |

## 2026-12-08 · JEV 训练横条：表情漏框数与标题提示词

- `livepipe/tools/dataset/review.py::index_row`：新增顶层 `emoji_total` /
  `emoji_missing`（统计 `unit.recs[].row["emojis"]` 全部正文表情；`records[].emojis`
  仍只保留有 `box` 的表情，标签合同不变）。`render` 的取帧失败跳过/进度日志是
  2026-12-06 的未提交修复，一并入库。
- `review_service/jev.py`（不进公开仓库）：`_dataset_extra` 读取
  `emoji_total/emoji_missing`，`build_state` 输出「正文表情数/表情漏框数」；
  dataset 提示词升到 v12，`表情漏框数>0` 直接 reject；标题只读黑条内部，
  黑条外底层截屏文字不算；`_suggest` 的 title_merge 守卫不覆盖 verdict=pass。
- `review_service/.env`：`JEV_BASE_URL=https://api.typesafe.ai`，
  key 为 TypeSafe（不进 git）。

## 2026-12-08 · 大视频走 OSS 直连 + 取帧长退避

- 新增 `livepipe/tools/dataset/localvideo.py`：OSS v1 签名 GET 纯标准库下载（`_authorization/_open/object_size/_download_once/ensure_local_video/clean_video_cache`），重试退避 `RETRY_DELAYS=(5,15,30,60,120)`；work1 实测 3.00G 视频 12.5MB/s 下完、字节数一致，下载进程 RSS 38MB 全程不涨。
- `livepipe/tools/dataset/review.py::render`：>1GB 视频先落本地再解码；`LIVEPIPE_VIDEO_RETRIES` 控制长退避重试；下载在重试循环外，重试复用本地文件，`finally` 清理。
- `livepipe/tools/dataset/sources.py::_video_meta`：5/15/30/60s 退避 + 直连下载兜底；work1 实测失败视频 0.4s 读出 `(31.89, (590,1280))`。
- `scripts/setup_goofys_protection.sh` + work1/work2 已装 `/usr/local/bin/goofys-healthcheck.sh`：RSS 阈值 1.8G → 2.0G（goofys 无 read-ahead 参数，help 已确认）。
- 测试：`review_service/tests/test_localvideo.py`（签名/下载/复用/回退/缓存清理）、`review_service/tests/test_review_retry.py`（第 1 次取帧抛“无法打开视频”、第 2 次成功的 15s 退避重试与清理）。
- `review.py::_rejected_rows`：`rejected.jsonl` 读坏行自愈（goofs 重写中断留下 NUL/截断行）——有有效行时跳过坏行并 `write_jsonl` 重写，整个文件都无效时仍抛错，避免 HTML 错误页把删除记录清空；`reconcile`/`restore` 统一走它。
- `common.write_jsonl_atomic`：`.tmp` 写完再 `os.replace`，rename 失败（goofs 含 `+` 目录）退回整文件重写；`review` 的 `index.jsonl`/`rejected.jsonl` 写入改走它，挂载中途重启不会留下截断的大文件。
- `scripts/setup_goofys_protection.sh`：健康检查默认阈值 3.0 GiB（`GOOFYS_RSS_LIMIT_KB` 可覆盖），并用 systemd drop-in 把 goofys 的 `MemoryHigh/MemoryMax` 提到 4G/5G（现有 unit 无需 FORCE_UNIT）。
- `scripts/regenerate_duplicate_mocks.py`：按 spec 分组用 `batch_produce`（借其他用户底图、排除目标 dir）+ `batch_body` 生成唯一补图，只保留 body 过闸成品，按 `final/<corpus_hash>/<account>/NNN.png` staging；`--chunk` 限制单批账号数，`--rounds/--factor` 控制重试。
- `scripts/apply_duplicate_replacements.py`：按 repair manifest 把生成图配对覆盖交付 zip 的复制条目（PNG→JPEG、原子重写、保留 .bak）；0176 实测 27 张 0 重复。

## 2026-12-09 · 剩余重复图：同账号不同帧 re-time 重渲染

- `scripts/retime_group.py`：按语料组从视频重抽干净帧并重渲染。`--mode douyin` 用 rows_mock 原语（擦气泡→写昵称+bodies 正文→绿框），每账号先用自己的帧（量名字色/徽章），不足用 filler 帧，每个画布只用一次，填满全部槽位；`--mode authentic` 用于非抖音：在同一账号评论出现的**另一帧**重抽干净画面，只按 `export_user_images` 的口径补画绿框（含换行续行合并、礼物/系统行按内容相似匹配），产出是同一账号另一时刻的真实截图。
- 取帧用 `ffprobe frame=pts_time` 建 t→pts 表（`fps=帧数/末帧pts`，`idx=round(t*fps)`），再 `ffmpeg -ss pts`——VFR 录屏直接用 t seek 会落到别的一行；实测 11.8 seg2 t=702.9 映射到 pts=718.57，帧内容与 `_roi.jpg` 逐行对齐。
- `--path-map` 翻译 `/root/oss-bucket`；`resolve_video` 对旧 manifest 的 `/root/livepipe_batches/...` 失效路径按 basename 到 `直播录屏/<session>` 下解析。
- `scripts/retime_run_host.py`：主机侧串行跑分组列表（resumable，`status.json`/`done/`/`logs/<hash>.log`），work2/work3 各 24 组后台跑。
- `scripts/apply_retime_replacements.py`：按 spec 的 `remaining` 槽位与 `<generated>/<group>/<dir_name>/NNN.jpg` 配对，一次重写每个 zip（PNG→JPEG q92，原包移到 OSS）。
- 首批 10.20 上午抖音 145 户/1113 张已出（1113 个唯一画布、0 短张）。

## 2026-12-09 追加：retime 提速与第三轮

- `scripts/retime_group.py`
  - `moov_pts(video)`：解析 MP4 moov 的 stts/ctts 得到逐帧 pts（无 ctts 时
    pts=dts），`load_pts` 优先用它，失败回退 ffprobe；大视频取帧从分钟级降到
    亚秒级。
  - `build_plan(..., filler_factor=1.6)` + CLI `--filler`：按需放大补位帧池，
    第三轮缺口抖音组用 3.0 重跑。
- `scripts/retime_run_host.py`：`--path-map`、`--filler` 透传给 retime_group；
  本地跑用 `--path-map /root/oss-bucket=/home/puyu/oss-bucket`。

## 2026-12-09 · 交付全量问题扫描脚本

- `scripts/scan_delivery_frames.py`：扫 `交付更新/*.zip` 内每张图视频区
  （crop 0.16h~0.46h 原始像素 md5）找同账号共帧补图，ProcessPool 10 进程，
  输出 `/tmp/frame_scan.json`；结果：2,046 账号、35,513 张补图与同账号
  其他图共用同一视频画面。
- `scripts/scan_delivery_dups.py`：用 zip 中央目录的 (CRC32, 解压后大小)
  找字节级重复图（无需解压），并按 `交付清单.txt` 的真图数区分真/补；
  另核对清单合计与目录内实际张数。结果：4,484 组 / 19,448 张重复，
  其中 15,103 张补图与账号自身真图字节相同（旧 `body_only_batch` 复制
  兜底产物）、1,145 账号、59/67 包；清单张数无不一致（6 例为同名账号
  合并误报）；无 <5KB 坏图。

## 2026-12-09 · 补图「一张真图最多利用 3 次」

- `scripts/body_only_batch.py`：新增 `--max-base-reuse`（默认 3，0=不限）与纯函数
  `plan_sources(images, count, cap)`：槽位数封顶 `cap × 真图数`，轮流用账号自己的
  真图；超出的张数记 shortfall（服务端 other_base 用别人的底图补）。真实账号主路径
  （`build_commands`/`build_refill_commands`/`repair_supplement_body_only.py`）
  都经这里，统一受 3 次上限约束。
- `review_service/supplement.py`：`build_commands` 与 `build_refill_commands` 的
  body_only 命令显式传 `--max-base-reuse`（配置 `REVIEW_SUPPLEMENT_MAX_BASE_REUSE`，
  默认 3）；`_emit_generated` 扫本 plan 下各轮 `*/manifest.json` 的 name+source，
  把累计用满 3 次的底图写成 `{stage}_used_bases{suffix}.json` 并传
  `--used-bases`。顺带修正循环变量遮蔽 stage 名 `name` 的 bug（改 `display_name`）。
- `mock_scale/core/batch_produce.py`：新增 `--used-bases`（JSON `{名字: [素材路径]}`），
  启动时预置 `blocked[name]`，同名不再选这些素材（plan_round 与尽力补位都生效）。
- `scripts/scan_delivery_frames.py`：每条记录加 `over3_groups` / `over3_fakes`
  （同一画面下补图 > 3 张即超限），汇总多打一行超限账号/张数。
- 测试：`test_body_only_batch.py` 增 `plan_sources` 三条用例；
  `test_supplement.py` 增 `test_build_refill_commands_blocks_bases_used_three_times`；
  补图相关 80 passed。
- 现交付扫测：1,263 个账号、25,537 张补图超过「一帧 3 次」（2,046 账号 / 35,513
  张共帧中的大部分；3,480 个超限组带真图，76 组是跨轮借底图重复）。
- `review_service/images.py`（2026-12-09 CDN）：`oss_key_for()` 按 `REVIEW_OSS_MOUNT_ROOT`
  还原 OSS 键；`cdn_url()` 编码中文路径；`thumb_cdn_key()` 含源文件 mtime/大小；
  `upload_thumb()` 懒上传 `REVIEW_CDN_THUMB_PREFIX` 并记 `data/review-service/cdn-thumbs.txt`，
  失败退避 600s 后回退直出。`/api/thumb`、`/api/file`、`/api/rejects/{id}/file` 命中 CDN 回 302。
- `review_service/config.py`：新增 `REVIEW_CDN_BASE` / `REVIEW_CDN_THUMB_PREFIX` /
  `REVIEW_OSS_MOUNT_ROOT` / `OSS_BUCKET` / `OSS_ENDPOINT` / `OSS_CREDS`；`cdn_enabled` 属性。
- `review_service/tests/test_cdn.py`：CDN 键映射、URL 编码、上传状态切换、失败退避。
- `reports/整行重画补图方案.html`（2026-12-10）：自包含方案页（无外链资源；深/浅色、移动端自适应）。
  残余 67 槽 / 14 账号真实数据表、三条卡点（body-only 复制、authentic 无帧、GAP_BAD/TAIL_BAD 补字两难）、
  整行重画 6 步流程、保留/替换的闸门对照、实施排期与三条待确认；第四节为四平台真图对照
  （base64 内嵌：每个平台「交付真图 → 2× 行放大 → 重画样张 → 2× 行放大」；重画的药丸/用户名/冒号
  整段取自真图，正文来自 LLM 句库；卡片标注字高/绿框/行首 x）。
- `scripts/redraw_row_preview.py`（2026-12-10）：整行重画原型/样张脚本。`--platform douyin|generic|
  kuaishou_app|weibo --root <all_users_正面_3张以上> --target <账号> --out <dir>`，可选
  `--sprite-image/--sprite-box`（账号不在 manifest 时从真图裁 sprite）、`--color r,g,b`。
  复用 rows_mock 的 bubble_bounds/erase_ink/owner_row、单行+gap 过滤；先 `wipe_green_box` 抹掉底图自带
  绿框（限替换行 ±30px）；行首取 min(同帧评论 box 起点最小值, 平台药丸列)（药丸列：快手 30 / 抖音 34 / 视频号 30 / 微博 33；OCR box 比药丸左缘晚 5~6px）；
  从该账号真图整段抠「药丸+完整用户名+冒号」sprite（柔边 alpha）贴回；正文只取 LLM 句库（默认
  `mock/data/bodies_llm_live.jsonl`）按像素宽挑选；绿框 douyin 5→589 / generic 16→484 /
  kuaishou_app 16→591 / weibo 0→全宽且 y 贴行 box。
- `mock_scale/mock/data/bodies_llm_live.jsonl`（2026-12-10）：LLM 自动生成的正文句库 139 条（5–18 字，
  车/直播正向评论，无数字、品牌、@、表情），供整行重画样张/批量用；格式同 bodies.jsonl
  （model/prompt_version/bucket/idx/text/chars/src）。不做人工审查；选句同句一轮 ≤2 次（批量同账号 ≤2、同包 ≤3）。
- `reports/整行重画_效果图/`（2026-12-10）：真图 4 张（榜5/翁同彪/@叁叁/熊猫会飞）+ 重画样张 4 张
  + 4 张备选，配 `zoom_real_*.png` / `zoom_redraw_*.png` 行放大图；README 记场次/底图/原行/重画/参数与
  句库。重画的等级标与完整用户名（如 榜5 药丸 + 西瓜🍉、✦6 + @叁叁）为真图 sprite 搬运。文档第四节
  内嵌真图对照用的 8 张图 base64。
- `scripts/redraw_row_fill.py`（2026-12-10）：整行重画批量补图。`--spec`（残余行，含
  `corpus_root/zip/dir_name/remaining`）`--delivery 交付 --out <gen> [--only ...] [--force]`；
  输出 `<out>/<sha1(corpus_root|平台key)[:10]>/<dir_name>/NNN.jpg`，与
  `apply_retime_replacements.py` 的 group/配对约定一致。逐账号从 corpus manifest 找目标行
  （sprite/名字色/正文色），遍历其他用户正面帧 render；读交付 zip 该账号目录全部图的视频区
  md5 作 avoid 集，成图 hash 命中即弃，保证每张替换图独占新画面组（≤3/不连续天然满足）。
  同一句同账号 ≤2 次；已生成的账号默认跳过（`--force` 重生成）。
- `scripts/redraw_row_preview.py`（2026-12-10 更新）：`erase_row_soft` 以「全局底色替换前景 →
  9×9 中值估本地底色 → 回填+膨胀」整行擦除，消除半透明气泡上的字形残影；新增
  `measure_body_color` 并把 `body_color` 传入 `render`，淡出态截图的名字/正文一起压暗；
  `REPO` 改为按 `__file__` 推导（服务器部署不再依赖本机绝对路径）。
