# 仪表歌词卡片

## 事故复盘 2026-11-21 深夜：v23 切歌压力导致仪表整机重启，已全面回退出厂态

用 `research/MediaSkip.java`（CDU shell 身份驱动 `com.xiaopeng.musicradio` 的 MediaSession transportControls，可脚本化连切 N 首）做对照实验：

1. **worker 关 + 出厂卡**：连切 6 首，仪表 ECluster PID 全程不变（25347）。logcat 里出厂通道自己推 `Music picLen=331776` 封面也没事——切歌本身无害。
2. **worker 开 + v23**：ECluster 连续重启（25347→26099→26241→26359），第 4~5 次切歌时**仪表整机重启**（frpc 掉线 ~90 分钟才自恢复；仪表 uptime 归零。i.MX6 仅 752MB 无 swap、常年 740MB used——内存压力下的疑似 OOM/panic，非单纯进程级 watchdog）。
3. **仪表重启后 v23 卡 + 注入库（worker 关）**：ECluster 每 ~15s 重启（boot loop）；换 **v19 卡同样 loop**——与卡内容版本无关。
4. **去掉 LD_PRELOAD（wrapper 恢复纯 exec）**：立即稳定（PID 8766 保持 90s+ 不动）。

未完成的隔离项：出厂卡+注入库（不改卡）未单独测；boot loop 真凶待定（注入库 vs 卡改动 vs 重启后环境）。下次迭代先补这个矩阵，并先把 worker/切歌压力与注入库的并发（addValue 时机）查清。

**当前状态（安全港）**：`/app/hmi/bin/card.kzb`=出厂（sha1 a1de069f…）、`card.xml`=出厂（sha1 8e6c0f02…）、wrapper 无注入（原 wrapper 备份 `/data/ECluster.wrapper.bak`）、根分区只读、ECluster 稳定、中控 worker 已停。恢复注入链路：remount-rw 还原 LD_PRELOAD 行（或 `cp /data/ECluster.wrapper.bak /app/hmi/bin/ECluster`）→ 重启 ECluster → remount-ro。

## 当前部署：v23（专辑图背景 + 左对齐单行四行制，实车截图 2026-11-21 22:06；深夜因上述事故已回退）

v19 的四个专用歌词通道与注入链路保持不变；v21-v23 在卡片版式上迭代三轮：

- **v21**：把原厂封面层（`inImage/InImage`，内图绑定 `##Template.117`=MusicTexture）恢复为歌词背景——
  尺寸 1.0→460px、去掉 `Visible←DataLayer.146`（ImageState）门控改静态可见、`DefaltCover` 底板钉死隐藏、
  追加 Opacity(22)=0.35。**实车教训**：图片节点按 **srt=左上角** 渲染（vec2(123) 锚点与 Opacity(22)
  属性都被引擎忽略），(340,380) 把封面挂到了卡片右下角。
- **v22**：srt 改 (110,155)（卡片原点=屏幕 x1200、1:1），圆盘正中；Kanzi 不吃节点 Opacity、**也不吃
  PNG 的 alpha 通道**（两次实测天空亮度 p50 221/231 不降），改为 worker 侧 ColorMatrix 把专辑 RGB×0.35
  再发（实测 p50=77，深色底上等效 0.35 不透明度）。
- **v23**（当前）：按用户反馈四点整改——
  1. **切歌重启缓解**（worker）：专辑 PNG 只在切歌与每 6 个 keepalive 时随音乐消息发送（原来每 5s 都传
     112KB 大图，i.MX6 纹理上传尖峰疑似触发 kanziMainThread 看门狗）；PNG 先缩到 ≤460px；lyricsPush 与
     image 发送间隔 120ms；
  2. **行距统一、每行一句**：四行文字中心 260/342/424/506（等距 82），worker 每通道只推一句 LRC（去掉
     row4 多行堆叠）；
  3. **不出封面**：文本块宽 400（盘宽 460 内），超长句最多折两行；
  4. **左对齐**：文字块 `Node.HorizontalAlignment(263)` 与 `TextBlockConcept.TextHorizontalAlignment(277)`
     一起 2→0（只改 263 时块动了字仍居中——**277 才是字形对齐**），文本左缘统一在卡片 x=150。
  ▶ 播放徽标是状态驱动浮层（`Image/Image`，随状态显隐、静态 Visible=0 会被 MusicStateManager 覆盖）；
  实测其中心=srt+(131,370)（v23-c 标定），已把 srt 挪到 (309,220) 停到圆盘右下空区。

