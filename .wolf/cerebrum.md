# cerebrum — 偏好 / 经验 / 别再犯

## Preferences（用户偏好）

- 说中文；代码注释、日志、自检输出都用中文。
- **前端/服务 spec 拆三件**（2026-11-29 用户定）：`spec/_导航地图.md`（页面清单、跳转关系、优先级）、
  `spec/_公共规范.md`（色板、字体、间距、布局、组件规则）、`spec/XX-页面名.md`（信息结构、字段、
  交互、状态）。单页用两位编号，公共文件用 `_` 前缀。
- **审图数据源 = OSS 结果树，按账号分**（2026-12-01 用户定）：审图台默认索引
  `~/oss-bucket/web/1/奇瑞汽车/直播看管/直播产生结果` 全量（本地 `out/` 只是历史副本，不能当唯一数据源）；
  OSS 缺的场次/日期用本机 `out/` 补（交付+撞库合并，场次去《》、日期 09.30→09-30 去重）。
  多子账号场次（`<平台>/<子账号>/all_users_…`）要按子账号/账号分组审，不能平铺成大列表。
  本地 out 只在挂载不可读时兜底，工作区数量明显变少就说明回落了。
- **JEV 审图分工（2026-12-03 用户明确）**：交付图和撞库标记图用**本地代码**审图
  （`JEV_LOCAL_SOURCES=delivery,marker`，读 manifest 做确定性校验，不调用网络、不外发整帧）；
  补图的审查用 **JEV 网络请求**（补图结果没有 manifest，只能发图给 `jev-preview`）。
  撞库命中图是交付图原样副本，按「同场次/平台/账号目录/文件名」回查交付 manifest；
  渲染补出的未命中/仅直播命中图没有交付条目，保持人工。
- **审图台只做 PC**（2026-11-30 用户定）：不写移动端布局/断点，不做触控；最小 1200 宽，
  1440 六列、1280 五列。窄于 1200 保持桌面布局横向滚动并提示。
- **批量审图必须有**（2026-11-30 用户定）：每类页「全选待审」+ 批量通过 + 批量不通过
  （统一原因 + 备注）；训练复核批量不通过 = 批量移入 `review/不通过/`；逐项写审计。
- **补图口径**（2026-11-30 用户定）：按**场次 + 平台**做批量计划；先拿撞库命中且进交付的用户，
  不够再用交付用户；设最低/平均张数，目标张数尽量正态 `σ=(avg-min)/2`；
  `target = clamp(正态(avg,σ), max(min,真图), 2×真图)`，`假图 = target - 真图 ≤ 真图`；
  生成图沿用真图尺寸/压缩；出片走 `mock_scale/expand/expand_produce.py`，不是单账号视频补帧。
  **流程**：先选场次+平台（未选只能看选择页）→ 审完交付图+撞库命中图 → 计划 → 执行 → 结果复审
  （**按账号树/搜索筛选**审；真/假 badge；真图可删；假图通过/不通过，不通过选细分原因并**自动补 1 张**；自动补失败 3 次转人工；假≤真）。撞库/交付/补图/结果必须同一组合。
- 「标记图」= **不加字**：交付图本身就是「整帧原图 + 该条评论一个绿框」，不要往上写名字/分数/编号。
  （2026-11-06 明确选择「原样导出不加字」。）
- 撞库范围要**全**：不能只看交付树（≥3 张），发过**任意一条**评论（正面/负面/中性）的人
  也要能撞出来（2026-11-09 用户明确：「池子不按正面评论，按全部评论」）。
- 未命中的最近账号也要**出图**，放在 `标记图/未命中/` 单独归档（2026-11-15 用户：
  「未命中名单最近匹配度的，在标记图单独的文件夹展出」），方便看图判断是阈值卡掉还是没拍到。
- 文档要随功能同步改：`livepipe/README.md`、`livepipe/全流程说明.md`、`tools/<名>/doc.py`。
- 大型任务按**多 agent** 跑：计划 → 并行开发 → 独立评审 + 使用逻辑审查；报告里的 P0 /
  CONFIRMED 要回炉改到合理，再出开发日志。日志要求：简洁明了、图文结合、具体例子、
  真实数据，产物是可直接打开的 HTML（2026-11-17 OSS P0）。
- **百度素材不要落本地暂存，直接下载到 OSS**（2026-11-19 用户明确：「本地暂存不要存
  直接下载到oss」）。用 `scripts/oss_download.py baidu`（bypy 授权/列目录 + PCS 单请求
  顺序流式写 `.part`）；不要再引入本地 staging 目录。
- **配置里不写 `/home/puyu/...` 本地绝对路径，统一写 `~/...`**（2026-11-20 用户明确：
  「以后不再配置本地路径」）。`~` 由 livepipe 的 `_p`/`_expand_videos` 与 mock_scale 的
  `runconfig.path` 展开；外置盘等**挂载点**路径（`/run/media/puyu/...`）照旧保留。
- **配置分层（2026-12-02 用户要求「用 .env 配置，工程化」）**：环境/机器相关配置（密钥、OSS 路径、
  bucket/endpoint、服务端口）→ **`review_service/.env` 为主**（用户明确「.env 在 review_service 里」，
  随服务目录部署；仓库根 `.env` 只作兼容兜底；模板是根 `.env.example`）；共享 `envconfig.py` 加载，
  默认顺序 service → 仓库根、真实环境变量优先，`LMS_ENV_FILE` 可换/禁用；业务参数（场次、平台、
  阈值、输出目录）→ 各自 JSON。新增 Python 入口要显式 `envconfig.autoload()`（或经 `import livepipe`
  自动加载），测试由根 `conftest.py` 设 `LMS_ENV_FILE=/dev/null` 隔离。

## Learnings（项目经验）

- **撞库标记图本地校验口径**：命中图 = 交付图原样副本（文件名/账号目录不变），可按
  `(场次,平台,账号目录,文件名)` 回查交付 manifest；但约 7% 命中是 `render.py` 从视频现补的
  （账号目录与交付树不同、没有 manifest），未命中图也全是现补的 ⇒ 这部分保持人工，不要用
  文件缺失来批量判不通过。交付 manifest 可能列出已不在盘上的图（如 0930 快手 `后来-29/17.jpg`），
  此时仍按同账号 manifest 回查。
- **交付图去重口径**：合并交付目录（`all_users_*`，不含 `seg*`）才是审图列表；seg 中间目录是
  同 sha256 副本（实测 16,015 = 16,015），撞库标记图 98% 与交付图重复。上传前按 sha256 去重，
  不要按目录镜像。缩略图 w=240 WebP 实测 20.2 KB（原图 171.2 KB）；720 反而 156.9 KB
  （原图宽只有 590，放大不省）。OSS 桶 `static-cantotimes-com`（cn-beijing）。
- **审图三类图与审核粒度**（2026-11-29 用户定）：交付 16,015 项 + 撞库标记图 14,875 项
  （命中 13,587 / 未命中 1,288）+ 训练复核 3,989 条横条 = **34,879 项**；去重后 20,269 个对象。
  审核记录必须挂 `item_id`（source + unit），不能挂 sha256：同一张图在交付视图问「图对不对」、
  在撞库视图问「人撞得对不对」。审图人只算内部，不开放客户。
- **训练复核口径**（2026-11-29 用户定）：不通过 = 把横条移到 `review/不通过/`（保留原图、可撤回），
  不是删、也不是只写 `rejected.jsonl`；**全部审核完成才跑 `dataset build`**，不能边审边建。
  线上对应 OSS 服务端 CopyObject + DeleteObject（不读图片字节）；本地完成时同步 move 清单。

- OSS 前缀核对/清理走 `oss2` 直连（`oss_relocate_prefix.py` / `oss_purge_prefix.py`），
  不要走 goofys：406k 对象全量 list 一轮十几分钟，且挂载点 `ls` 有元数据缓存滞后。
  删除前必须先证明目标前缀有同名同字节副本；`batch_delete_objects` 1000 键/批。
  ⚠ 自动模式会以「Cloud Storage Mass Delete」拦截批量删除 —— 准备好脚本与核对报告后
  把命令交给用户批准执行，不要换工具绕过（2026-11-19 桶根 `奇瑞汽车/直播看管` 清空）。
- **goofys stale mount**：FNOCONN（Transport endpoint is not connected）时 systemd 自动重启永远失败
  （重启前先 stat 挂载点）；`fusermount3 -uz ~/oss-bucket` 后下一次重启即恢复。
  大目录遍历/逐文件 stat 容易把挂载弄断；索引时跳过帧/素材目录（`seg*`、`frames`、`panels`），
  FUSE 上不逐文件 stat（2026-12-01，94 万对象）。

- 分批迁移的验收脚本要**同时接受补传前/补传后两套基线**，按实际数字自动切 phase；
  否则 P1 做完反而 EXIT 1。P0 与 P1 的清单行数/字节也不同（29 行 46.52GB vs 27 行
  40.07GB），不能只改 full_mapped（2026-11-17 OSS P0）。

- 交付材料（`交付清单.txt` + `summary.json`）的目标根是 **`out/<场次>/<平台>/all_users_正面_3张以上`**，
  不是 `/home/puyu/交付/`（那是另一份独立拷贝）。09-22 是 `<平台>/<子账号>/all_users_…` 布局，
  每个子账号都要单独出材料；`seg*/…all_users_正面_1张以上` 是分片中间产物，`.撞库合并/` 是隐藏虚拟树，都不算交付目录。
- 交付树只是「合格账号」视图；**直播全量账号在 `seg*/comments.jsonl`**（parse 产物，全部评论，
  撞库池子就用它）；`seg*/users.jsonl` 是 filter 产物、只有 ≥min_positive 条正面的账号，
  只在没有 comments.jsonl 时兜底。跨段合并键是 `(username, level)`，别只按昵称。
- 素材盘路径会变：`summary.json` 里的绝对视频路径失效时用 `match --video-map 旧前缀=新前缀`。
- 腾讯文档填数（canvas 表格）：CDP 合成的 Ctrl+V / Ctrl+C 在该页不生效；可靠做法是先用
  左上角「名称框」（`input.bar-label`）输入单元格地址回车定位，再点公式栏
  （`div.formula-input`，contenteditable）输入值、回车提交（回车后自动下移一格）。
  每格写完回读公式栏 `textContent` 校验。2026-11-19 用此法填了「视频统计」I/J/K/M/P 五列。
- 腾讯文档**读**整表别逐格点：页面暴露 `SpreadsheetApp.workbook.worksheetManager
  .getSheetBySheetIndex(0).getCellDataAtPosition(r,c)`（**0-based**！`(0,0)` = 表头 A1
  「序号」；2026-11-20 复核时误当 1-based，行列整体偏一格），一次 evaluate 可把
  340×35 全读成 JSON；公式格 `value` 是对象，显示值取 `formattedValue.value`，计算结果在
  `value.formulaCalcData.formulaResult.value`。名称框 / Excel 地址才是 1-based
  （`I71` = API `getCellDataAtPosition(70,8)`）。
