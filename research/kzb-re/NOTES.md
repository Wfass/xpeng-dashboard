# KZB 载荷逆向笔记(kzb-re)

对象图解码器(kzbtree/probe)的进度记录。所有结论均来自 ECluster(未剥离)反汇编 + card.kzb 实测,标注为 CONFIRMED 的都有代码或字节证据;标注 GUESS 的是待验证假设。

## 反汇编入口(armdis.py 可直接 dump)

| 地址 | 符号 | 作用 |
|---|---|---|
| 0x25cdf0 | KzbMemoryParser::loadMetaclass | 读 u32;0xFFFFFFFF=null;否则 KzbFile::getMetaclass(i) → +0x40 指针数组 |
| 0x25ce44 | loadPropertyType | 读 u32;0xFFFFFFFF → 0;否则 getPropertyValue → +0x34/+0x38 u32 向量(**property id → 枚举 type**) |
| 0x25ce90 | loadString | 读 u32;0xFFFFFFFF=空;否则 getgetString(i) → 字符串字典 |
| 0x25f164 | parseSizedString | 读 u32 len;len=0 → 空串;否则指针+len,游标+=len(**无 null 终止**) |
| 0x25d43c | loadProperties(Object&) | u32 N → N 个 loadPropertyValue;然后 u32 M → M 个动态属性(loadPropertyType+loadVariant) |
| 0x25cfdc | loadPropertyValue | switch(type) 0..13:type 1/2/3/0xc/0xd 等 |
| 0x25d574 | loadVariantValue | switch 0..13 |
| 0x25ed84/ee04/ee7c/eefc | parseColorRGBA / Vector2 / Vector3 / Vector4 | 各 4×u8 / 2,3,4×f32 |
| 0x25ef7c / f038 | parseMatrix3x3 / Matrix4x4 | 9 / 16 f32 |
| 0x25f1b8 | parseSRT2D | **5×f32** = (sx,sy,rot,tx,ty) — v4-v6 变换编辑已实测一致 |
| 0x25f240 | parseSRT3D | 10×f32 |
| 0x3925c4 | PrefabTemplate::loadFromKZB | 委托 loadPrefabNode |
| 0x391d80 | loadPrefabNode(匿名命名空间) | 递归节点加载,见下 |
| 0x25cf08 | loadObject | [meta][name] + 按 metaclass 注册的 loader |

## CONFIRMED

1. **载荷流不要求 4 字节对齐**。v6 生成器实测:propid 269 在 0x47(奇数),270 在 0x6D;ARM 用 memcpy 读非对齐 u32。probe1.py 从 offset 0 按 u32 步进硬解所以全错位。
2. **字符串字典 /$strings** = u32 count + 逐条 NUL 终止串(实测 892 条;0=atlasOffset, 0x220=Card_Music, 0x223=NoneAlbum…)。属性名与节点名共用该字典。
3. **属性字典 /$property_dictionary** = u32 count(328) + 逐条 NUL 终止属性名,**没有类型字段**(逐名消耗 30.7 字节/条,验证过全名逐字节匹配 property-names.json)。
4. **属性 id → PropertyType 枚举**存在 KzbFile 的 u32 向量(+0x34)中,由 /$property_types 经 loadCustomPropertyTypes(0x240c18)构建;该 blob(u32 count=220, 4613 字节)**含变长记录,格式未破**。220 < 328 说明内置类型走编译期注册,字典里只有自定义属性。
5. **属性记录密集排布**:[u32 propId][按 type 的 value],下一条紧跟其后。两条已实测:
   - `…[0x44: u32 0][0x47: u32 269][0x4B: u32 30][30字节串][0x6D: u32 270][0x71: u32 9][9字节串]…` — 类型=sized string(len u32+bytes,无 NUL)。
   - prop 35 ClusterDataSourceFile 值:从 0x1c 起为 `kzb://card/Data Sources/Data source` **NUL 终止内联串(35 字节)**——不同字符串子类型编码不同(带长度 vs NUL 终止)。
