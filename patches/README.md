# 仪表歌词卡片

## 待部署：v14（克隆文字框隔离实验：验证 Kanzi 能否加载克隆节点）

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

## 当前部署版：v5（居中版式）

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