- 「视频统计」页签（`DYWRrdnBHSHZKWnpo` / 000001）列口径（Excel 字母，2026-11-20 按表头
  实读校正）：**I=总用户名单数（accounts_count，09-22 多账号为 seg comments 去重用户−1）、
  J=撞库命中用户（matched_count）、K=撞库命中用户张数（`标记图/<平台>/` 图片文件数）、
  L=奇瑞安排人数（非工具口径）、M=可用名单数（交付清单「用户」）、P=3张用户评论总数
  （交付清单「截图」）、Q=要求截图数（公式）**。K 以**标记图文件数**为准（11-19 填全球车/
  10.31 即此口径），HTML「本次撞库截图总数」是去重口径，两者会差几张到几十张，别混用。
- 同一批视频的取帧口径由 `summary.json` 的 `sample_mode` 决定；`adaptive` 必须顺序解码（bug-264）。
  补图复用 `export_user_images`，不要另写取帧。
- 自检是零第三方依赖的纯函数测试；涉及文件系统的用 `tempfile.TemporaryDirectory()`。
- `livepipe verify` 的「X 比 Y 旧」类警告 = qualify/export/collect 分批跑的 mtime 交错，
  不是数据坏；verify 的硬核对（merged 与各段合格表并集一致、交付树包含全部合格账号、
  计数一致）过了就是自洽。想全绿只需重跑 `--only qualify,export,collect`（不要 filter，
  filter 要花 NLP 调用）。09-13 抖音重跑后计数不变（78 / 1017）证实了这一点。
- 跑真实补图很慢（本批单段 18~67s，整批 426s）；只是核对表格时先 `--no-images`。
- 同一个人的昵称会在**不同段**里读成不同样子（`+1八重樱` / `八重樱`）：解析层的别名归一
  只在段内取证，跨段必须在 `qualify` 合计前再归一（`tools/merge_segments/align.py`）。
  相似度 ≥0.7 只是**入围**，复核分前缀形状：带数字药丸（`+1`/`★1`/`￥1`）直接认；纯数字
  （`7用户…`）要共用正文或等级标；**无数字标点（`-`/`~`/`？`）不算药丸**（快手药丸是行内
  的，`-风-` 这类是真实昵称），须叠加「只差一个字符 + 共用正文≥2」。
- 同一平台**不同分辨率**不能照抄档案数字：视频号 3x 录屏（1206×2622）行距 76.7、
  x_text 72，正好是 720×1600 那套（50.6 / 30）的 ~1.5 倍。换 rect 会让 x_text 失效，
  必须按素材重测（2026-11-07 风云A9L 渠道批）。
- 续行间距**必须实测再定 `wrap_gap_ratio`**：本批抖音 0.76、视频号 0.78，默认 0.73 会把
  折行全挡在门外（残句散成匿名行）。0.85 夹在续行（0.76~0.78）与独立行（0.92~1.09）之间。
- 视频号 1080×2400（安卓）评论列表顶部有 ~70px **渐隐带**：只渲染半截的行 OCR 会读成
  `天江丁工描`/`贝旦亩` 之类碎片并变成匿名评论。面板 rect 的 y1 要抬到渐隐带之下
  （2026-11-07 猎鹰智驾：分界 1178 → y1 1250），完整行往下滚时会被拍到。
- 各家 App 的评论输入框被主播打开时会把「闪光语录/表情面板」盖在评论区上（抖音实测
  seg3 t≈1030s）；这是无冒号文字块，配置里按素材短语写进 overlay_cards，别指望自标定。
- **认人口径要看昵称是否打码**（2026-11-08 用户定）：一场直播里匿名（`爱**`）和非匿名
  （`微风许甜`）会混着出现。打码昵称必须按 **(昵称, 等级标)** 认、等级标一致才算同一个人；
  不打码昵称只看昵称（OCR 等级读错/漏读不能拆账号）。平台档案写
  `account_key="nickname_level_if_masked"`，别再用一刀切的 username / nickname_level。
  整场都打码（抖音 App，实测 99% 行）就直接 `nickname_level`。
- **打码名的「名字一样」= 可见部分逐字 100% 相同 + 等级标一致**（2026-11-08 用户逐字纠正
  过两次：先说「第一个字」，后改为「可见部分」）。`visible_name()` = 星号之前那一截
  （`小***`→`小`，`10双***`→`10双`）：`小***`/`健***` 是两个人；`小***`/`小**` 只是星号
  个数被 OCR 读错，名字相同。名字对上后**两边等级标都要读到且相同**才并。打码名底下是
  几十个真人，模板化直播任意两号共用文案是常态 ⇒ **形近(≥0.7)/大小写/共用正文一律不算
  证据**（段内 `normalize_username_alias` 与跨段 `consolidate_users` 同一口径）。
  例外：数字药丸前缀 `15木***` → `木***`，剥掉后名字逐字相同、`15` 就是这行的等级
  （`promote_prefix_level`，只在按等级认人时开）。
- **按等级标认人的配置必须开 `parse.badge_reread`**（2026-11-08 实测）：药丸在屏幕上清晰
  可见、整屏 det+rec 仍会漏读（本批三段唯一评论漏读率 12~15%），漏一条就多一个
  `(昵称, "")` 假账号（`咕___-7` vs `咕___◆4-44`）。二次读数按正文框裁药丸带、只跑识别、
  跨帧投票，只补不改；从 rows.jsonl 复算即可，不必重跑 OCR 抽行。剩余无等级目录要先看
  导出图：真的没有药丸（非粉丝团用户）才是 `(昵称, "")` 的正确形态。
- **`parse.badge_reread` 不再手动开**（2026-11-08 用户要求）：默认 `null`，与 `account_key`
  绑定 —— 该段任一面板 `account_key ∈ {nickname_level, nickname_level_if_masked}` 就开，
  `username` 就关（`config/panels.py:level_identity_declared`，逐段判）。新人接手别又在
  配置里写死 `true`：那会在 `username` 配置上白跑几十秒/段回原帧读药丸；`false` 只留给
  「确实不需要补读」的例外。任何读 `cfg["parse"]["badge_reread"]` 的新代码都必须处理
  `None`，不能 `if value:` 了事（remedy_badges 就踩过）。
- **录屏可能是「侧躺」的**（2026-11-09 快手晚场实测）：mp4 带 `rotation=90` 显示矩阵，
  OpenCV `VideoCapture` 默认**会应用**它（拿到 3150×1968 的横向画面、文字侧躺，OCR 全废）；
  而且同一条流开头 ~258s 是横握录的、之后才转正 —— 显示矩阵管不了中途转向。
  处理：`ffmpeg -ss <转正时刻> -display_rotation 0 -i 原文件 -c copy 副本`
  （无损、几秒），配置里引用副本。先 `ffprobe -show_entries stream_side_data=rotation`
  看矩阵，再对半分钟一帧 OCR 数「带冒号的行」找转正时刻。
- **一个 config 里有多种分辨率时，`x2_from="window"` 只对全局 `panels.auto.frame_width`
  那一档成立**（`config/panels.py:_window_right` 只读这一个值）：把 720 写进全局，
  1968 宽的大档会被裁在 720。大档改用 `x2_from="content"`（rect x2 作上界）即可。
- **主播打开输入框时，键盘/闪光语录会落进固定 rect**（2026-11-09 快手实测：键盘行
  `ERTYU` / `SD@F#G%H` / `ZXVB` 被当匿名评论）。overlay_cards 里加
  `^[A-Za-z0-9@#%&+=×?·._\-/]{1,16}$` 丢掉纯拉丁/数字无冒号行，再补面板标签短语
  （`页面加载中` / `看播满` / `送票助我上榜` / 闪光语录话术）。真评论都带冒号，不受影响。
- **录屏会在直播结束后继续录**（2026-11-09 视频号末段实测）：文件名写 `18：49-19：00`，
  实际 65.8min，直播在 737s 就结束了，之后全是「直播已结束」推荐页（推荐卡/广告卡
  带冒号或不带冒号，OCR 会读成匿名评论）。先按 `直播已结束` 出现的时间点找直播终点，
  再用 `ffmpeg -i 原文件 -t <秒> -c copy` 只保留直播段；别用 overlay 去追不断变化的推荐卡。
- **同一平台可能一天出现多种分辨率**（480×1068 / 720×1560 / 592×1280 / 1968×3150 都见过）：
  每档都要独立量 `row_pitch / x_text / badge_span / rect`，不能按宽高比缩放套用。
  一个小 diff 的经验：480 档抖音行距 35.6、x_text 66、badge_span 36；
  快手 480 档行距 36.8、x_text 95、badge_span 72、x_ignore_from 350。
- **评论区顶部有虚化/渐隐带时，rect y1 宁可再低一点**（2026-11-10 用户明确要求
  「框要低一点因为有的评论区顶部有虚化」）：只渲染半截的顶部行 OCR 会读成碎片并变成
  匿名评论，交付图也会带上模糊行。按素材量出「分界 → 渐隐带底」，y1 取渐隐带
  再往下 10~20px（09-09 猎鹰：视频号 592×1280 分界≈717、渐变到≈745 ⇒ y1=760；
  抖音 720×1560 渐变到≈770 ⇒ y1=790；快手 720 y1=770、1968 y1=1600）。
- **找直播终点别用「直播已结束」四个字**（2026-09-13 艾瑞泽8CTCC 实测）：结束页会先黑屏、
  或直接先渲染「猜你喜欢」推荐流，四个字要晚 2~3s 才出现 ⇒ 按它裁会把结束页一起带进来
  （第一版抖音多切 0.3s、快手多切 2.6s，末帧已经是推荐页）。可靠判据是**底部输入栏**
  （`说点什么` / `聊一聊`）还在不在：它在 ⇒ 还在直播；用它对分界点做 0.5s 二分。
- **录屏可能「中途」上下翻转，而且没有 rotation 元数据**（2026-09-08 快手晚场首段实测）：
  同一个 mp4 前 260s 正立、之后整段倒置，`ffprobe` 显示 rotation=0。整文件加
  `-display_rotation 180` 会把前段也翻倒。做法：先用横/竖投影逐文件采样 8~13 帧定位
  翻转点，再在翻转后的第一个关键帧处 `-c copy` 拆成 `a_upright.mp4` + `b_rot180.mp4`
  （`-display_rotation 180` 写 rotation=-180，OpenCV 默认自动应用）。配置里拆成两段。
  每批素材先做这个方向扫描，别等 OCR 读不出后段才发现。
- **PyAV 做无损裁剪/取末帧的两个 API 坑**（2026-11-10）：PyAV 18 没有
  `out.add_stream(template=in_stream)`，要 `out.add_stream_from_template(in_stream)`；
  超大分辨率（1968×3150）上 `cv2.VideoCapture.set(CAP_PROP_POS_FRAMES, …)` 会返回
  False，改用 `container.seek(int(t*av.time_base))` 再逐帧解码取最后一帧。
  详见 buglog 2026-11-10 两条。