6. **对象头 = [u32 name][u32 0xDD][u32 metaclass]**:根节点 `0x0:0(空名), 0x4:0x220(Card_Music), 0x8:0xDD, 0xc:0x11`。0xDD(221)在所有 38 个 Prefab 头中固定出现 → 是格式常量/标签,不是字符串。
7. **0xDD 也出现在节点体内**(0x1d5、0x37e、0x4ee、0x5fa、0x676、0x7e4、0x9e8、0xbbe、0xc6f、0xd35…),其后的 u32 常为节点名字典索引(NoneAlbum/inImage/Image/bar/light/Text/Singer/None/None_1/DataLayer)——即**子对象以同一 [0xDD][name][meta] 形式内联**;子对象前那个 u32(如 0x1d0=0、0x379=?)疑为对象结束/兄弟计数,未定。
8. 子对象头里的 meta 大量为 0x11(17)。文件局部 metaclass 字典 17=Kanzi.DispatchMessageAction,与图像/文本节点不符 → **载荷 metaclass 索引是运行期注册序,不等于文件字典行序**。全局注册表顺序需从 metaclass 构造/init_array 反出,或放弃 metaclass 只用名字+属性推断。
9. **loadPrefabNode 读序**(反汇编逐段):name string → metaclass →(资源字典绑定,若 metaclass≠0)→ loadProperties vector(动态属性)→ 某 u32 列表 → u32 子节点数 + 递归 loadPrefabNode → 布局模型(load)→ u32 额外对象数 + 循环 loadObject → 又一个 u32 循环 → 状态管理器名 string。**子节点数 u32 的位置与 0xDD 标记的相对关系还没钉死**。
10. KZBF 文件级容器(目录、446 项、flags=0 全部未压缩)已由 inspect_kzb.py 验证,不动。

## 进展 2(2026-11-17):/$property_types 记录布局初破

0x240c18 反汇编 + 十六进制对照:记录内联变长名(所以固定步长假设失败)。观察:

```
0x004: [u32 id=0][u32 type][u32 defaultLen=0x20][default bytes...]   ← 前 4 条定长 24B,带 32B 默认值
0x054: ...01 00 00 00 | cd cc cc 3d (=f32 0.1) | 04 00 00 00 | 'Text' | 06 | 0x0B ...
```

即存在 `[u32 len][bytes]` 内联名,疑似 `[u32 id][u8/u32 type][默认值]` 混合。反汇编常量 `add ip, r8, #0x14` 给出部分分支的记录尾长。下一步从 0x240cf8..0x241744 逐段跟循环头即可钉死;钉死后 propId→enum 全表就能建。

PropertyType 枚举 0..13 的解码器(0x25cfdc switch 实测):

| enum | 值编码 |
|---|---|
| 0 | f32(loadPropertyValue 0xc 分支走资源 url 解析,未定) |
| 1/2 | u32,变体 0x25b2a8/0x25b744(bool?) |
| 3 | u32 钳到 0/1 |
| 4/5/6/7 | ColorRGBA / Vector2 / Vector3 / Vector4 |
| 8/9 | Matrix3x3 / Matrix4x4 |
| 0xb | sized string(u32 len+bytes,无 NUL) |
| 0xc | inline string(资源 url 等) |
| 0xd | SRT2D 5×f32(SRT3D 10×f32 走 loadVariantValue) |

## 待办(接续清单)

- [ ] 破 /$property_types 变长记录 → 得全量 propId→type → 才能做通用属性解码器。下一步:从 0x240cf8..0x241744 逐段跟循环头钉死记录头。
- [ ] 钉死子节点列表框架:`[u32 childCount]` 相对 [0xDD][name][meta] 的前后位置(对照 Card_Navigation 6569 字节、多嵌套的载荷测嵌套一致性)。
- [ ] metaclass 运行期注册表序(若第 8 条成立,可从 init_array + metaclass 名字表构造顺序反)。
- [ ] 以上完成后把 kzbtree.py 写成 `kzbtree.py <kzb> <resource>` → 打印全树;再用 v4/v6 全部补丁偏移做交叉断言。
- 现成可用工具:patches/make_text_lyrics_card_v6.py 的"偏移+propid+原值三重断言"策略在语法未破时是安全补丁的正道,继续沿用。

## 已实测的属性类型速查(补丁用)

| prop | 名称 | 编码 |
|---|---|---|
| 20 | Node2D.RenderTransformation | 5×f32 SRT2D |
| 21 | Node.Height | f32 |
| 80 | Node.Width | f32 |
| 78 | TextBlockConcept.FontSize | f32 |
| 274 | TextBlockConcept.ConstrainContentHeight | u32(0/1) |
| 269/270 | DataLayer.Card.Music.String1/2 | u32 len + bytes(无 NUL) |
| 68/73 | ListItem.Texture/Text | u32 len + bytes |
| 35 | Clusterdatasource.ClusterDataSourceFile | NUL 终止内联串 |

## 进展 3(2026-11-17):节点名树扫描 + v6 全量偏移交叉验证通过

kzbtree_lite.py:按 [u32 name][u32 221][u32 meta] 头(允许任意字节对齐)扫描 prefab 载荷,得到 Card_Music 文档序节点表。个别"atlasOffset/atlasSize"条目是数据字节误匹配(它们的 221 恰为前一个对象属性区里的空串字段),不影响区间包含判断。

验证:把 text-lyrics-card-candidate-v6.json 全部 23 处编辑偏移逐一落位到节点区间,结果与语义全对:cover-hidden→NoneAlbum/Album、inImage/InImage;row1 系(Name/String1_Static)字号/换行/高宽;row2 系(Singer/String1_Static);bar 系(bar、bg/light);两处默认串在根动态属性区。v6 静态验证升级到独立方法双确认。