生成器 `make_text_lyrics_card_v23.py`（从工厂 KZB 全新重建，含 v19 全部声明）/
`card.text-lyrics.v23.kzb`（SHA-256 `ab1e671f…edc10`）。回滚：`activate-candidate-v19` 或 `restore-original`。
worker v23：`src/MusicLyrics.java`（缩图、压暗、单行、图片节流）。

## 历史：v19（专用歌词通道 + 仪表注入，实车通过 2026-11-20 18:43）

v17/v18 借用导航文字通道，歌词要伪装成导航报文投递，且真实导航时会被导引文本抢占。v19 改为
**四条专用通道 + 仪表进程内注入**，运行时不碰 ICM 属性、共享内存与导航通道：

- **KZB**（`make_text_lyrics_card_v19.py`，SHA-256 `0e81f705…5383`）：`/$strings` 追加
  `Card.Lyrics.Row1..Row4`；DataLayer 声明 178←Row1、179←Row2、180←Row3、181←Row4（克隆 269 记录）；
  四行绑定改指这四条（1 行 Name/Bold44、2 行 Singer/Medium30、3/4 行克隆 26/22px，版式同 v18）。
- **仪表 card.xml**（根分区）：`<Lyrics><Row1..Row4 type="string">` 声明必须追加到
  `/app/hmi/bin/xml/card.xml`——`ClusterDataSource` 按 XML 建属性表，`addValue` 只认已声明键。
  已备份 `/data/card.xml.orig`；`IcmCardDeploy cardxml-add-lyrics`（含 remount-rw/ro）与
  `cardxml-restore` 两个 op。**这一步缺失是 v19 首测显示占位 `Text` 的根因**。
- **注入库** `inject/liblyrics_inject.c` → `/data/liblyrics_inject.so`（LD_PRELOAD，ARM32，
  -nostdlib 纯 syscall）：hook clock_gettime 等，每 200ms 读 `/tmp/lyrics-live.txt`
  （`\x1e` 分行），哈希变化才调用 ECluster 自身的 `ModelData::addValue`(0x5734a0) +
  `KanziCard::updateKanzi`(0x0d96a0) 推四行。wrapper `/app/hmi/bin/ECluster`（原二进制备份为
  `ECluster.real`）。`install-wrapper`/`restore-wrapper`/`wrapper-status`/`inject-full` 等 op 在
  `IcmCardDeploy`；日志 `/tmp/lyrics-inject.log`，自检链：library loaded → clock hook active →
  exe ok → lines pushed。
- **worker v19**（`src/MusicLyrics.java`，`build/cluster-lyrics.jar`）：renderMode=0 时把
  当前句+后三句经仪表管理 RPC(:30510) 写 `/tmp/lyrics-live.txt`（base64 + mv 原子替换）；
  音乐消息 song/artist 恢复真实曲名曲人（原生音乐卡不再被歌词占用）。
  调试工具 `research/LyricsSet.java` → `/data/local/tmp/lyrics-set.jar`（手动写四行）。

实车验证（18:41-18:43）：`LyricsSet 第一行大字…` 四行按各自字号/透明度渲染；v19 worker 上线后
《全是爱》歌词随播放推进，四行级联正常；注入日志 2 次 lines pushed；ECluster PID 稳定、根分区 ro。

遗留：待机/播放时原生 ▶ 图标（`Image/Image` 节点）浮在第 2 行——v18 的 `Node.Visible=0` 被
`MusicStateManager` 的状态写入覆盖（state 里 `Image/Image` 目标写 Visible）。可选修法：worker 的
音乐消息把 `status` 恒置暂停、音乐消息 `IsBarShow/PlayState` 走默认，或在 inject 库里把
`Card.Music.PlayState` 的 addValue 吞掉（PLT GOT 改写）。

## 历史：v18（样式统一 + 水平居中 + 隐藏播放图标，实车通过 2026-11-20 17:25）

v17 功能已通，但截图暴露三处观感问题，v18 只做样式修正、不动通道：

1. **3/4 行左偏**：克隆组宽仍是 462，而 1/2 行在 v13 已加宽到 620；文字块是组内居中（263=2），
   所以 3/4 行整体左移约 80px。v18 给每个克隆组补 `Width=620`（tx=30），四行共用 x=340 中轴。