- **素材文件夹名可能把平台写错**（09-08 抖音文件夹写成「9.8快手…」，09-10 视频号文件夹
  写成「9.10快手…」）：`input.videos` 一律按 `find` 出来的**真实路径**写，文件头注明
  「目录名误写成 X，内容是 Y」，别按平台名拼路径。
- **快手大档的「粉丝农场」小游戏卡**（2026-11-10 seg4 实测）：绿色农场卡从 x≈660 起盖住
  评论列右半边，卡面文字最小左沿 751、真评论被裁在 x2≈665 ⇒ `x_ignore_from=700`；
  overlay_cards 另补 `粉丝农场|暂未加团|预存亲密值|加粉丝团送|Lv.\d+扩建|一键种菜|偷菜|
  一键施肥|种子`。720 档的同类通知碎片还有 OCR 变体 `官方扶持|^来白|丝团灯牌|团灯牌`。
- **快手 `N粉丝团` 药丸会连昵称一起被 OCR 并框**（2026-11-10）：`4粉丝团清风徐来` 的
  文字框 x1=126 > x_text=105，前缀就留在用户名里，同一个人被拆成多种读法；`badge_alias`
  只在同一句有干净读法时归一。配置层没有开关，全量后按 users.jsonl 的 `*粉丝团*` 核对，
  量大再扩展 `_FAN_BADGE_RE` 支持 `粉丝团`。

- **一天可能有多场直播，场次末段不止一个**（2026-11-11 09-15）：本批上午、下午各一场，
  每个平台的**上午末段和下午末段**都带「直播已结束」页。别只检查 input.videos 的最后一段；
  按文件名的时间段把每场结尾那一段都跑一遍输入栏二分（09-15 共裁 6 段）。
- **wrap_gap_ratio 要按续行/独立行两簇的实测间距夹，不要照抄同赛事旧配置**（2026-11-11
  09-14 视频号）：本批续行 22.5~26.5px（0.54~0.63 行距）、独立行 34.5~42.5px
  （0.82~1.01），0.85 会把 34.5px 的独立行误并 ⇒ 取 **0.75**。同赛事 09-13 的 0.85
  能用，只是因为那批续行 25.5px、独立行从 0.95 起。
- **fan_badge_x_max 比的是 assemble_row 之后的文本块左沿**（2026-11-11 09-14 视频号）：
  行首等级/粉丝药丸按几何被丢进 badge 列、不进行框，`+13粉丝橙子君` 的行文本块
  被抬到 x1=85（`+2粉丝wjm` 是 69）⇒ 只按药丸原始 x1≈26 写 32 会漏剥。
  量法：看被丢药丸那一行的**剩余文本块**最左沿，取略大值（本批 90）。
- **直播结束点只认底部输入栏**（`说点什么` / `聊一聊`）：`直播已结束` 字样会晚 2~3s
  才出现，按它裁会留 2~3s 结束页；cv2 `CAP_PROP_POS_MSEC` seek 也不可靠。
  用 PyAV `container.seek(int(t*av.time_base))` + 0.5s 二分找输入栏最后出现点，
  再减 0.2s 流拷贝。


- **视频区里的「下三分之一横幅」会被 OCR 读成带冒号的一行，看着像置顶评论**（2026-11-11 奇瑞
  创新大会实测）：`!CHANGE! 2026奇瑞全球创新大会` 落在 y≈522（视频画面底 591 之上），OCR 读成
  `ICHANGE：2026奇瑞全球创新大会`、x1≈104 正好是昵称列、而且每帧都在同一位置。量 rect 时先定
  「视频画面在哪结束」再取 y1，别把这条当评论（否则它会以同一昵称反复出现，还可能在交付图里
  被圈出来）。
- **列表顶部渐隐带里的半透明行，OCR 仍能读出完整的字**（同上，~70px，到 y≈672 才全亮）：
  判 y1 不能看「OCR 有没有读出来」，要看行是不是**全亮**（放大截图看对比度），再往下留
  10~20px；本次 rect y1=672、视频画面底 591。
- **抖音系统行的 `分享了直播` / `推荐了直播` 不在内置 `_NOTICE_RE` 里**（内置只有
  赞了直播 / 为主播点赞 / 入了直播间 / 关注了主播 / 送出了）：不在 overlay_cards 补短语就会
  变成匿名评论；`…关注了主播奇瑞汽车` 被折行切开后，后半截整行就是 `奇瑞汽车`
  ⇒ 用 `^奇瑞汽车$` 锚行首尾丢（别用不带锚的「奇瑞汽车」，会误伤续行）。

- **PyAV `container.seek` 的 offset 单位是 `stream.time_base`，不是微秒**（2026-11-11 09-16
  老章拆车踩过）：`c.seek(int(t*1_000_000), stream=st)` 在 1/90000 时间基上等价于往后跳
  十几小时，每次抽帧都落到片尾（现象：t=60/300/900/1500/2100 抽出的帧一模一样、评论内容
  40 分钟不变）。正确写法 `c.seek(int(t / float(st.time_base)), stream=st)` 再 decode 到
  `pts >= t`。做「抽帧量版式」的临时脚本时先打印 `st.time_base` 核对。
- **同一分辨率不同直播间的「评论区顶部」可能差 250px**（2026-11-11，590×1280 抖音）：
  奇瑞创新大会批 评论列表顶在 ≈672（~70px 渐隐带），老章拆车批 880~918 才渐隐到亮白
  ⇒ y1 必须逐批量，不能按「590×1280 同档」套用。视频号更要注意：`650~750` 可能是
  **视频画面里的手机屏幕文字**（OCR 读成 `责任免球款以官方`），不是评论；判据是看这一块
  会不会随评论滚动、有没有冒号/药丸/`来了` 等评论形状。

- **撞库名单不能直接把渠道汇总 xlsx 喂给 `match`**（2026-11-15）：渠道表头常写成
  `抖音-奇瑞汽车` / `视频号-风云新能源`，而 `platform_label` 只认纯平台名（或 `抖音号` 等
  别名）；一个 sheet 还常有多场（上午/下午）和多块，`_find_header` 只看第一块。正确做法是
  先按「场次 × 平台」拆成单场文件（`撞库名单/split_account_lists.py`），CSV 的平台列之间
  留空列（`序号,抖音,,序号,视频号`）——否则 `_pick_column` 的 right 分支会把隔壁表头当人名。
- 拆名单清洗的边界：`@` 前缀和 9.14 视频号列的 `1.`/`2.` 行首编号要去；但 emoji 的变体
  选择符（`❤️` 的 FE0F）和昵称里的标点（`辉、`、`南风过境。`）必须保留，否则名单看着变样。
  去重口径用 `list_match.common.normalize_name`，别自创一套。

- **视频时间核对看「文件名区间 × ffprobe 时长」**（2026-11-15）：段视频名里的时间区间就是
  batch 的 seg 时间。实际短于区间超容差 = 错（09-07 快手 seg4 文件名 `14:30-17:23` 实际
  53min）；长于区间多是录尾带推荐页，只警告。`creation_time` 在部分批次是复制/转码时间
  （实测偏 3~4 小时），只能当参考，不能当判据。素材盘挪位置用 `--video-map`。
- **交付/排查前先 `livepipe verify <cfg>`**（2026-11-15）：它只读，按实际步骤核对
  comments/summary/rows/frames/users/users_qualified/merged/export/collect 的存在性、计数与
  时间戳。**0 字节 `rows.jsonl` 是硬错误**（崩溃残留），不是「这场没人评论」；下游文件比
  上游旧 = 重跑断链（如 parse 重跑后没跑 filter）。素材盘没挂载时用宽松读配置
  （`C.load(..., check_videos=False)`），不要为了核对产物去改配置路径。

- **不知道一批录屏对应哪张名单时，先 `ffprobe creation_time` 定日期**（2026-11-16，
  1019-1024 创新大会）：文件夹写的是大会日期区间（10-19~24），实际录屏只有一天上午；
  `creation_time = 2026-10-20T01:35:23Z`（= 09:35 +08）正好对上 seg2 文件名
  `9：35-10：50` ⇒ 对应渠道表 `10.20` sheet 的「多渠道账号清单」。渠道表里的「主名单」
  不一定在文件名里写场次，要按日期 + 平台列去找。
- **重跑多场撞库前先统计「失效视频前缀」，再逐一对到现存素材**（2026-11-16）：同一份
  `--video-map` 列表要同时覆盖 `/root/livepipe_batches/...`（远程产出）和
  `/home/puyu/work/data/...`（本地老批次）两种历史前缀；只映射一种时，另一批的
  「仅直播命中」会静默地补不了图（每段一条 warn，但整场 rc 仍为 0）。核对办法：遍历
  `out/*/*/seg*/summary.json` 的 `video`，逐个按映射解析，打印 MISS 的行再补前缀。
- **多账号批次（`<平台>/<子账号>/segN`）撞库要建虚拟交付树**（2026-11-16，09-22）：
  `discover_platforms` 只认 `<live>/<平台>/all_users_*`。在批次下建
  `.撞库合并/<平台>/`：账号目录符号链接加 `<子账号>__` 前缀、段目录链接成
  `segN__<子账号>`、manifest 的 `users` 合并（counts 相加）、`judgments.jsonl` 按 `k` 去重合并。
  HTML 的场次名默认取 live 根目录名，要 `--title "<批次名>" --date "<日期>"` 覆盖，
  `--no-images` 重生成不会动已导出的 `标记图/`（坏链为 0 已验证）。

- **用 `--print-config` 的产物改临时切片配置时，先删掉所有 `_` 开头的内部键**（2026-11-16）：
  `--print-config` 会带上 `_videos` / `_segments` / `_judgments_cache`，而
  `segments()` 优先返回 `cfg["_segments"]` ⇒ 你改的 `input.videos` / `output.dir`
  完全不生效，会按原始整段跑到真实产出目录。切片配置要 `{k:v for k,v in cfg.items()
  if not k.startswith("_")}` 之后再改。
- **`findmnt` 还显示 fuse 不等于 goofys 活着**（2026-11-18，P1.5）：进程被杀/终端断开后
  挂载点会变成 `ENOTCONN`（`ls` 报 `Transport endpoint is not connected`）。恢复：
  `fusermount3 -u ~/oss-bucket` 再 `setsid nohup ~/goofys -f -o allow_other
  --endpoint http://oss-cn-beijing.aliyuncs.com --subdomain static-cantotimes-com
  ~/oss-bucket &`（凭据在 `~/.aws/credentials`）。`ps -C goofys` 没有进程就是断了。
- **P1.5 样片验证不必等外置 out 盘**（2026-11-18）：配置的 `base_dir`/`output.dir`
  指外置盘，打临时配置时把 `base_dir` 指向 `~/livepipe_batches/<有表情表的批次>`、
  `output.dir` 指 `/tmp`，并只保留目标那一段的 `input.videos` 与同下标
  `panels.manual`，就是真实管线路径。