剩余未知:221 在头中是"空串字段"还是固定标签(两者字节等价,暂不影响使用);meta 运行期注册序;/$property_types 记录头;完整属性值解码。车机回线后 v6 直接按原流程上车,无需等语法全破。

## 进展 4(2026-11-17):数据通道架构成型 —— 四行歌词不一定要改二进制

### 决定性发现:DataLayer 的 schema 是 XML 文件,不是编译进二进制的

- `ClusterDataSource::loadXmlFile()`(0x56f8a8)运行时读 **`/app/hmi/bin/xml/card.xml`**,按 XML 建出可写属性表。
- card.xml 里 `<Music><String1 type="string">/<String2>` 等就是通道声明;`updateClusterData` 按名字查表,查不到的键丢弃。
- 另有 adas/charging/common/normalInfo/ota/overlay/warning/telltale 各自的 xml。

### 写侧是 C++ 固定调用,但通道比想象的多

- 全二进制共 60 个 `ModelData::addValue(key,value)` 调用点,已全部提取 key↔函数表(见下)。
- 消息链路:`_HandleOnMusicEvent` → cJSON 解析 → `GetMusicData` → `_SendMusicData` → `KanziCard::refreshMusicString1/2` → addValue → `updateKanzi` → ClusterDataMgr → ClusterDataSource → Kanzi 绑定。
- 每条消息可写多条字符串通道:
  - 音乐消息(0x21701608):`Card.Music.String1`、`Card.Music.String2`
  - 导航消息(0x21701601):**`Card.Navigation.RoadName`、`.Distance`、`.DistanceUnits`、`.Moves`**(refreshNavigationToast 四参)
  - 蓝牙电话(0x21701602):`Overlay.CallerID`、`Overlay.CallTime`
  - 时间同步:`NormalInfo.Time`;传感器故障:`Card.SensorFault.Text.Value`
  - Trip/Tire/Charging 大部分由 DBus 车况信号驱动,CDU 不可控。

### 结论:四行歌词有两条实现路径

- **v7-A(零二进制补丁,推荐)**:卡片 4 个文字框,前 2 个绑 `Music.String1/2`,后 2 个绑 `Navigation.Moves/RoadName`;worker 同时发音乐 JSON + 导航 JSON(两者 CDU 均可写)。风险:导航进行中真导航文本会抢占后两行,且地图卡可能显示歌词(仅在 GuidanceVisible 时可缓解)。待实车验证 0x21701601 是否可写。
- **v7-B(改二进制)**:card.xml 加 String3/4 + ECluster 补丁 addValue 调用。仅当 v7-A 的导航通道不可写时再上。

### KZB 绑定的字节结构(实测)

物体头 = `[u32 name(字符串字典索引)][u32 0xDD(空 tag 字符串索引)][u32 metaclass]` → 0xDD 不是魔数,是**空字符串的字典索引**。
绑定以附加对象形式挂在文字节点后:`[…][0xDD][01][4f=Text][空串][01][02][01][0x150=336][0x10D=269(String1)]…`,静态对照块把 336 换成 0x14E=334 并跟随 `[79][空串]`。四行版若要新增绑定,可克隆"已绑定 String1 的整个节点块"并把 269 改成目标属性 id(180/181),配合 v6 生成器的目录重建(支持长度变化)。

### 消息 JSON 字段(cJSON 解析实测)

- music:`enable/msgtype/music{song,artist,progress,total,startPosition,status}`
- navi:`navi{curRouteName,nextRouteName,segmentRemainDistDisplay,segmentRemainDistUnitDisplay,routeRemainDist…,nextManeuverID/…},maneuver{},lane{},camera{},locInfo{},msgType`

## 进展 5(2026-11-20):绑定加载器语法 + 节点块边界钉死,v14 克隆候选就绪

### loadBindings / loadBinding / loadObject(反汇编实测)

- `loadBindings`(0x2b0d5c)= `[u32 N]` + N × `loadBinding`。
- `loadBinding`(0x2b03b8)记录 = `[targetPropType][u32 a][u32 b][u32 c][N1]{N1×(string,u32,u32)}[N2]{N2×(string,u32)}[N3]{N3×variant}[N4]{N4×(kind + 9×u32)}`。N4 的 kind=0 分支固定读 9 个 u32(0x2b07c8..0x2b0984);kind=1 走另一分支。
- `loadObject`(0x25cf08)= `[metaclass][name]` 然后按 metaclass 调注册 loader。
- `loadPrefabNode` 读序补充:`loadProperties(props, bindings, bool)` → `u32 childCount` + 子节点 → `loadBindings` → `0x238a74`(**不读流**,只是把 props 向量回填)→ `u32 附加对象数` + `loadObject` → 状态管理器名 string。

### Card_Music 节点表(实测,根节点子节点,`Text` 组是 720×720)