2. **层级反了**：v17 的 3/4 行克隆 `Name`（Xpeng-Bold、不透明度 1.0），比第 2 行（Singer、Medium、
   0.6）更亮更重。v18 改为克隆 `Singer`（470B），3/4 行 = Medium + 0.6，只靠字号 30→26→22 递减。
3. **播放图标浮层**：原生 `Image(0x4f2)`（`card_music_pause`）藏在封面位置，现在浮在第 2 行旁边。
   v18 给该节点追加 `Node.Visible(115)=0`（属性袋末尾插入 8B 记录并 +1 计数）。

版式：1 行 Name/Bold/44px/1.0；2 行 Singer/Medium/30px/0.6；3 行 26px/0.6（nav Distance）；
4 行 22px/0.6 多行（nav RoadName）。生成器 `make_text_lyrics_card_v18.py` /
`card.text-lyrics.v18.kzb`：SHA-256 `9f959c5f85086d5a64e9a0a2cfeaa58f7c9812332fec10adc364a8f9d06020ed`，
prefab 5249 字节，重新解析消费完。实车截图 `build/meter-v18-a.png`：四行同轴居中、无播放图标、
ECluster PID 1149 稳定。

## 历史：v17（四行级联 + 导航通道声明，实车通过 2026-11-20 17:18）

v16 实车四行都渲染、字号各自生效，但第 3/4 行显示占位 `Text`。根因已定位在 **DataLayer 声明**：
`Card_Music/DataLayer` 只声明了 `269←"Card.Music.String1"`、`270←"Card.Music.String2"` 等音乐通道，
v16 克隆行绑定的 `DataLayer.178/181` 没有声明，`addValue("Card.Navigation.*")` 的值到不了行上。
v17 在 DataLayer 绑定块追加两条 76B 声明（克隆 269 记录，只改 target 与通道名字符串索引）：

- `178 ← "Card.Navigation.Distance"` ← `navi.segmentRemainDistDisplay`
- `181 ← "Card.Navigation.RoadName"` ← `navi.nextRouteName`

生成器 `make_text_lyrics_card_v17.py` / `card.text-lyrics.v17.kzb`：SHA-256
`c419deae0e8166cec0db8c63c882818e6dddf094ff2a32f0f8482d53ab8c0c6d`，prefab 5253 字节，
重新解析恰好消费完。版式同 v16：1 大字 44 + 3 小字 30/26/22。

**实车验证（17:18-17:20）**：`research/NavProbe.java` 发坏 JSON → 仪表 `Fail to parse navi cjson`；
发缺字段报文 → 一串 `no …!`（logW），证明共享内存 0x21701601 投递与 GetNaviData 解析都正常。
v17 激活后四行全部显示且随播放推进：1 大字 44、2 行 30、3 行 26（nav Distance）、4 行 22（nav RoadName）。
ECluster PID 稳定、无重启循环。worker 补丁 `worker-v17-cascade-nav.patch`（含 msgType，消除
`no msgType!` 警告），jar `build/cluster-lyrics-v17.jar`。

## 历史：v14（克隆文字框隔离实验：验证 Kanzi 能否加载克隆节点）

v7（克隆 + 改绑导航通道）实车导致 ECluster 重启循环，复盘发现候选包的**容器重建与节点块边界都正确**（两个 412 字节克隆块干净落位，slot 4149→4598 与预期一致），所以崩溃只剩两个可能：克隆节点本身，或同一版首次发送的**不完整导航 JSON**。v14 把变量拆开：只克隆、不改绑。