- **goofys 的 `rename` 在目标路径含 `+` 的目录会 404**（2026-11-18，P2）：
  `+1八重樱-3/2.jpg.part → 2.jpg` 报 ENOENT，S3 日志是 NoSuchKey；直接写正式名正常。
  小结果文件同步用直写（失败可重跑）；3GB 录屏的大文件上传仍用 `.part → rename`，
  但新事件/账号目录如果含 `+`，上传前要先验证 rename 或用直写+字节校验。
- **P2 结果同步的批处理开关**（2026-11-18）：`batch_local` / `batch_remote` 配
  `oss_results_root` + `oss_sync`，任务级 `oss_result`（相对 root）指定落点；
  收/回传成功后自动同步；失败只记 `oss_state=failed`，不动 `transferred`，
  用 `--apply --oss-only` 补。
- **goofys 单文件直写的内存代价**（2026-11-19，P3）：3.2GB 文件经 `cp` 直写 OSS，
  goofys RSS 涨到约 6.0GB；墙钟 536s（约 6.0MB/s）。小内存机器先做 256MB 压测。
  下载收尾统一走 `scripts/oss_download.py`（live/baidu），最终复用 `finalize_part`
  的字节+时长闸门。`baidu` 用 bypy 的 PCS 接口**单请求顺序流式**写 `.part`
  （一次 open、顺序 write）；bypy 自带的 20MB 分块下载每次重新 open+seek，
  在 goofys 上第二块起就失败（2026-11-19 实测：1.28GB 文件只留下 20MB 截断文件）。
- **P4 清盘先看 base_dir 依赖**（2026-11-19）：外置 out 里有 `*_emoji` 表情表，
  22 份配置的 `base_dir` 指外置盘根；删 out 前必须把表迁到不参与清盘的
  `~/livepipe_assets/out/` 并改 base_dir，否则 livepipe 跑不了。
- **P4 回滚到本地的前提是 MyDisk 在**（2026-11-19）：`rollback-check` 82 条本地视频
  路径有 76 条不存在（MyDisk 未挂载）。删本地 out 后“回滚到本地”不再是一条配置切换，
  只能从 OSS 录屏重跑；决策前先挂回盘确认。

- **百度 `直播录屏/` 是录屏归档，给新目录写配置前先核对是不是已配置素材的再归档**（2026-11-19）：
  `直播录屏/奇瑞探秘局/`（11-19 16:00 上传）就是 10.24/10.25 探秘局视频号的重复上传 ——
  6 个文件与本地 MyDisk 原件逐个大小一致、与 11-17 已归档副本的百度 MD5 也相同。
  核对方法：`bypy list` 看大小/MD5 + 对照仓库里已有配置的 `input.videos`；同一批素材
  不要再写第二套配置（会出两套交付树/两份撞库）。

- **项目 OSS 根是 `~/oss-bucket/web/1/奇瑞汽车/直播看管/`**（2026-11-19 用户明确纠正）：
  之前以为 `~/oss-bucket/奇瑞汽车/直播看管` 就是根，实际那是桶根同名前缀（P1/P2 写错的位置）；
  正确位置多一层 `web/1/`。历史原方案是在 `~/oss-bucket` 上 bind-mount 桶内 `web/1`，
  一旦 goofys 直接挂桶根，所有 `~/oss-bucket/奇瑞汽车/...` 就会解析到错误前缀。
  新脚本/配置一律写显式 `web/1/...`，不要依赖 bind mount。
- **本桶不要用 `upload_part_copy` 做大文件迁移**（2026-11-19 实测）：64MB 的 CopyPart
  直接 60s 读超时；CopyObject 单请求反而能秒级复制 3GB 对象（5GB 上限）。
  服务端前缀迁移统一走 `scripts/oss_relocate_prefix.py`。

## Do-Not-Repeat（别再犯）

- **3 级模板表是保留方案，不要擅自实施**（2026-11-27 用户决定）：报告与 `.wolf` 里的方案保留，
  **未来再开发**；当前生产继续用完整模板表，不要在没有新指令时改 `parse`、新增 `emoji_tiers`
  代码或上线。重启时先读 `reports/ocr-speed/index.html` §「3 级模板表」的验收清单与压力测试边界。

- **看到 `~/oss-bucket/...` 报 ENOTCONN，先查挂载，不要当成文件缺失/配置错**（2026-11-19）：
  goofs 进程掉了但 mount 表还留着 fuse 条目。`nautilus` 常持有挂载点里的文件，普通
  `fusermount3 -u` 会 busy ⇒ 用 `fusermount3 -uz` 懒卸载，再
  `nohup setsid ~/goofys -f -o allow_other --endpoint http://oss-cn-beijing.aliyuncs.com
  --subdomain static-cantotimes-com ~/oss-bucket &` 重挂；1s 内可 stat。长期应改 systemd 托管。

- **goofys 不支持 `open("a")`（FUSE append，ENOTSUP）**（2026-11-19）：结果直写 OSS 后，
  `rows.jsonl` 的续跑分支会崩。已改成「先试 append，失败则 `open("w")` 重写已有行再继续」。
  以后任何往 OSS 追加写的中间产物都要先确认 append 支持，或改成整文件重写/本地暂存到收尾再传。
  `w` + 每帧 flush 是支持的（flush 会更新对象大小），不要因为 append 不支持就误判整类写不可用。

- **不要用 `bypy download` 直写 goofys 挂载点**（2026-11-19）：bypy 按 20MB 分块、
  每块重新 open + seek 写；goofys 上 1.28GB 文件从第二块开始 HTTP 206 重试耗尽，
  最终只剩 20MB 截断文件（还占着正式名）。百度来源一律走
  `scripts/oss_download.py baidu`：PCS 单请求 `Range` 顺序流式写 `.part`。

- **改 OSS 前缀前先确认挂载语义**（2026-11-19）：`~/oss-bucket` 既可能挂桶根、也可能
  bind-mount 到 `web/1`，`ls` 两个不同前缀能直接看出来。写死显式路径（`web/1/...`），
  并在配置/工具里同步；只改配置不改工具默认根，下次回填又会写错。

- **跑 parse 必须用 `/home/puyu/anaconda3/envs/vlx/bin/python`**（2026-11-15）：shell 默认的
  conda base 没有 `rapidocr_onnxruntime` / `cv2`，`python -m livepipe run … --only parse`
  会在导入 OCR 时直接报 ModuleNotFoundError。verify 用 base 能跑（刻意不依赖 OCR）。
- **给新版式起档案名（`platforms` 里的 key / 面板 `platform`）时，必须同步三处
  平台名映射**（2026-11-15，2026-11-23 扩）：`tools/export_user_images/common.py` 与
  `tools/verify_run/common.py` 各一份 `PLATFORM_CN`（要求逐项一致），另有
  `tools/list_match/common.py` 的 `PLATFORM_LABELS`。漏一个，export 就会用档案名建
  段级导出目录（`kuaishou_large/`、`wechat_compact/` 这类）：collect 报「找不到导出目录」/
  「平台名不一致」，verify 按 `platform_dir()` 找目录也会判 fail。已收：
  `kuaishou_480/kuaishou_720/kuaishou_large/douyin_app_480/weibo_app/wechat_compact`。
- **不要直接 `Path(旧路径).is_file()` 试探素材路径**（2026-11-15）：summary.json 里的旧视频
  路径可能落在 `/root/...` 这类无读权限目录，`stat` 抛 `PermissionError`，会让后面的
  `--video-map` 重映射永远轮不到。包一层 `try/except OSError` 的 `_isfile()`。

- 面板覆盖里 `y_phase / x_text / x_ignore_from / badge_span` 的 `int(round(float(...)))`
  必须先判 `None` —— CONFIG.md 明确允许 `x_ignore_from: null`（= 关闭浮层闸），
  `float(None)` 会让整个 parse 崩掉（2026-11-09 快手大档踩过）。

- 别让「短名被长名包含」无条件得 1.0：账号基数上千后 2 字名会乱撞。
  前后缀多余那段是汉字 → 只按整体 ratio；中间片段只对 ≥3 字短名做窗口比。
- 改 `score_norm` / `_partial_norm` 这类核心相似度时，**顺手删掉 return 之后的死代码**——
  自检不会报不可达块，它会一直误导后来的人。
- 不要手工改生成的 CSV/xlsx；要改就改代码重跑。
- **批量改配置的脚本必须幂等**：插入键前先检查键是否已存在（`re.search(r'^\\s*"key"\\s*:', ..., re.M)`），
  重跑前先想好「第二次运行会不会重复插入/重复替换」。2026-11-17 迁移 `out/` 时，`base_dir`
  插入逻辑没做存在检查，脚本跑第二遍给 66 份 JSON 各插了两行（见 buglog 2026-11-17）。
- 重跑撞库只覆盖同名文件，旧名单名留下的 `标记图/` 子目录不会自动删 —— 需要干净结果就换 `--out`。
  **换 `--title` / `--date` 重生成 HTML 也一样**：文件名前缀跟着变，旧 `撞库清单/*.html`
  会和新文件并存，`--no-images` 重跑后要手动删掉旧名文件（2026-11-16 09-22 踩过）。
- 补图/复制这类「会多段写同一目录」的逻辑，判断能不能直接写**必须靠本轮状态**（如 `owners` 集合），
  不能用「目标文件是否已存在」——重跑时旧文件还在，会判成「不是第一次」而加段名前缀，
  结果同一张图存两遍（赵丽丽 2→4 张）。重跑幂等要显式测：跑两遍看计数不变。
- **临时切片试跑会把 rows.jsonl 写进真实段目录**（2026-11-11 09-16）：用
  `build_parse_args(cfg, seg=...)` 手工跑 60s 切片时，`a.dump_rows` 仍然是
  `<output.dir>/segN/rows.jsonl`（odir 取自 seg["out"]），即使用 `a.out` 指到 /tmp。
  正式全量前必须删掉 `<段目录>/rows.jsonl`，否则 `paths.py` 见文件存在就判「已抽完」，
  全量 parse 变成对 60s 的零 OCR 复算。

- **微博（`wrap_at_text_left`）的 `row_pitch` 要取「评论行距的一半」**（2026-11-11，09-22 微博
  590×1280）：这一档续行只离首行 26px，而两条评论间距 78.5px。pitch 写 78.5 时，26px <
  0.4×pitch（31.4）⇒ `group_rows` 会把续行判成折行后、把它的首行当「同一视觉行的兄弟碎片」
  一起并进 k±0.5 小数槽；`assemble_row` 按 x1 排序（续行 x1=27 < 首行 28）又把文字倒置，
  连带吞掉下一条评论的头。写 **39.2（=78.5/2）**：两行评论正好 2 槽、单行 1.32 槽、续行
  0.66 槽（在 0.15~0.73 续行闸内），实测 44 条唯一评论、用户名与正文顺序都对。写 52（单行
  评论间距）文本也干净，但两行评论与下一条差 1.51 个行距，实测丢 8 条。见 buglog 2026-11-11。