`0x4 root(35 children)`、`0x7e8 Text(720×720)`、`0x810 Name`、`0x850 String1_Static(绑 269)`、`0x9ec Singer`、`0xa2c String1_Static(绑 270)`、`0xbc2 None`、`0xc73 None_1`、`0xd39 DataLayer`。`Text/Name/Singer` 的 childCount 实测都是 0 → 文字节点是**扁平的根子节点**,不是嵌套组。单节点块自定界:块尾是状态管理器名(0xDD=空串),下一节点名紧随其后(如 `0x850..0x9ec` = 412 字节,`0x9ec` 即 Singer 名)。

未完全解释:每个已绑定文字块尾部有两段**同形 96 字节记录**,只有源绑定对不同(`[334]='..'`+79 与 `[336]='../../DataLayer'`+269/270);用 loadBinding 逐字段推演时最后一段与"附加对象/状态串"的边界仍差 2 个字,语义待定。**但这不影响块级克隆**:克隆整块(412 字节)字节级自洽。

### v7 崩溃复盘(结论未定)

v7 候选实测:两个克隆块各 412 字节替换 `None`(177B)/`None_1`(198B),slot 4149→4598 字节,与预期完全一致,节点标记扫描也干净 → **容器与块边界不是崩溃原因**。同一版本还首次让 worker 向 `0x21701601` 发送**不完整**导航 JSON(缺 maneuver/lane/camera/locInfo),仪表端导航解析缺字段可能直接踩空。因此 v7 崩溃有两个候选原因:克隆块本身,或导航报文。

### v14(隔离实验,已离线校验,待上车)

`patches/make_text_lyrics_card_v14.py` → `patches/card.text-lyrics.v14.kzb`
(sha256 `a685cf9505aadd1b9e179e7a75457c3ea83958dab538fd43449d28763471cc37`,1253132 字节)

- 在 v13 版式之上,把静态占位 `None` 换成 `String1_Static` 块的克隆:字体 26、高 80、宽 540、位置 (30,545)、constrain=0、绑定仍是**已验证的 Music.String1(269)**、名字沿用 `None`。
- 与模板逐字节比较只有 11 处差异,全部是上述 5 个字段(高/宽/变换/字号/constrain)+ 名字;其它 401 字节与原厂一致;父节点 childCount 未变(同数量替换)。
- 目的:只验证"克隆块能否被 Kanzi 加载并渲染"。若通过,v7 崩溃就指向导航报文,下个版本再把克隆改绑 `Navigation.Distance` 并补全导航 JSON。

### v14 实车结果(2026-11-20):克隆文字块 = 致命,已回滚

- 13:16 激活 v14 → ECluster 进入重启循环(PID 1480→1522→1569→1611→1654→1697→1739→1785,每 ~5 s 一次,每次都伴随 `UNHEALTHY ... kanziMainThread`)。这是 `kanziMainThread` **卡死**(不是段错误):管理线程等不到响应就 STOP,守护进程重启。
- 13:17 回滚 v13 → PID 1158 稳定(CPU 时间持续增长),循环结束。v13 启动时也会有 2~4 条同样的 UNHEALTHY 日志但能存活,说明"日志出现"不等于致命,**PID 反复变化**才是。
- 结论:**把已绑定的文字节点整块克隆并作为兄弟节点插入,即使字节完全自洽(仅 11 处字段差异、父节点子节点数不变),Kanzi 也会在加载阶段卡死**。v7 的崩溃原因就是克隆本身,不是导航报文。
- 推测:每个已绑定文字块尾部那两段 96 字节同形记录是**按名字/键注册的对象**(记录里出现字符串 1='atlasSize'、0='atlasOffset'、2='Card.Card_Music.MusicTexture'),重复注册会撞键 → 加载线程死循环。要安全克隆必须先把这段记录的语义解出来并给克隆体换键(目前在字符串字典里没有现成键)。
- 影响:**原生文字框的"每行独立字号"在不新增数据通道/不改 ECluster 的前提下做不了**。可选路线:①维持 v13(1 大 + 5 小,两种字号);②把歌词下方几行交给封面 Image2D 节点(worker 渲染 1:1 PNG,字号任意);③继续攻 96 字节记录(不确定能否成功)。

### 运维经验:崩溃循环要在回滚前读日志

`/data/Log/log0/main.txt` 在**整机重启**时被清空,但进程级重启(崩溃循环)不清。所以下次上实验版时先让它循环 2~3 次,用 `IcmCardDeploy log-signals` / `log-window` 读当时的日志,再回滚 —— 这样才有机会抓到 Kanzi 自己的报错。v14 这次回滚太快,日志已被重启清掉。

## 进展 6(2026-11-20):整树解析器吃穿全部字节 —— 绑定在「组」节点上

`research/kzb-re/kzbwalk.py`(递归解析器)对 `/Prefabs/Card_Music` **恰好消费 0x1035 = 载荷长度**,不再有"无法解释的 96 字节"。之前误判的原因:把组节点尾部的绑定记录算到了子文字节点头上。

