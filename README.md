# 小鹏 E28 仪表歌词

想让我们这台 P7（E28）的仪表显示 QQ 音乐的歌词。前后折腾了一个多月：从中控侧伪造音乐消息开始，一路走到把仪表的 Kanzi 卡片资源逆向、自己写了个注入库进仪表进程。11-21 深夜压测把仪表刷到整机重启，全部回退到出厂。车现在没事，所有东西都在仓库里，这篇 README 记录走到哪了、坑在哪。

深度细节不在这里：卡片格式和逆向结论看 `research/kzb-re/NOTES.md`，卡片各版本的部署和事故看 `patches/README.md`，仪表固件研究看 `research/ICM_FINDINGS.md`。

## 车上现在的状态（2026-11-22）

- 仪表 = 出厂状态。card.kzb、card.xml、ECluster 启动脚本全部回退，读回哈希和出厂件一致，观察稳定，根分区只读。
- 中控的歌词 worker 已停。歌词控制 APK 还装在车机上，只是没跑。
- 有个没收拾干净的：`persist.sys.send.xpmusic.toicm=false` 这个持久属性还在车上（当时为了不让原厂歌名覆盖歌词改的）。下次连上车先 `getprop persist.sys.send.xpmusic.toicm` 看一眼，想恢复就 `music-sync-config.sh restore`，再驻车重启一次 XUIService。
- **别直接往车上再装 v23。** 11-21 那次切歌压测导致仪表整机重启、之后 ECluster 无限 boot loop，真凶没定位清楚。要接着做，先读 `patches/README.md` 里的事故复盘。

## 怎么跑

```sh
bash control-app/build-control-app.sh   # 出 APK: build/lyrics-control/歌词控制.apk
bash start.sh   # 重编译并起 worker（要 adb 到中控）
bash stop.sh    # 停 worker，顺手恢复 xpmusic 属性
```

车机重启后 worker 不会自己起（普通 APK 没系统特权，起不了 app_process）。

## 这套东西怎么工作的

中控 worker（`src/MusicLyrics.java`，app_process 跑的裸 Java）从 `com.xiaopeng.musicradio` 的 MediaSession 拿曲名、歌词 LRC（藏在 `lyricInfo.lyricContent` 里）和播放位置，然后：

- **文字模式**：走原厂音乐消息 `0x21701608`（`[u32 jsonLen][json][png]` 写共享内存队列），song/artist 字段塞歌词，仪表 Kanzi 原生渲染；后来配上 v19 的注入库（`/data/liblyrics_inject.so`，LD_PRELOAD 进 ECluster，轮询 `/tmp/lyrics-live.txt` 往四个专用通道写），有了独立于音乐卡的四行歌词。
- **图片模式**（早期路线）：把歌词画成 PNG 随音乐消息发，被仪表缩进封面框里，效果一般，放弃。

控制 APK 只管存样式到 `lyrics-style.json`，worker 每秒读一次。切歌不要做过渡动画——仪表图像通道多帧更新会卡。

原厂歌名会来覆盖：`XUIService` 的 `sendMediaInfoToIcm()` 看 `persist.sys.send.xpmusic.toicm`，类加载时读一次，所以改完属性必须重启 XUIService 才生效。`music-sync-config.sh apply/restore` 就是干这个的，重启用 `restart-xui.sh`（别按包名 `am crash`，可能杀到 `:opencarsvc` 子进程白忙一场）。

## 走过的死路（都是钱和时间换来的）

- **独立歌词通道**：`sendLyricsMessage`/`0x2170166e` 存在，但原厂自己调用 SomeIP 返回 `client (0x0)`，本车没这个功能。
- **InfoCard 加卡片**：`ICM_INFOCARD_ADD(0x21101613)` 属性可写、消息能发出去（SomeipClient 日志有），仪表什么都不显示。cardType=A1 是猜的，没有真实样本，别再枚举了。
- **导航画布放歌词**：660×660 能显示，但和地图交替闪，只能二选一，放弃。
- **整页图片歌词**：音乐消息结构里翻遍了（NewIcmHandler/MusicBean/CarIcmManager），没有宽高/位置/全页字段；`dumpsys display` 里仪表根本不是 Android 可绘制的显示设备。此路不通才转向改仪表卡片本身。

## 时间线

- **10-22~23** 音乐消息通道打通，歌词能在仪表音乐卡滚动；新卡片 InfoCard 尝试失败（上面死路）；从仪表 FTP :2221 只读拉下整套 OTA 固件（`research/icm-package/`，变砖底牌，别拿 `update` 程序去刷——会重写 U-Boot，见 ICM_FINDINGS）。
- **10-28~11-16** v1~v5：从图片卡转向原生文字卡，直接改 card.kzb（克隆节点、改字号宽度），断言式编辑 + 每步哈希校验 + 随时回滚。
- **11-17~20** v6~v18：借导航消息的四条字符串通道凑出四行歌词；后来 v19 上注入库 + card.xml 声明专用通道 `Card.Lyrics.Row1..4`，整条链路首次实车通过。
- **11-21** v21~v23：专辑封面做歌词背景。攒下一堆 Kanzi 渲染实测结论（srt=左上角、Opacity/PNG alpha 全被忽略、277 才是字形对齐……都在 NOTES.md）。压测切歌时仪表整机重启 → 全面回退出厂，boot loop 到去掉注入库才停。真凶没钉死，怀疑 i.MX6 那点 752MB 无 swap 的内存被纹理上传打爆。

## 目录

- `src/` worker（MusicLyrics + LRC 解析）
- `control-app/` 歌词控制 APK
- `patches/` 各版 card.kzb 生成器 + 部署记录（事故复盘在这）
- `research/` 逆向全部家当：仪表固件、反汇编工具、IcmCardDeploy/MeterCmd/MediaSkip 等车上工具
- `start.sh` / `stop.sh` / `music-sync-config.sh` / `restart-xui.sh`