## Learnings 追加（2026-11-20）

- **同一活动的目录名与画面账号可能不符**：10.20上午/微博/风云新能源 的顶栏是「奇瑞汽车」；
  10.20下午/视频号/风云新能源 与 抖音/风云新能源 首 1MB md5 相同（抖音 UI）。配置前先抽
  一帧 OCR 顶栏确认账号，再决定平台档案；目录名只当文件名用。
- **换分辨率不要只按宽高比缩放 UI 参数**：888×1920 的视频号行距是 41.5×1.5=62.5，但
  800×1280 的窗口档是紧凑版式（行距 32.5、无徽章列），必须单独测；新档先开
  `parse.calibrate=true`，量准后再关。

## Preferences 追加（2026-11-20 用户明确）

- **配置里的路径一律 OSS，不再落本地盘**：录屏、产物（output/collect）、表情表都写
  `~/oss-bucket/web/1/奇瑞汽车/直播看管/...`；`base_dir` 也指 OSS 结果前缀。
  `/run/media/puyu/...` 只作临时/备份，不再出现在新配置里。
  **Why:** 用户 2026-11-20 指出「配置为什么是本地的？以后配置都是oss」；OSS 化后
  服务器跑批不再依赖工作站外置盘。
  **How to apply:** 新配置 `base_dir = ~/oss-bucket/web/1/奇瑞汽车/直播看管/直播产生结果`，
  `output.dir`/`collect.out` 都在其下；表情表用 `out/<平台>_emoji/`（表 + img 已上传 OSS，
  `emoji.tables.*.build.enabled=false`）。批量小文件上传用 oss2 原生 API，不走 goofys。

## Preferences 追加（2026-11-20 任务分发）

- 「本地任务」指局域网机器 `puyu@192.168.31.254`，不再在本工作站上跑；
  队列用 `batch_remote.py batch_jobs.home.json`（direct 模式）。
- 任务结果不落控制器本地：配置 `output.dir`/`collect.out` 写 OSS，
  任务标 `direct: true, transfer: false`；视频/表情表也在 OSS，服务器不再上传视频。

## Learnings 追加（2026-11-20 OSS 下载）

- **goofys 上的 `.part` 不能 `--resume` 追加**：续传一开就是 `[Errno 95] Operation not
  supported`（append/truncate 不走）。处理：删掉 `.part` 从头写；若大文件总在 97% 左右
  `IncompleteRead`，把 `oss_download.py baidu --timeout` 从 300s 提到 1800s
  （3.2GB 单请求约 335s，300s 不够）。2026-11-20 两个 10.21 分段即此问题。

## Learnings 追加（2026-11-20 挂载）

- `pkill -f 'goofys.*oss-bucket'` 在启动 goofys 的同一 shell 里会匹配到**自己**的命令行，
  把 shell 杀掉导致挂载静默失败；用 `pkill -x goofys`。
- macOS 上通过 SSH 启动的进程访问 rclone 挂的网络卷（WebDAV/NFS）时，`stat` 能读、
  `ls`/`readdir`/`mkdir` 报 EPERM（root 也一样）。需要 GUI 侧授权（完全磁盘访问）
  或在 Mac 本地 Terminal 跑；不要用网络卷承载 home 队列任务。

- macOS 上 `nohup … &` 起的 rclone serve 在 SSH 会话结束后会被 SIGTERM（macOS 没有
  `setsid` 命令；`nohup` 只挡 SIGHUP）。要脱离进程组用
  `perl -e 'use POSIX; POSIX::setsid(); exec @ARGV' …`。机器休眠会连带断开挂载与网络。
- **百度盘素材可以先远程抽帧测版式，不必整包下载**（2026-11-22）：bypy 的 PCS
  `file?method=download` 支持 `Range`（带 `access_token` + cookies，UA 用 `const.UserAgent`）；
  本地起一个 Range 转发 HTTP 代理（`/tmp/pcs_http.py`）后，`ffprobe` / `ffmpeg -ss` 直接当
  本地文件读。3.2GB 文件探流 3s、抽一帧 ~6s；60s 切片 20–30MB 可先 `-c copy` 落本地再跑
  `livepipe run --only panels,parse` 做真实版式验证。
- **590×1280 竖屏里三家 App 的行距/版式要多量几帧再定**（2026-11-22）：抖音标准 43.8（大字号
  档 58.5，x_text 100）；快手同月不同场次就有 **60 泡式（x_text 105/badge 74，折行 45=0.75）**、
  **45 平铺（82/55）**、**41.5 平铺（78/55）** 三档；视频号 41.5、x_text 68、badge 50、
  wrap_indent。别按平台抄旧配置。
- **快手 41–42 平铺档的折行与独立行同距（≈1.0 行距）**：`group_rows` 的间距闸是
  0.15~0.73×row_pitch，折行会被并进徽章列（`badge_text`）后丢掉，正文只剩首行；调
  `badge_span`/`x_text` 都救不回来（2026-11-22 实测 k4 系列）。这是已知残留，配置头注明即可。
- **录屏尾部判活只花两帧**：对每场末段取 `duration-20s` 与 `duration-4s` 两帧跑 OCR，
  看有没有「说点什么 / 聊一聊」即可判「还在直播」还是「直播已结束推荐页」；后者必须裁尾
  或把推荐页文案写进 overlay/skip（2026-11-22 五个新场次 22/27 个末段都结束在推荐页）。

## Learnings 追加（2026-11-23 百度日期目录）

- 百度 `/直播录屏` 顶层的 `10.22`~`10.25` 是创新大会后续日期（结构 `<日>/<平台>/<账号>/SVID_...`）。
  `10.25/1/` 与 `奇瑞探秘局/10.25/下午/`、`10.24/视频号/奇瑞探秘局/{1,2}` 与
  `奇瑞探秘局/10.24/{上午,下午}` **逐文件同大小同 MD5**，只按后者建配置，别重复建。
- 素材只在百度盘时，先 `bypy list` 确认目录名大小写（如 `QQ汽车` 不是 `qq汽车`）；
  配置 `input.videos` 写 OSS 目标前缀，跑前必须先 `scripts/oss_download.py baidu` 入库。
- 视频号底部广告气泡的 OCR 变体：`广告` 读成 `户告`、`CHANGE改变` 读成 `GE改容`，且 OCR 会
  在中间补出冒号 ⇒ 不满足 `overlay_cards` 的「无冒号行」前提；目前靠 `filter.exclude_keywords`
  里的 `奇瑞` 挡在正面之外（交付无影响，撞库池会多一个 `户告` 假账号）。

## Learnings 追加（2026-11-25 内部账号清单）

- **xlsx 里表头正上方的短标签是渠道名，不是昵称**：11.17/11.18/11.19 三张表里
  `A2=小刘`、两块之间的 `A=时仪` 都表示「这一块名单由哪个渠道提供」；它们会落在上一块的
  扫描范围内，必须当成块结束 + 下一块的标签，否则既会污染小刘名单，也把两个渠道混在一起。
  识别规则：A 列、长度 ≤6、不是表头/时间/小标题，且下一行是平台表头。
- **同一场直播可以有多份渠道名单**（9.22 渠道张/渠道刘、11.17-19 小刘/时仪），分别落文件、
  分别撞库；运行配置（output.dir）相同，区别只在名单来源。

## Learnings 追加（2026-11-26 goofys 写入）

- **goofys 不支持改写已存在对象**：`open(path,'r+b')` / `'a+b'` 后 `write` 一律
  `EOPNOTSUPP`（Errno 95）；只有新建文件（`wb`，对象不存在）能顺序写。任何“断点续传”
  在 goofys 上都要么改成「删掉 .part 从 0 重下」，要么另存新对象再合并；不要直接续写。
- 判断挂载点是否可改写，最快的探针是：新建 8KB 文件 → 关闭 → 以 `r+b` 追加 8KB；
  若第二步 95，就确认是 goofys 语义而不是磁盘/权限问题。

## Preferences 追加（2026-11-26 队列）

- 用户希望**仓库根里凡是配了 json 的场次都入队**：即便数据有问题（画面账号与目录名不符、
  素材与别的平台重复），也照样追加成任务，把问题写进任务 note 即可，不再留「暂不入队」的配置。
  队列文件与仓库配置要做到 69 份 ↔ 69 任务一一对应。

## Do-Not-Repeat 追加（2026-11-26 清 goofys 进程）

- 重挂后清理旧 goofys 时别用 `pkill -KILL -f "^/root/goofys"`：新旧两个实例命令行一样，
  会把**刚重挂的新进程一起杀掉**，挂载立刻 ENOTCONN。要么按 pid 精确 kill，要么先
  起新实例前就把旧的杀掉。挂载点 ENOTCONN 后再起 goofys 前先 `fusermount3 -uz` 清死挂载。

## Learnings 追加（2026-11-27 解析提速）

- 2 vCPU 线上机：单帧成本主要由表情模板数决定（0/109/214 模板 → 1.38/3.23/6.93 s/帧）；
  「给 parse 提速」先动表情，不要先做 OCR 并行（Amdahl 上限 1.25×）。
- 同机多任务并发不提速（总吞吐 1.17→1.13×），`max_tasks=1` 是正确默认。
- 远程快手任务出现 `emoji_templates=0` 时，先查表情表是否存在；速度会快 5 倍但纯表情
  评论会漏，不能当成绩效基准。

## Learnings 追加（2026-11-27 帧级多进程实测）

- **帧级多进程的收益天花板由「机器总 CPU ÷ 单帧总 CPU」决定，不是 worker 数**：16 核实测
  1/2/4/8 worker 只有 1.29/1.54/1.62×（稳态 1.79×）。串行解析里 OCR 阶段已用约 12 核
  （onnxruntime intra_op 多线程），表情阶段只用约 1.4 核；帧级并行只是填表情阶段的空核。
  2 vCPU 线上机与多任务并发实测同构，不开（`parse.frame_workers=1`）。
- **判断某一步是否「只吃一个核」要看 USER CPU / 墙钟，不能看墙钟占比**：表情占 80% 墙钟
  但只占约 30% CPU；OCR 占 20% 墙钟却吃掉 12 个核。想并行加速，先量 CPU 占比。
- `frame_workers>1` 时每 worker 额外 ~150–190 MB（OCR 引擎 + 表情表），启动 2–3 s；
  短段（&lt;10 分钟）收益会被启动吃掉。结果与串行逐字节一致（rows.jsonl SHA256 相同）。

## Learnings 追加（2026-11-27 行级颜色预筛）

- **短切片会骗人：评价预筛/提速必须在完整录屏上做**。45 s 亮背景切片上 `colour>=25` 零漏检、
  跳 67%；换到 12 段完整录屏（评论区压在视频画面上）同阈值漏 23/109（21%）。小切片里的
  亮背景、大表情、短文本不代表线上分布。