### 修正后的节点语法(全部实测,读非对齐)

```
node      := name(4) tag(4=0xDD) meta(4) props propBindings
             childCount(4) children(node×) bindings objects stateString(4)
props     := count(4) count*( pid(4) value )
propBind  := count(4) count*( pid(4) len(4) bytes(len) )
binding   := target(4) a(4) b(4) c(4)
             n1(4) n1*( path:string(4) propType(4) u32(4) )
             n2(4) n2*( string(4) )
             n3(4) n3*( variant: type(4) + payload )
             n4(4) n4*( kind(4) + kind==0 ? 9*u32 : … )
variant   := type(4)+payload, 尺寸取属性类型表: 0/1/2=4, 3=16, 4=8, 5=12, 6=16, 7=36, 8=64, 9/11=u32 len+bytes, 12=20, 13=40
```

新增实测属性编码:`7`/`76`/`117` = sized string(数据源 URL、状态管理器 URL、音乐纹理名),`22` = f32,`123` = vec2(8B),`212` = sized string(画刷 URL),`32` = sized string(遮罩纹理 URL)。

### Card_Music 真实树(4 个根子节点)

```
Card_Music(root, props: 7=Data Source URL, 117=纹理名, 269=String1 默认, 270=String2 默认, 76=状态管理器)
├─ Image(0xb9)                      kids=4
│  ├─ DefaltCover(0xd1)  meta18      bind115←('../inImage',115)
│  ├─ NoneAlbum(0x1d9)   kids=1      bind115←('../inImage',115)
│  ├─ Album(0x1f1)       meta17      唱片mask + Map Mask 画刷 + Visible=0 + SRT(1,-1,0,235,171) + pb[34]←'pic_music_album_cover_240'
│  └─ Image(0x4f2)       meta18      pb[124]←'card_music_pause'
├─ Text(0x7e8, 720×720)  kids=4
│  ├─ Name(0x810)        kids=1      **bind79 ← ('../../DataLayer', 269)**   ← 绑在组上
│  │  └─ String1_Static(0x850) 字号40 bind79←('..',79) 继承父 Text
│  ├─ Singer(0x9ec)      kids=1      **bind79 ← ('../../DataLayer', 270)**
│  │  └─ String1_Static(0xa2c) 字号29 bind79←('..',79)
│  ├─ None(0xbc2)        静态 Text='随时随地'  无绑定
│  └─ None_1(0xc73)      静态 Text='听我想听的声音' 无绑定
├─ bar(0x5fe)             kids=2(bg, light)  bind115←('../DataLayer',272)
└─ DataLayer(0xd39)       bind117/146←##Template; 269/270/271/272/280 空绑定
```

关键结论:
- **文字行是"组 + 子文字块"两层**:组承担 DataLayer 绑定,子块用 `('..',79)` 继承。所以克隆一行 = 克隆整个组(组+子块),而不是只克隆文字块。v14 只克隆了子块、且放到根下,`..` 指向根 → 解析死循环(Kanzi 卡死)。**这是 v14/v7 崩溃的真正原因。**
- `InImage(0x39a)` 的 `bind34 ← ('##Template',117)` 说明它显示**运行时音乐纹理**;它的 `唱片mask` 是**圆角矩形遮罩**(4 角圆角),可以直接拉宽当"歌词条带",不需要换画刷。
- root 的 117 属性是纹理名字符串,DataLayer 把它推进模板 → InImage 采样。

v15 计划(修正版):克隆整个 `Name` 组(0x810..0x9ec,476B)作为 Text 的第 5 个子节点,组绑定改 336→nav/Distance 等,子块字号/几何各自改;图片条带方案备用。

### v15/v16 实车结果(2026-11-20):按「组」克隆成功,原生多文字框打通

- **v15**(`make_text_lyrics_card_v15.py`):把 `Name` 组(0x810..0x9ec,476B)整块克隆成 Text 组第 5 个子节点,组绑定源 269→270,子块字号 40→32、位置 ty 470→545。实车:PID 稳定、**底部多出一行 32px 独立字号文字**,克隆组正常加载。→ 克隆单位=组,已确认。
- **v16**(`make_text_lyrics_card_v16.py`):再克隆一行,四行级联字号 44/30/26/22,第 3/4 行绑定 `Navigation.Distance(178)`/`Navigation.RoadName(181)`。实车:**四行全部渲染、字号各自生效**,但第 3/4 行显示占位串 "Text" —— 绑定生效、**导航数据未到达**。
- 导航通道排查:`178/181` 属性 id 正确(/$property_dictionary 实测);反汇编 `_HandleOnIcmSendNavMsgChanged(0xd20cc..0xd21e0)` 显示仪表把缓冲当**纯 NUL 结尾 JSON** 解析(无长度前缀),依次调用 6 个子解析器后删除 cJSON。worker 已按此发送(带/不带 4 字节长度前缀都试过),仪表日志里**没有任何 navi 解析痕迹**(连 "no curRouteName!" 都没有)→ 报文很可能在 CDM/ICM 侧就没进到仪表,或属性写入被路由过滤。下一步:故意发坏 JSON 看是否出现 "Fail to parse navi cjson",以区分「没投递」还是「解析了但没写值」。
- 现场已回滚:**仪表 = v13**(已批准版式,SHA f1fe4675…),worker 回滚到 v13 语义(5 行 lookahead)。v16 的 worker 改动存为 `patches/worker-v16-cascade-nav.patch`,等导航通道打通后再应用。

