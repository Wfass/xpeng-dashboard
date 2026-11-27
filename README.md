# 小鹏 E28 仪表歌词

E28 这套座舱，中控是 Android（骁龙 820A），仪表是另一块 i.MX6，跑 Linux 3.0.35 + Kanzi，两者走共享内存通信。想把 QQ 音乐歌词显示到仪表上，正规路子全是死的：

- 原厂有个独立歌词消息 `0x2170166e`。原厂自己调用它，SomeIP 回 `client (0x0)`。这车上没这功能。
- `ICM_INFOCARD_ADD` 属性可写，消息发得出去（SomeipClient 日志躺着），仪表一个像素都不给你。
- 音乐消息 `0x21701608` 结构翻烂了，没有宽高、位置、全页任何字段。660×660 的图进去，就被塞进 240×240 的封面框。
- 想画到仪表屏上？`dumpsys display` 里根本没有这个显示设备。

剩下的办法只剩两个：骗过仪表，或者进仪表。两个都干了。

## 车上现在什么样

出厂状态。card.kzb、card.xml、ECluster 启动脚本全回退，哈希和出厂件对得上，跑了一晚上没动静，根分区只读。车能开。

三件事得知道：

1. **别把 v23 装回去。** 11-21 深夜我用 MediaSkip 自动切歌压测，仪表整机重启，之后 ECluster 十五秒一轮 boot loop，把注入库的 LD_PRELOAD 摘掉才停。752MB 内存、零 swap，切一首歌就往 Kanzi 主线程塞一张纹理，崩是应得的。真凶还没钉死。复盘在 `patches/README.md`，接着干之前必读。
2. **有个属性没收拾**：`persist.sys.send.xpmusic.toicm=false` 还在，是当时关原厂歌名覆盖用的。上车先 `getprop` 看一眼，要恢复：`music-sync-config.sh restore`，再驻车重启 XUIService（用 `restart-xui.sh`，按包名 `am crash` 会杀到 `:opencarsvc`，白折腾——这个属性是类加载时读的，不重启不生效）。
3. **别刷 `icm-package/`。** 那套是 OTA 整包，`update` 程序会 `dd` 重写 U-Boot、`mke2fs` 格式化活动 rootfs、串口 xmodem 灌 MCU，`fdiskmmc.sh` 只在车上存在。它是变砖底牌和原厂文件源，不是刷机工具。刷写机制的反解在 `research/ICM_FINDINGS.md`。

## 链路（v19/v23，已停用，架构有效）

worker 是中控上一个裸 Java（app_process），从 `com.xiaopeng.musicradio` 的 MediaSession 里拿标题、LRC（在 `lyricInfo.lyricContent`，小鹏私货）和播放位置，算出当前第几句。

歌词进仪表两条腿：一条是伪造音乐消息，song/artist 字段塞文本，Kanzi 原生渲染；另一条是 v19 起的注入库 `/data/liblyrics_inject.so`——LD_PRELOAD 挂进 ECluster，轮询 `/tmp/lyrics-live.txt`，直接调 `addValue` 写四个自定义通道。新通道必须在 card.xml 里声明，不声明 `addValue` 静默丢，这个坑踩过。备份：`ECluster.real`、`/data/card.xml.orig`。

卡片是二进制 card.kzb，`patches/` 里每版一个 Python 生成器，从出厂件重建，每处编辑带断言，改完全量哈希，随时 `restore-original`。Kanzi 的渲染行为全靠实车截图量出来——srt 是左上角、节点 Opacity 和 PNG alpha 一概无视（要压暗就把 RGB 乘进像素）、字形对齐是 277 不是 263。这些在 `research/kzb-re/NOTES.md`，每一条对应一次白跑。

## 怎么跑

```sh
bash start.sh    # 重编译，起 worker。仪表端是干净的，只会走音乐消息那条腿
bash stop.sh     # 停 worker，恢复 xpmusic 属性
bash control-app/build-control-app.sh   # 控制 APK，只管存 lyrics-style.json
```

worker 不会开机自启——普通 APK 没那个特权。

## 走到哪了

```
10-22  音乐消息伪造通了，歌词能在仪表音乐卡滚
10-23  InfoCard 失败；FTP :2221 拉下整套仪表固件（底牌到手）
10-28 ~ 11-16  v1-v5：改 card.kzb，图片卡转原生文字卡
11-17 ~ 11-20  v6-v18 借导航消息四条通道凑行 → v19 注入库+专用通道，全链路实车通
11-21  v21-v23 专辑封面背景，渲染坑清零 → 压测崩车，全面回退
```

功能上是做出来过的——四行左对齐、专辑图压暗做背景，截图在 `build/meter-v23-*.png`。输在稳定性和那台 i.MX6 的家底上。下一步方向也清楚：封面纹理这条腿要么整个砍掉，要么彻底改道，加内存水位自检。