- **旧 `rows.jsonl` 不能当评估标签**：暂存批次的产物与现存视频可能大面积不对应（实测某段
  50 条旧表情行只有 1 条能在当前帧复现）。正确做法是**对当前视频帧现场重扫**得到标签，
  再在同一帧的同一行带上算特征。
- **行级颜色预筛在非纯色背景上不可行**：零漏检只能跳过 24–34% 的非表情行（`sat_px>=1` 24%、
  `colour>=11.5` 34%），换算表情阶段约 1.3–1.5×；按段校准能到 50% 但会漂移且需要前缀样本。
  段间最小 colour 差 5 倍（11.5–59.8），固定阈值必然在某个段漏检。未知 `?` 匹配是最脆弱的一类
  （唯一零饱和正样本是纯黑区的 `?` 误匹配）；命名表情最小饱和像素 132。
  结论：不要把固定颜色预筛写进 parse；优先缩模板表 / 按需关闭 / emoji_workers。

## Learnings 追加（2026-11-27 3 级模板表）

- **真实语料里的表情 token 极度集中**：258,936 行 / 10,183 条命名表情行只有 25 个 token；
  Top-8 覆盖 94.8%、Top-16 99.7%、Top-24 100%；按表源 Top-16 覆盖每一段的全部表情行。
  这是「缩模板表」能成立的前提，做任何新批次先重算这张频次表（不要用旧的当常量）。
- **子集表不能直接当结果**：只跑 Top-K 模板会改变 NMS 竞争和候选上限，实测会在负行多出
  `[666]`×5、改变计数、丢未知 `?`。正确形态是**快表门控 + 命中后全表重扫确认**：
  快扫空 ⇒ 无表情；快扫命中 ⇒ 用全表结果。24,063 行 / 918 条命名行现场重扫最终结果 100% 与全表一致，
  漏 0/918（95% 上界 0.33%），负行误触发 0/23,039。
- **快表扫描的固定开销占比很高**：16 模板 11.6 ms/行 vs 全表中位 124.3 ms/行，只有 10.7×，
  不是模板数的 13×；算收益要按实测墙钟，不要按模板数线性外推。受控重复基准（同 48 行 × 3 次）：
  8/16/24/32/全表 = 4.3/11.6/15.0/20.4/124.3 ms/行，固定开销约 2–3 ms，规模越大越接近线性。
  Top-8 虽只要 4.3 ms，但实测整行漏 4/918（0.44%，[机智]/[社会社会]/[优秀]）；Top-16 是覆盖 100% 的最小深度，推荐。
- **确认触发率决定收益**：触发 = 命名表情行（语料 3.81–3.93%）+ 快表误报 + 未知行 ≈ 4.2%；
  高表情段省得少。触发条件必须是**快扫返回任意候选**（含未知 `?`），只看有名字 token 会把未知行全部跳过。
  24,063 行里 106 条未知行，Top-16 保留 98 条、跳过 8 条（约 0.03% 行）。
  规划取保守 5×（生产单遍 5.2×、受控合计 16.8 ms/7.4×）。
- **Top-16 的安全性是有条件的**：按平台 Top-16 在 24,063 行上 0/918；但 Global Top-16（所有平台共用）
  遇到「30% 第一个表情不在 Top-16」时会大量漏：真实有效稀有行 9/9 快扫空（100%，95% CI 70–100%），
  50/30/20 组合 20,000 行整体失败约 30%（若 30% 指 50% 表情行中的比例则约 15%）。全语料只有 84 条
  Global Top-16 外稀有行，多数与现存视频不对应；合成稀有模板注入 60 个只有 34 个全表可检出、快扫 0/60。
  结论：按平台 Top-16 可以用；如果负载真有三成表外表情，必须上更大的快表或第二级检测器。
- **合成表情注入不能当性能/失败率证据**：把官方 PNG 按 PNG alpha 贴到真实行带上，全表检出率
  只有 common 5/30、rare 34/60（无 alpha 矩形贴图更差）。要测稀有表情，只能用真实行；没有素材就
  明确说有效样本不足，不要用重复填数伪装成 2 万独立样本。

## Learnings 追加（2026-11-30 登录验证 + 结果灯箱）

- 登录不是演示开关：token 必须查表校验，不存在/过期/吊销分别给文案；成功和失败都要进审计。
- 角色要在导航和路由两层挡：reviewer 不显示审计 tab，直接访问 `/audit` 也要 403。
- token 明文只在新建/轮换弹窗显示一次；列表只给前 9 位；吊销自己立即退出。
- 补图结果图不要单独做 modal：复用全局 viewer（byId 支持 `result:*`，viewerList=当前账号结果集），
  才能有放大和 ← →；结果动作放灯箱底部，删除/不通过后自动切下一张。
- 管理员不要混进 token 列表：管理员是独立账号（用户名 + 密码 + 独立路由 `/admin/login`），token 只发给审图员；
  两套会话用 currentKind 区分，token 列表和审计页只展示审图员 token。

## Learnings 追加（2026-11-30 审图服务实现）

- 平台识别不能取 `all_users` 的父目录：`out/<场次>/视频号/奇瑞QQ/all_users...` 的平台是「视频号」；
  按已知平台名在祖先路径里找，找不到再回退。
- 交付只索引 `all_users_正面_3张以上`；`_1张以上` 多在 `seg*/` 下，会把 16,015 翻成 32,030。
- FastAPI + sqlite3：依赖连接用 `check_same_thread=False`；不要在每个请求写 `last_seen`，
  并发缩略图会把单写锁打满。
- 前端灯箱索引用 `!== null`，不要用 truthy 判断 0。

## Learnings 追加（2026-12-01 审图台三级选择）

- 结果树层级是 `直播产生结果/<场次>/<平台>/<帐户>/all_users_正面_3张以上/<昵称>`；用户把平台下这层叫「帐户」
  （QQ汽车/奇瑞汽车/风云新能源），代码字段是 `sub_account`；昵称那层叫「账号」。
- 选择流程必须严格 场次 → 平台 → 帐户：平台选项只属于选中场次，帐户选项只属于选中平台；换场次要重置平台和帐户，
  选择结果进 URL（`sub_account=`）和 localStorage。
- 「帐户」只属于交付树；撞库（撞库结果/标记图）和训练没有这一层，选帐户不能把它们的统计变成 0，完成门禁也不能跟着缩小。

## Learnings 追加（2026-12-01 审图台时间层修正）

- 「时间」不是场次名里的日期范围，而是场次与平台之间的目录层：`《全球车的中国路》/09.30、10.01…`、`创新大会/上午、下午`。
  目录层级是 场次 → 时间 → 平台 → 帐户 → all_users → 昵称；没有时间/帐户的场次跳过对应下拉。
- 跨根合并的日期写法不同（OSS `10.03`、本机 out `10-03`），凡是新加的路径维度字段都要做同样的归一，否则 UI 会出现重复选项。
- 时间、帐户都只属于交付树；撞库（撞库结果/标记图）和训练没有这些层，统计与完成门禁不能被它们缩小。

## Learnings 追加（2026-12-01 训练复核独立模块）

- 训练复核的数据源是 OSS `训练数据/`，与场次/时间/平台无关；没有数据时用「选场次 → dataset review → 人工审图 → dataset build」
  生成，而不是把训练模块塞进工作区级联。
- run 目录不能拿 session 名拼：OSS 场次目录可能带《》（索引 session 去掉了），多账号场次 run 在 `<平台>/<子账号>` 下；
  正确做法是从 items.abs_path 往上找最近的含 `seg*/comments.jsonl` 的目录。
- `Path.exists()` 在无权限路径会抛 OSError；所有探测视频/目录存在性的地方都要捕获。
- OSS 录屏逐帧解码非常慢；生成任务必须后台执行，网页只入队/轮询，不能同步等。

## Learnings 追加（2026-12-02 JEV 代理）

- JEV 的 451 是地区限制：服务端在 `review_service/.env` 配 `JEV_PROXY`（http(s) 代理，可带 user:pass），
  只对 JEV 出口生效（独立 ProxyHandler）；不要设全局 http_proxy 去影响 OSS/本机请求。
- `/api/jev/status.proxy_configured` 只暴露布尔（不暴露代理地址/凭据）；代理不通会按 network 错误回退人工。
- 代理测试用本地假 HTTP 代理断言 absolute-form 请求行，不依赖外网/真实代理。

## Learnings 追加（2026-12-02 JEV 审图交互）

- JEV 批量用**前端顺序逐项调用** + `GET /api/jev/scope` 取 id 列表：进度条可实时更新、可停止，
  避免长同步批接口超时；已审项重新审查用 `force=true`，未审项复用已有决策。
- 任何 JEV API 调用（单条/批量）**调用前必须确认**；调用中进度弹窗禁止点遮罩关闭。
- JEV 与传统审图双向页签切换，不要逼用户回「选择审图方式」页；审核后要刷新 JEV 范围计数。
- 网格 JEV 徽标从 `GET /api/jev/decisions?ids=` 回填（换页/重开仍在），`S.jevCache` 只是会话缓存。

## Learnings 追加（2026-12-02 JEV 启动/审图分离）

- **JEV 审查启动是启动，审图是审图**（用户原话）：启动页负责范围统计、确认、进度条与 API 调用；
  审图页只读决策徽标并人工采用，审图页禁止发 JEV 请求。不要把「请求建议」按钮放回图片网格。
- 启动页默认路由 `#/review/jev?...`；审图页 `&view=review`；训练复核同理
  `#/dataset/<run>/review?jev=1[&view=review]`。页签双向切换，不要逼用户回选择页。

## Learnings 追加（2026-12-02 线下数据 + 审图页统一）

- 用户要求暂时离线：`REVIEW_INDEX_SOURCE=local` 只扫 `<repo>/out/`；同时把 `REVIEW_REJECTS_ROOT`、
  `REVIEW_TRAINING_ROOT` 指到本地，否则拒绝/训练仍会读写 OSS 挂载点。
- **传统审图与 JEV 审图是同一个审图页**（`renderReview`）：页签只切换「是否叠加 JEV 建议」，
  不要复制出第二套审核/批量/灯箱逻辑；JEV 审查启动仍是独立步骤页。

## Do-Not-Repeat 追加（2026-12-02 JEV/传统互切）

- 不要把传统审图与 JEV 审图做成「随时互切」的页签：它们是**两套审图逻辑**，只是共用同一批数据；
  审图页内不给对方入口，切换必须回「选择审图方式」。JEV 的启动页/审图页内部可以切，但那是同一条 JEV 线。

## Learnings 追加（2026-12-02 JEV 真实响应）

- 真实 `/v1/systemone` 响应是 `{"model","answers":{"verdict","quality","escalate"},"usage"}`，
  不是计划文档里的顶层字段；解析必须兼容 `answers` 包裹（以及旧的 `result`/顶层 mock）。