### 自定义卡片能力清单(现在可用的)

1. 全树解析:`research/kzb-re/kzbtree.py`(断言 payload 恰好消费完)。
2. 克隆任意「组」并改绑/改字号/改几何:见 `make_text_lyrics_card_v15.py`(断言属性 id+原值,插入后重新解析校验)。
3. 新增/改文字行、隐藏节点、改画刷/遮罩 URL(同长度或变长度均可,容器重建已验证)。
4. 仪表截图 `./meter-shot.sh`(1920×720,走 /dev/fb0),上车即可目检。

## 进展 7(2026-11-20):导航通道字段映射 + DataLayer 声明 → v17 候选

### 导航报文的真实字段映射(反汇编确认)

`_HandleOnIcmSendNavMsgChanged`(0xd20cc)= malloc(len+1) + memcpy + NUL + **cJSON_Parse(从 byte 0)**;
失败走 `KanziLog::logE("Fail to parse navi cjson")`(错误级,必进 main.txt)。解析成功依次调
`GetNaviData / GetManeuverData / GetLaneData / GetCameraData / GetLocInfoData / GetMsgTypeData`,
六个函数都以 **cJSON 根对象** 为参数:

- `GetNaviData` 在根上取 `"navi"`;取不到就**静默返回**(无日志)。之后所有字段都在 navi 对象内。
- `GetManeuverData` 取根上 `"maneuver"`,`GetLaneData` `"lane"`,`GetCameraData` `"camera"`(及
  `"intervalCamera"`),`GetLocInfoData` `"locInfo"`,`GetMsgTypeData` `"msgType"`。
- 缺字段时:logW(`"no <field>!"`,警告级,必进日志)+ 造默认值 + `cJSON_AddItemToObject` 回填,
  然后继续解析。**所以发一个只有部分字段的 navi 报文,仪表日志一定会出现 "no …!"**
  (v16 当时发的是全字段报文,成功的字段只打 logD 调试级,可能被过滤——"日志无痕迹"不能证明未投递)。
- `GetNaviData` 末尾 `_SendNaviData(栈上结构体)` → `KanziCard::refreshNavigationToast`:

| DataLayer 通道 | 属性 id | JSON 字段 | 备注 |
|---|---|---|---|
| Card.Navigation.Distance | 178 | `navi.segmentRemainDistDisplay` | 原样字符串 |
| Card.Navigation.DistanceUnits | 179 | `navi.segmentRemainDistUnitDisplay` | 0→"米",非 0→"公里"(不是字符串) |
| Card.Navigation.Moves | 180 | 无 | 固定 "进入" |
| Card.Navigation.RoadName | 181 | `navi.nextRouteName` | 原样字符串 |

`refreshNavigationToast` 只在字符串**非空**时 `ModelData::addValue("Card.Navigation.*")`,随后 `updateKanzi`。

### v16 第 3/4 行不显示的根因:DataLayer 缺声明

`Card_Music/DataLayer`(0xd39)的绑定块:

```
bind117 <- ('##Template',117)   bind146 <- ('##Template',146)
bind53  <- []   bind269 <- []   bind270 <- []   bind280 <- []   bind271 <- []   bind272 <- []
```

空 `n1` 的记录是**本地属性 ← 具名数据源通道**的声明,通道名在 n2 字符串里:
`53 → "Card.Music.BarValue"`、`269 → "Card.Music.String1"`、`270 → "Card.Music.String2"`、
`271 → "Card.Music.PlayState"`、`272 → "Card.Music.IsBarShow"`、`280 → "Card.Music.SoundState"`。
`addValue` 只能填**已声明**的本地属性。v16 把克隆组绑到 `../../DataLayer`.178/181,但 DataLayer
没有这两条声明 → 值永远到不了行上,显示的是文字块默认占位。

声明记录 76 字节:`[target u32][0][1][2][n1=0][n2=1][通道名字符串索引][n3=0][n4=1][0][9×u32]`,
其中第 5 个 u32 为 400。字符串字典里已有 `"Card.Navigation.Distance"`(377)、
`"Card.Navigation.RoadName"`(380)(导航卡复用),无需扩字典。