- 版式 = v13（1 大字 + 5 小字）；把静态占位节点 `None` 换成 `String1_Static` 块的克隆：字体 26、高 80、宽 540、位置 (30,545)、`ConstrainContentHeight=0`，**绑定仍是已验证的 `Music.String1`(269)**，节点名沿用 `None`。
- 与模板逐字节比较只有 11 处差异（高/宽/变换/字号/constrain/名字），其余 401 字节与原厂一致；父节点子节点数量不变（1:1 替换）。
- 预期画面：v13 的六行歌词不变，**在最下方多出一行 26px 的"当前句"**（与大字行内容相同）。出现即证明克隆块可用，下一步只需改绑 `Navigation.Distance`(178)。
- `make_text_lyrics_card_v14.py` / `card.text-lyrics.v14.kzb`：SHA-256 `a685cf9505aadd1b9e179e7a75457c3ea83958dab538fd43449d28763471cc37`（1253132 字节，已 stage 到仪表 `/data/icm-card-candidate-v14.kzb`）。
- `text-lyrics-card-candidate-v14.json`：克隆字段与待验证项。
- **实车结果（2026-11-20 13:16）**：激活后 ECluster 进入重启循环（PID 每 ~5 s 变化，`kanziMainThread` 卡死管理告警），13:17 已回滚 v13 并重启，PID 1158 稳定。→ 结论：**整块克隆已绑定文字节点会让 Kanzi 加载阶段卡死**（与 v7 同一原因，不是导航报文）。原生多文字框路线暂不可行，详见 `research/kzb-re/NOTES.md` 进展 5。


## 待部署：v7-A（四行原生文字，占用导航文本通道）

v7 在 v6 基础上把第 4 槽做成**四个独立文字框**：两个占位文字节点（None / None_1）被替换为"已绑定 String1 的文字节点"的克隆，改名后分别绑定 `DataLayer.Card.Navigation.Distance` 与 `DataLayer.Card.Navigation.RoadName`。仪表 ECluster 的导航消息（0x21701601）会把 `navi.segmentRemainDistDisplay` / `navi.nextRouteName` 写入这两条通道（反汇编确认 `refreshNavigationToast` 四参分别写 Distance/DistanceUnits/Moves/RoadName），CDU worker 同时发音乐消息与导航消息即可填满四行：

| 行 | 通道 | 内容 |
|---|---|---|
| 1（小） | Navigation.Distance | 上上句 |
| 2（小） | Navigation.RoadName | 上一句 |
| 3（大） | Music.String1 | 当前句 |
| 4（小） | Music.String2 | 下一句 |

- `make_four_row_card_v7.py` / `card.text-lyrics.v7.kzb`：SHA-256 `ae07665ea6c7b3298617b9733e3350cee021bc1527c0258ffafd645ba11e7649`。
- `text-lyrics-card-candidate-v7.json`：通道映射、克隆行几何与待验证项。
- worker 已加 `sendNavText()`（同一共享内存队列，属性 0x21701601），原生文字模式下每个刷新周期同时发导航消息。
- 待实车验证：导航文本通道是否可写；真实导航时行 1/2 会被导航文本覆盖；无导航时 Guidance 组应保持隐藏；四个克隆节点 Kanzi 是否能正常加载。

# 仪表歌词卡片

## 待部署：v6（多行折叠 + 隐藏进度条）

按用户 v5 实车反馈制作：进度条不好看→两条进度条节点高度 8→1 隐藏；长句截断“…”→关闭两个歌词文本块的 `ConstrainContentHeight`（u32 标志 1→0）并把行高放大（77→180、55→110），长句由 Kanzi 自动折行显示；要多行歌词→中控文字模式改为三行折叠：大字行=当前句（长句自动折行），小字行=上一句+下一句（换行分隔），控制页开关“上一句+下一句/仅下一句”。worker/APK 1.4 与 `IcmCardDeploy` v6 槽位均已构建，等待车机回线后走 P 挡门禁→激活→重启→读回校验。

- `make_text_lyrics_card_v6.py` / `card.text-lyrics.v6.kzb`：SHA-256 `0f25cb49bf99487512577f8713e5a51eb5b579d5b8ea63e78f4986a668bc0692`。
- `text-lyrics-card-candidate-v6.json`：逐处差异与待验证项（Kanzi 换行渲染、无裁剪）。

## 历史：v5（居中版式；当时为当前部署版，现车上为出厂卡）

v5 在 v4 断言式编辑之上追加同长版式记录：进度条下移基线不变、变换 ty 435→270（移到歌词组上方）；第一行节点宽 462→620、文本块宽 360→540（字号 52 下约 10 个汉字不再截断）、变换 (130,470)→(50,310)；第二行同样加宽、变换 (130,537)→(50,400)——歌词组整体上移到卡片中部。