- `quality.score` 是 **criteria 索引**：6 个 criteria → 0–5，10 个 → 0–9，响应里的 `legend`
  给出索引到标签的映射。提示词/阈值按 0–10 编写，落库前要按 legend 最大索引折算；
  legend 不从 0 开始时视为已是目标刻度，不要拉伸。
- 地区限制不一定直接返回 451：网关会包成 502，body 里带
  `error.reason=upstream_region_unavailable` / `error.upstream.status=451`。按 body 归类为
  `region_unavailable`，并提示检查 `JEV_PROXY` 出口，别笼统记成 upstream_5xx。
- 代理出口正确时单次真实调用约 1–3.5s；同一 item + 提示词版本 + state 的未 force 调用会复用
  已有成功决策（0 调用）。force 调用使用带随机后缀的 idempotency key，不会占用普通 key。

## Learnings 追加（2026-12-02 JEV 并发实测）

- 真实 JEV 单次约 1.9–2.0s；串行批量吞吐约 0.5 项/s。通过服务并发 4 路：4 项墙钟 3.82s；
  并发 8 路：8 项墙钟 2.89s（单次 2.3–2.9s），无 429。并发是当前最大的提速杠杆（约 5–6 倍）。
- 服务端每个请求独立 SQLite 连接（WAL），`decide` 的幂等锁按键分离；8 路并发实测无锁竞争/写冲突。
- 上游延迟以模型推理为主（service 总耗时 ≈ 上游 latency_ms），TLS/连接复用收益有限，优先级低于并发。
- 默认 `manual.max_score=4` 在元数据-only state 下会把大量 `verdict=review` 项标成 `suggest_reject`
  （实测 score 折算后 3.4–4.0）；提速上线前应先小批量校准或暂时只展示徽标。

## Learnings 追加（2026-12-02 JEV 批量架构）

- 批量调用应放服务端后台任务：`jev_batch_jobs` 持久化进度，线程池 6 路，前端只轮询；关页/刷新不中断。
  前台并发池只作为旧服务端/接口缺失时的兜底，不建议作为主路径。
- 单条与批量共享一个进程级 `BoundedSemaphore(JEV_CONCURRENCY)`，避免多标签/多人把上游打爆；
  `JEV_PROXY` + https 目标用线程内 keep-alive CONNECT 连接（401 实测 0.67s→0.08s），其他路径保留 urllib。
- 连续 `JEV_BATCH_MAX_ERRORS` 次上游失败（地区/5xx/网络/超时）应熔断整批，别让 64 项全失败；
  停止只停止派发新项，在途请求结束、已落库决策保留。
- 服务端批量后，审图页徽标必须从 `/api/jev/decisions` 拉取；不要再依赖前台批量写入的 `S.jevCache`，
  尤其不要漏掉 `source==='dataset'`（这是本次冒烟超时的根因）。

## Learnings 追加（2026-12-02 JEV 自动三分类）

- 产品口径：JEV 只分 人工/通过/未通过；通过/未通过写 reviews（actor=JEV、actor_type=jev），人工留 pending。
  自动未通过**只改状态、不移动文件**；需要物理移出时走人工不通过/撤销。
- 人工审核优先：写 auto review 前检查现有行，actor_type!='jev' 一律跳过；人工 undo 后不要用启动回填重放，
  回填必须用 meta 标记只跑一次。
- 切换 auto 时必须回填已有影子决策，否则旧 suggest_reject 会把「人工」队列污染；回填前备份 DB。
- JEV 审图页不要保留「全部」筛选；默认 pending（人工），三档 人工/通过/未通过；审完状态变化后重新拉列表。

## Learnings 追加（2026-12-02 交付图本地校验）

- JEV 的 `state` 只有元数据、模型看不到图，成功调用也会把绝大多数项判成 `review`；
  `JEV_MANUAL_POLICY=reject` 会把它落成未通过。**不要用 JEV 的 0 通过率推断图片有问题**。
- 交付树 `all_users_正面_3张以上/manifest.json` 已有 `roi` 与 `content`，可直接做确定性校验：
  内容无第二个昵称/冒号（行首冒号忽略）、无相邻重复文字（叠词不算）、纯表情有效 → 通过；
  高度 >60px 时查 comments.jsonl，只有可拆成两条已知评论才判合并；真实快手 4,639 项得到 4,198 通过 / 441 未通过。
- 本地校验写 `actor_type=local`，人工行永远优先；重置已审项要同时清 `jev` 与 `local` 行。

## Learnings 追加（2026-12-02 JEV review 语义）

- `verdict=review` 不是「质量差」，而是模型明确要求人看；**不要把它当成自动未通过的依据**。
  低分只有在模型没要求人看时才参与 reject 判定。
- `JEV_MANUAL_POLICY=reject` 的适用范围是「未命中阈值的非 review 结果」；改策略/改代码时，
  新决策、复用旧决策、一次性回填三条路径必须一起对齐，否则同一张卡在不同入口显示不同结论。

## Learnings 追加（2026-12-03 本地校验像素检查）

- 纯 manifest 元数据看不出「文字淡出」：快手评论区顶部有渐隐遮罩/入场动画，目标行发灰但高度与文本都正常。
  判定用 ROI 灰度对比度（p95−p10）：正常 ~200+，淡出 ~60–120；阈值 `LOCAL_VERIFY_MIN_TEXT_CONTRAST`。
- 「内容重复」只应指同一个框里出现两条相邻评论；用户自己连续输入同一句话是合法评论，
  必须用 `comments.jsonl` 的已知评论集合来确认重复片段，不能只看字符串重复。
- 修这类「自动结论 vs 人工结论」的偏差时，先按审计记录把两类分歧（自动通过→人工不通过、
  自动不通过→人工通过）全部列出来，再逐类找共同像素/几何特征，避免只修用户指出的那一条。

## Learnings 追加（2026-12-03 JEV 图片模式）

- JEV 图片请求不是"传个 URL"：必须 `model=jev-preview`、把图片 base64 放进 `assets`，
  且引用名（如 `img1`）要出现在 `state` 文本里；漏了引用上游直接拒绝。
- 图片指纹必须进 state/幂等键，否则不同图共用元数据 state 会复用旧决策。
- 图片模式下 JEV 的 confidence 偏保守（好图可低到 0.73，个别 0.49）；`noul` 好图可到 0.30、
  坏图 ≥0.56。阈值要用真实正负样本校准，不能沿用文本模式的 0.85/0.15。
- `pass` 但未达阈值的项应留人工，绝不能因为 `JEV_MANUAL_POLICY=reject` 自动判未通过——那是误杀。

## Preferences 追加（2026-12-03 撞库原因）

- 撞库不通过原因必须包含业务口径的 `wrong_person`（命中账号不是名单本人）和
  `should_match`（未命中但最近账号应是本人）；命中/未命中分开展示，别只给画框类原因。
- 未命中图即使画质干净也不能自动通过：是否本人只能人工判断（spec 04 明确 match_score 只作参考）。
  本地校验只自动排除画质问题（合并/重复/淡出），`pass` 仍保持未审并归因 `marker_miss_needs_human`。

## Learnings 追加（2026-12-03 撞库补图）

- 撞库标记图不只来自交付树：`report.export_images` 原样复制交付图，`render.py` 再给
  `in_delivery=false` 的命中与「未命中最近账号」从视频现补。现补图没有 manifest，但能从
  `seg*/users.jsonl`（或 comments.jsonl）+ `pick_comments` 重放：目录名 = `sanitize(display(username,level))-张数`，
  文件序号 = 评论在 `pick_comments` 中的位置；同一账号跨段时第一段用原名，后续段加 `segN_`。
- 未命中图若 `best.in_delivery=true`，其实是交付图副本，直接按 `(账号目录,文件名)` 读交付 manifest；
  不要因为 kind=miss 就提前判 unknown。

## Learnings 追加（2026-12-03 本地校验误杀）

- 判「评论重复」或「高框合并」前，先看**整段正文本身是不是 `comments.jsonl` 里的一条已知评论**。
  是的话就是单条评论（用户自己把一句话写了两遍，或长评论里含两句），不能因为其中片段也是已知评论
  就拒绝。真实误杀：@想吃个肉丸 / 团团 / 女王琳琳 等 10 条被人工改回通过。

## Learnings 追加（2026-12-03 补图执行链）

- 补图不是只有扩图：真实用户底图不够时要 `batch_body` 生成正文；用户数不够时要
  `make_spec` 生成中文名再 `batch_produce` 出假用户。补图计划命令按 expand → body → mock 三段排。
- 正文生成只处理扩图 manifest 的 `origin=synthesized`；`batch_body --geom-source` 用原语料几何，
  按 `base_from` 映射到 `扩展N.jpg`。`--spread` 按账号目录轮转，同句 `--max-reuse 3`。
- 生成用户没有真图，不能套「假图 ≤ 真图」；他们的审核/补位上限是计划目标（`mock_fake_total`）。
- 交付 manifest 的 `segments[].out` 可能是跑批机 `/root/...` 绝对路径；本地副本要按段名找
  `<平台目录>/segN/comments.jsonl`，且 `is_file()` 要包 OSError，否则 PermissionError 直接中断。

## Learnings 追加（2026-12-03 mock 正文补真实用户）

- 真实用户「上限截断/下限不可达」时，缺口可以不走扩自己的图：用 `batch_produce`
  以 `--base-labels prefer_non_positive` 选底图，名单里 `exclude_dirs` 排除该用户自己的
  交付目录，再用 `batch_body` 重写正文。这样用户名与正文都换掉，成品才能当该用户的补图。
- `prefer_non_positive` 必须允许回退：本地交付 manifest 的 `labels` 只有「正面」，
  严格 `non_positive` 会 0 底图直接失败；「有非正面用非正面、没有用全部」才是可跑的语义。
- `batch_produce` 的清单没有 `base_from`，只有绝对 `source`；`batch_body` 的
  `--geom-source` 映射与 `--max-base-reuse` 计数都要认 `source`，否则新链路的几何全 missing、
  同底图复用不受控。
- 生成用户没有真实对照，按 avg（38 张）出片太浪费；固定按 `min_images` 出，够交付形态即可。

## Learnings 追加（2026-12-03 假≤真开关）

- 「假图 ≤ 真图」是业务约束，不是算法必然：一旦做成计划开关，所有执行/审核/CAP 路径都要
  跟着走同一个计划字段——生成时的 2×真图截断、materialize 的 remaining、补位 cap、
  删真图后的裁剪、reachable_target/state=done，漏一处就会出现「计划允许、结果页却判缺口」。
- 关闭约束后，超过真图的用户（over_real）应自动走 mock_body，否则 expand 只有自己的底图，
  数量根本补不到抽样目标。

## Vocabulary 追加（2026-12-03 底图池）