### v17(已生成,结构校验通过,待实车)

`patches/make_text_lyrics_card_v17.py` → `card.text-lyrics.v17.kzb`
(SHA-256 `c419deae0e8166cec0db8c63c882818e6dddf094ff2a32f0f8482d53ab8c0c6d`)。
在 v16 基础上:DataLayer 绑定数 8→10,追加 `178 ← Card.Navigation.Distance`、
`181 ← Card.Navigation.RoadName`(克隆 269 的 76B 记录,只改 target 与通道索引);
克隆行保持不变(3 行 26px/ty=415 绑 178,4 行 22px/height=150/ty=470 绑 181)。
重新解析 prefab 到 EOF(5253 字节),两条声明 n1 为空、n2 为对应通道名。

### 投递验证方法(车回线即做)

1. `research/NavProbe.java`(build/navprobe/nav-probe.jar):走 worker 同款
   `xp_shared_memory.queueMemoryBuffer(0x21701601, raw json)`;模式 `bad`/`bad-prefix`/`min`/`full`。
   注意 `XpVehicleService.setNavigationInfo` 最终走 `CarPropertyService.setProperty`,要求
   **system uid/平台签名**,shell 调用会被拒——探针必须走共享内存。
2. 先发 `bad`(坏 JSON):仪表日志出现 `Fail to parse navi cjson` ⇒ 投递 OK。
   若无,再发 `bad-prefix`(4B 长度前缀)排除传输层前缀假设。
3. 投递 OK 后发 `min`(只带 nextRouteName+segmentRemainDistDisplay),仪表日志应出现一串
   `no isShowExitInfo!/no exitInfo!/…`(logW),证明 GetNaviData 真的跑了。
4. 然后激活 v17 + worker 导航补丁,四行中的 3/4 行应显示歌词。

### v17 实车验证(2026-11-20 17:18-17:20)

- 共享内存 `queueMemoryBuffer(0x21701601, raw json)` **投递成功**:坏 JSON 在仪表日志产生
  `_HandleOnIcmSendNavMsgChanged: Fail to parse navi cjson`(17:16:51);缺字段报文产生
  17:17:04 的一串 `no …!` logW,而我们提供的 `nextRouteName`/`segmentRemainDistDisplay`
  没有告警 → `GetNaviData` 与 `addValue` 都执行了。
- v17 激活(card SHA `c419deae…`,ECluster PID 1148 稳定,根分区 ro)后四行实车显示:
  1 行大字 44px、2 行 30px、3 行 26px(nav Distance)、4 行 22px 多行(nav RoadName),
  歌词随播放推进正常换行。导航卡与歌词卡同时可见。
- worker 的 nav 报文补 `msgType:0` 后,`no msgType!` 1Hz 级警告消失(只需重启 worker,无需重启仪表)。
- 已知副作用(未处理):隐藏封面后,原生播放/暂停图标 `Image(0x4f2)` 会浮在歌词第 2 行附近;
  真实导航进行时,我们写入的 Distance/RoadName 会与导航导引文本抢占同一组通道。

### v18 样式修正(2026-11-20 17:25 实车通过)

v17 截图暴露的三个纯样式问题及修法:

1. **克隆组宽度**:v17 克隆 `Name`(宽 462、tx 由 130 改 30)但没改组宽;文字块 263=2 在组内居中,
   组宽 462 + 文字宽 540 → 文字中心 261,而 1/2 行(组宽 620、文字 540)中心 340,差 79px。
   v18 给克隆组补 `Width=620`。
2. **层级**:v17 的 3/4 行克隆 `Name`(Xpeng-Bold,无 Opacity = 1.0),第 2 行是 `Singer`
   (Xpeng-Medium,prop22=0.6) → 越远的行越亮。v18 改为克隆 `Singer`(组 470B),3/4 行统一
   Medium + 0.6,只靠字号 30→26→22 递减。
3. **原生播放图标**:`Image(0x4f2)`(`card_music_pause`,绑 PlayState)原本在封面位置,封面隐藏后
   浮在歌词上。该节点工厂只有 SRT 属性;v18 在属性袋末尾插入 `[115][0]`(Node.Visible),
   props count +1,重新解析验证。

## 进展 8(2026-11-20):v19 专用歌词通道 + LD_PRELOAD 注入,全链路实车打通

### 架构(取代导航通道借用方案)

- **卡片**:`card.text-lyrics.v19.kzb`(SHA `0e81f705…`)——`/$strings` 追加 `Card.Lyrics.Row1..4`,
  DataLayer 增加四条 76B 声明(178..181),四行(含克隆)全部改绑这四条。音乐/导航文字通道零占用。