- `make_text_lyrics_card_v5.py`：生成器（逐处断言 + 目录重建）。
- `card.text-lyrics.v5.kzb`：SHA-256 `dc46bf3d2c24d86ccb632e790ee3dcac31923628f1af6408d87bc3c91a51947b`。
- `text-lyrics-card-candidate-v5.json`：逐处差异与待目视确认项。
- `backups/ICM-20261028-readonly/card.kzb.active-candidate-v5`：v5 活动文件实机读回（与候选一致）。

## 历史：v4（原生文字，不再传图）

第 4 槽“歌词”现替换为原厂 `Card_Music` prefab 的一份修改拷贝：两个 240×240 封面图节点尺寸收敛到 1.0（隐藏），两条已绑定 `DataLayer.Card.Music.String1/String2` 的原生文字行放大到字号 52 / 33。中控不再发送任何 PNG，歌词以歌词文本经原厂音乐消息的 song/artist 字段到达，由 Kanzi 用 Xpeng-Bold/Xpeng-Medium 样式与原生日夜状态管理器直接在仪表渲染；进度条与 `progress/total` 原生驱动不变。选择器显示“歌词”，复用媒体图标。

- `make_text_lyrics_card_v4.py`：从原厂 KZB 离线生成的候选生成器（逐处断言、同长编辑、目录重建）。
- `card.text-lyrics.v4.kzb`：候选，SHA-256 `1f3a8610503f363a43172fad9533cc2a889ad020c33ce7ae9831d2171d821322`。
- `text-lyrics-card-candidate-v4.json`：候选结构、逐处差异与待目视确认项。
- `backups/ICM-20261028-readonly/card.kzb.active-candidate-v4`：v4 活动文件的仪表实机读回（重启前后 SHA 与候选一致）。

v4 已激活：写入 `/app/hmi/bin/card.kzb` 并重启仪表，重启前后读回 SHA-256 均为候选值，根分区恢复只读，ECluster 进程存在；中控文字模式 worker 已启动，日志 `renderMode=0 imageBytes=0`。回滚件 `card.kzb.active`（原厂活动实机读回）与 `IcmCardDeploy restore-original` 通道均在。两行文字的实机间距、纵向位置与长句换行仍待用户照片确认，必要时按 `text-lyrics-card-candidate-v4.json` 的 unvalidated 项做同长变换编辑再迭代。

## 历史：v3（导航大画布图片版）


第 4 槽“歌词”现复用原导航卡片的 `MapBG` 大画布（660×660），将画布纹理输入从 `NaviTexture` 改接到 `MusicTexture`。歌词画面自带歌名、歌手和前/当前/后句，因此不依赖原音乐卡片下方的原生文本行。选择器仍显示“歌词”。

- `card.song-lyrics.v3.kzb`：从原厂 KZB 离线生成的候选。
- `song-lyrics-card-candidate-v3.json`：候选结构、部署读回和待目视确认项。
- `backups/ICM-20261028-readonly/card.kzb.active-candidate-v3`：v3 活动文件的仪表实机读回备份。
- `backups/ICM-20261028-readonly/card.kzb.active-candidate-v2`：上一版 v2 回退副本。
- `backups/ICM-20261028-readonly/card.kzb.active`：原厂活动资源备份。

v3 写入 `/app/hmi/bin/card.kzb` 后，重启前后两次从仪表读回的 SHA-256 均为 `6bcbb9bd81512664f7a66742864a82df7097160492f235fd302706c1987c2a62`。重启后根分区为只读，ECluster 进程存在；中控歌词服务已重启，日志确认提交 660×660 歌词图像。静态 KZBF 检查通过：目录仍有 446 项，除 Trip 卡片和三个左右卡片选择器条目外，其余资源载荷逐字节不变。

卡片布局和歌词字号还需要现场照片确认；导航 prefab 的 Guidance/LaneIcon 子节点在导航进行时是否会遮挡，也尚未实车确认。

## 回退副本

- 原厂：SHA-256 `a742743904465ba1932f4363ca034e385490132a758a7a29412616ed56920eac`。
- v1：SHA-256 `1529c9da55be139ff0c395d211666ead9e02a53bc4744fcba15f7c258b90b4d1`。
- v2：SHA-256 `9e9e1b27692b210719951f2db347333d1552bdfb1e0053c7d11c1b0aea304f87`。

v1 曾在实车上显示可选，但 600×600 图像与原生歌名、歌手区域重叠。v2 调整为 600×430 后仍显得布局异常，因此 v3 改用导航卡片的大面积 MapBG。