- **交付池 / 交付语料** = `all_users_正面_3张以上`（只含正面、每户 ≥3 正面）。
- **全部底图 / 直播全部评论池** = 同一场次所有评论（含中性/负面），账号宇宙来自
  `seg*/comments.jsonl`，图片需从视频导出；交付池只是它的一个正面子集，不能互相代称。
- 用户说「全部底图」时不要回答成交付语料；两者在配置里也是两个路径
  （交付树 vs `REVIEW_ALL_COMMENTS_ROOT`）。

## Learnings 追加（2026-12-03 本机执行器与进度）

- 服务端内嵌执行器不要同步跑在 Web 请求里：用后台单 worker 队列，请求只入队并立即返回；
  worker 执行前要轮询等待任务行可见，避免请求事务尚未提交时读不到。
- 进度要落库而不是只放内存：`progress/progress_text/log_tail` 写 `supplement_jobs`，
  页面轮询才能跨刷新/多标签一致；子进程输出用 `deque(maxlen=40)` 截尾，避免日志无限增长。
- 命令默认带 `--quiet` 时没有进度可抓；本机执行器应剥掉 `--quiet`，再按通用 `n/m`
  规则解析，不能假设 batch_* 有结构化进度事件。
- 服务重启会把内存队列丢掉，启动时必须把上次 `queued/running` 的本地任务显式标 failed，
  否则页面会永远转圈；子进程可能残留，需在文档里提示手工清理。

## Learnings 追加（2026-12-03 expand_plan 补账）

- `expand_produce --mode run` 不自己生成账，必须已有 `<语料根>/expand_plan.json`；
  本地副本/仓库 `out/` 常只有 manifest。执行链要在 expand 前检查并补 `--mode plan`，
  否则到第 N 条命令才 FileNotFoundError，前面的 body 已经白跑。
- P1 账不是只写一个文件：还会写 `expand_measure_timings.jsonl` 与 `expand_pairs.jsonl`。
  补账会改语料根，因此本机执行器必须拒绝 OSS 根，只允许本地副本；不能把“不动图片”
  误当成“完全不写源目录”。
- 集成测试里按 `commands[0]` 取 expand 会因新增 plan 段失效；应按 `stage` 找命令，
  同时断言 plan 段在 expand 之前。

## Learnings 追加（2026-12-03 expand 目标口径）

- `expand_produce` P1 是**按每个用户 1.6×自图**排片，不是按「补多少张」排片；把它直接
  接到服务端的 avg/抽样目标上，会出现大户（真图多、fake=0）拿走上限、小户（真图少、
  缺图多）jobs=0 的倒挂。`--only` 不能救：它只过滤账里已有的 job。
- 补图执行链必须把「谁要补、补到多少」显式传给 P1，而不是只传 seed/min-images；
  新增 `--targets-json {dir: target_total}` 后，P1 只规划这些人并按 target 算缺口。
- 已有 `expand_plan.json` 也要按新 target 重排；不能因为文件存在就复用旧口径。
- 产出缺口要分两层看：账里没排（4,610 张）和 body 闸拒掉（348→125），
  别把两者都算成「expand 出片失败」。

## Learnings 追加（2026-12-05 公网 HTTPS 部署）

- 公网域名打不开先分三层：DNS（`getent hosts`）→ 防火墙（云安全组 + 主机 firewalld/ufw）
  → 反代/服务。work1 的 firewalld 默认只开 22/tcp，`nginx -t` 和本机 curl 全绿也不代表
  外网可达；「没有到主机的路由」通常就是防火墙 reject，不是证书问题。
- 证书部署：pem 里要有叶证书 + 中间证书（`grep -c BEGIN CERTIFICATE` = 2），
  nginx 用同一个 pem；key 必须 chmod 600 且与叶证书公钥 sha256 一致。
- HTTPS 站点要同时放行 80 和 443：80 只做 301 跳转，但 Let's Encrypt/续期校验和
  用户手输域名都依赖它。服务只绑 127.0.0.1，由 nginx 终止 TLS。
- 审图服务上公网时 `.env` 必须 `REVIEW_COOKIE_SECURE=1` + `REVIEW_PUBLIC_BASE=https://...`，
  否则 session cookie 和图片 URL 会按 http 生成。
- systemd 单元 + `systemctl enable` 才是可交付的部署；`nohup` 起的进程重启即丢。

## Learnings 追加（2026-12-05 补图 callback 跑批）

- `REVIEW_SUPPLEMENT_EXECUTOR=callback` ≠ 自动执行：它只入队，必须有外部进程取任务；
  看到「已入队 · 执行器 callback」先确认有没有 worker，不要在页面反复点执行。
- 线上部署的仓库可能「半个版本」：`supplement.py` 会生成 `--targets-json`，但同目录的
  `expand_produce.py` 不认这个参数。跑批前先 `--help` 对一遍命令里的参数，再决定同步代码。
- 服务器跑 mock_scale 必须装 `fonts-noto-cjk`；缺字体时 expand 不报错退出，而是每张图
  `FontNotFoundError` 后跳过，最终「出片 0」但脚本 rc=0，很隐蔽。
- 补图链的 `body` 是**整体替换**不是补位：某账号只要 body 成功一张，`_collect_local_produced`
  就丢掉该账号全部 expand 图；而 `build_commands` 的 expand 命令没写 `out`，扫描阶段
  根本看不到 expand 树。汇总时要自己按账号做「body 优先 + expand 补足到 fake」。
- P1 的 `base_cap`/`per_target_per_base` 决定 expand 的产能上限；计划里的 `fake_total`
  是按 avg 算的目标，不是可出片数。差距要先看 `expand_plan.json` 的 `meta.counters.planned`。
- 两机并行时按语料分链即可（不同语料互不写同一 `expand_plan.json`）；同语料不要并发跑 plan。
  2 核机 `--workers` 用 1~2，两个链并行时各 1，避免 3G 内存 OOM。

## Learnings 追加（2026-12-05 字体/颜色诊断）

- 判断「字体对不对」不要只看截图：按**真实墨迹高度**对齐后量「候选字体宽度 ÷ 真实宽度」，
  同字高下比值偏离 1 就是字面宽窄不匹配；只缩字号会把字高一起改掉，不能替代换字体。
  实测 Noto 对抖音 1.128、微博 1.169、快手 1.057、视频号 1.005 ⇒ 平台差异真实存在。
- 取色不能取「最亮 25% 墨迹均值」：emoji、绿框、JPEG 色偏都比白字亮，会整体拉偏。
  正确做法是先排除 emoji/徽章/绿框，再对剩余文字核心像素取中位数。
- 名字取名字区、正文取正文区，不能串用；同平台的标准色要收敛（白字吸附 #FFFFFF），
  否则会写出 #F8FEF8 / #FCFDF8 这种「肉眼是白、数值带绿/黄」的颜色。
- 用户级固定色要基于**清洗后的样本**：名字里的 emoji（读你💎）和正文里的 emoji（赞/666）
  会让同一用户的多张图都稳定地错，取中位数也救不回来。
- 含真实昵称截图的方案文档放本地并 `.gitignore`（与 `data/rows-mock` 同一隐私口径）。

## Learnings 追加（2026-12-05 字体/颜色落地复核）

- 方案里的宽度比要**按出片真正用的尺子**复核：把 Noto 的墨迹高度缩到真实墨迹同高再比宽度。
  实测方案 00_0 = 1.013、二哥 05/06 = 1.015、本机 500 条中位 1.011，不是方案里写的 1.128。
  结论未核实前不要套 0.887 的横向压缩，否则会把本来正确的字写窄；字体档案保留为可选项。
- 颜色修正的「核心像素」仍取最亮 25%，但把**均值换成中位数**，并按上游 `emojis` 框 +
  高彩度列段排除 emoji；只取全墨迹中位数会量到灰边（曾把白字量成 #7E7E7E）。
- 防回归兜底：新色若比旧 `_core_color_of` 离平台标准色更远（>3 ΔE）就保留旧色；
  淡入/半透明帧只剩低对比边缘时特别容易触发。
- 排除列切片必须先夹到 `[0, width]` 且 `hi > lo`；`exclude_cols[0:-4]` 会静默排除整段正文。

## Learnings 追加（2026-12-05 字重）

- 用户纠正：「真图的字更粗」。字体有两个独立维度：**宽度**（同字高墨宽比）和**笔画密度**
  （墨迹像素 / 包围盒）。只对齐宽度会让字看起来偏细；判断字重看 fill ratio，别只看宽高。
- 本机 Noto 回退下，真实直播 UI 更接近 **Bold**：二哥名字 fill ratio 真图 ~0.47，
  Medium ~0.35、Bold ~0.44~0.48；改 Bold 后视觉与真图接近。
- 宽度系数 0.887 与字重是两件事：Bold 同字高宽度比已降到 0.975，再乘 0.887 会到 0.902（偏窄）。
  先换字重，宽度系数等更多样本确认。

## Learnings 追加（2026-12-05 间距/卡片/live 数据）

- 补图的「尾巴整体平移」必须用**紧贴文字的上游 geom**（comments.jsonl 的 text_box）。
  交付 ROI 常是整行宽（含右侧卡片/视频画面），没有 geom 时 tail_span 会把卡片圈进尾巴，
  名字一变宽整块（含卡片）就被搬走。抖音过去 needs_geom=False 直接不读 geom，是根因。
- 名字变宽/变窄只平移尾巴，**正文阶段必须知道 tail_shift**：expand manifest 写
  `tail_shift`，batch_body 映射 geom 时把 text_box.x2 / colon_box / 冒号右侧 emojis
  一起平移；否则冒号↔正文距离会变。
- saturation_run 的列段平均彩度会被徽章/气泡背景稀释：首字并段时槽位少一个字
  （「琳琳大王」→ 只换「大王」）。有 geom 时在名字窗口内按**每列**彩度扩槽位。
- Bold 后正文框里白字占比可能超过背景 ⇒ `_estimate_bg` 全框众数会选成字色（白），
  墨迹掩码反转。先取外圈 1~2px 的众数（≥25% 才用），否则退回全框。
- 擦除矩形的下沿可能贴到绿框；残余统计要忽略荧光绿，否则干净图恒判 RESIDUAL。

## Learnings 追加（2026-12-05 平台字重分档）

- 字重是**平台属性**，不是全局开关：用户明确「抖音要加粗、快手不用」。
- 用两种尺子选档：fill（墨迹/包围盒）和 stroke（2×距离变换均值/字高）。
  实测：抖音 REAL 0.422/0.0832 → Bold；视频号 0.398/0.0615 → Medium；
  快手 0.419/0.0603 → Regular/Medium 几乎并列（按用户口径取 Medium）；
  微博 0.363/0.0658 → Bold。
- 渲染、宽度规划、字号拟合必须用**同一个字重**：`draw_text.load_font(size, weight)`、
  `replace_username(profile=…)`、`batch_body(platform=…)`、expand 的
  `fit_font_size_for/expected_width/calibrate_width_k` 都走 profile.weight。