- **card.xml 才是属性表的唯一入口**:`ClusterDataSource::loadXmlFile` 按
  `/app/hmi/bin/xml/card.xml` 建可写属性,`addValue` 对未声明键静默丢弃。**首测四行全显示占位
  `Text` 的根因就是 card.xml 没有 `<Lyrics>` 段**——KZB DataLayer 声明只解决"卡片本地属性绑到哪个
  通道名",通道在引擎侧必须存在于 XML。追加(remount-rw → sed 插 `</Card>` 前 → remount-ro),
  备份 `/data/card.xml.orig`,op `cardxml-add-lyrics`/`cardxml-restore`/`cardxml-tail`。
- **注入库**:`inject/liblyrics_inject.c`(ARM32, -nostdlib, 纯 svc;version script 只导出
  clock_gettime/gettimeofday/usleep/nanosleep/write@GLIBC_2.4)。ECluster 的 PLT 对这四个符号各
  1 条 `.rel.plt` 重定位 → LD_PRELOAD 可截。wrapper 脚本 `/app/hmi/bin/ECluster`:
  `LD_PRELOAD=/data/liblyrics_inject.so exec /app/hmi/bin/ECluster.real "$@"`(原文件备份 .real)。
  库内 200ms 轮询 `/tmp/lyrics-live.txt`(`\x1e` 分 4 行),FNV 哈希去重,变化时调
  `ModelData::addValue`(0x5734a0, `addValue(this, const string& key, const char* utf8, int len)`
  ——反汇编确认 r2=指针、r3=长度,见 music handler `mov r2,r4; mov r3,#0` 传参风格)
  + `KanziCard::updateKanzi`(0x0d96a0)。自检链全部走通:library loaded → clock hook active →
  exe ok → lines pushed。
- **worker v19**:`MusicLyrics.lyricsPush()` 复用仪表管理 RPC(:30510, base64+mv 原子写
  /tmp/lyrics-live.txt);同时音乐消息 song/artist 回归真实曲名/歌手(原生音乐卡复用不受歌词影响)。
  `research/LyricsSet.java`(build/probe/lyrics-set.jar)可手动写四行调试。

### 实车结论(18:41-18:43)

- LyricsSet 四行中文全部按字号级联(44/30/26/22 + Medium0.6)正确渲染,4 行多行自动折行。
- worker 上线后《全是爱》实时推进正常;注入 pushed;PID 稳定;根分区 ro。
- **遗留:待机/播放时 ▶ 图标浮在第 2 行旁**。v18/v19 的 `Image` 节点 `Visible=0` 静态值会被
  `MusicStateManager` 状态表覆盖:`/State Managers/MusicStateManager` 里 `Image/Image` 目标带
  Visible 写入(propbind 0x73=LaneTollGate 是状态比较键的假象,真正的 property 目标名才是关键)。
  候选修法:(a) worker 音乐消息 `status` 恒 0(暂停)让状态机停在不显示分支——v18 前播放图标跟
  PlayState 走,暂停纹理其实是 pause 图但 Visible 由状态定;(b) 注入库 PLT GOT 改写,吞
  `Card.Music.PlayState` 的 addValue;(c) 改 MusicStateManager 删 `Image/Image` 那条目标。先 (a) 零风险。

### 工具/OP 清单(本轮新增,均在 IcmCardDeploy)

`inject-maps`/`inject-full`(maps+日志)、`cardxml`/`cardxml-music`/`cardxml-add-lyrics`/
`cardxml-tail`/`cardxml-restore`、`activate-candidate-v19`、`stage-inject(-t)`、
`install-wrapper`/`restore-wrapper`/`wrapper-status`/`rm-inject`;deploy jar 现为
`build/deploy2/icm-card-deploy2.jar`(meter-shot.sh 已切换)。

## 进展 9（2026-11-21，v21-v23 专辑图背景）

- **图片节点几何**：卡片图片按 `Transform(20)` 平移=**左上角**渲染（1:1），追加的 vec2(123) 锚点被忽略；
  播放徽标 `Image/Image` 中心 = 其 srt + (131,370)（v23-c 实测定标）。卡片原点 = 屏幕 (1200,0)。
- **不透明度**：图片节点追加 Opacity(22) 与 PNG alpha 均无效（天空 p50 221/231 不变）；等效做法是
  中控 worker 用 ColorMatrixColorFilter 把专辑 RGB×0.35（p50=77）。
- **字形对齐**：`Node.HorizontalAlignment(263)` 只管文本块摆位；**字形对齐在
  `TextBlockConcept.TextHorizontalAlignment(277)`**，原厂文字块 263=2/277=2（都居中），左对齐要 263=0+277=0。
- **切歌重启**：疑似 5s keepalive 都带 112KB PNG → i.MX6 纹理上传尖峰触发 kanziMainThread 看门狗
  （v23 缓解：缩图 ≤460、仅切歌/每 6 拍发图、lyricsPush 与发图错开 120ms）。未根治，继续观察。
- v23 版式：四行中心 260/342/424/506（等距82）、文本左缘 x=150、块宽 400、每通道一句 LRC。
