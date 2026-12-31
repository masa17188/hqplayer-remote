# HQP Remote · HQPlayer 手机遥控器

[English](https://github.com/masa17188/hqplayer-remote/blob/main/README.md) · **中文**

非官方的 **HQPlayer 手机遥控器**：切换系统和卷积、按听感选滤波器、调音色、盲听对比、浏览 **Roon** 曲库、关电脑。手机用浏览器打开就行，控制 Windows 电脑上的 **HQPlayer Desktop**；安卓 App 可装可不装。

**[下载](https://github.com/masa17188/hqplayer-remote/releases/latest)** · **[带截图的说明书（PDF）](https://github.com/masa17188/hqplayer-remote/blob/main/docs/HQP-Remote-Manual-v1.3.0-EN-ZH.pdf)**（中文从第 37 页开始）

## 六张海报看懂 1.3.0
点海报可以放大。

<a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-1-zh.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-1-zh.jpg" width="32%" alt="你到底在听什么：音色实验室是怎么做出来的"></a> <a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-2-zh.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-2-zh.jpg" width="32%" alt="胆机、黑胶、开盘机，附公式"></a> <a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-3-zh.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-3-zh.jpg" width="32%" alt="声场与质感、夜间聆听"></a> <a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-4-zh.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-4-zh.jpg" width="32%" alt="专辑诊断与母带修复、削波修复"></a> <a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-5-zh.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-5-zh.jpg" width="32%" alt="五条播放链路：Roon、DLNA、AirPlay、安卓，附格式和延迟"></a> <a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-6-zh.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/1.3.0-6-zh.jpg" width="32%" alt="手机投歌，三种方式：DLNA、AirPlay、安卓手机全部声音"></a>

版本 1.3.1 · 作者 [Marcus17](https://github.com/masa17188)，多伦多 · [MIT 许可](https://github.com/masa17188/hqplayer-remote/blob/main/LICENSE)；部分数据文件有各自的许可，见[致谢和许可](#致谢和许可)

> 非官方软件，与 Signalyst、Roon Labs 及文中提到的其他公司没有关系。名称和商标归各自所有者。

## 能做什么
- **正在播放**：封面、播放控制、进度、音量，还有一条用大白话写的信号链：音源、音色、滤波器、调制器、解码器。处理速度、切趾计数和削波随时可见。
- **HQ固定配置**：保存的配置变成按钮，按系统分组（音箱、耳机……）。配置里有多套卷积或交叉馈送时，可以不重启直接切换。
- **HQ参数设置**：PCM / SDM、输出倍率、听感方案；所有滤波器和调制器都有看得懂的名字、官方手册的评分，以及在**你这台电脑**上实测的速度。
- **音色静态EQ**：15 种音乐和录音类型，每种三档；六个旋钮的"大师曲线"；空间效果、老录音修复、深夜响度。全部不用重启。
- **音色实验室**（1.3 重做）：在 HQPlayer 前面实时加入 VST 效果，Roon 和手机投来的歌都能用。有胆机、开盘机、黑胶、声场与质感、母带修复和夜间聆听。见[下文](#音色实验室vst-动态效果)。
- **手机投歌**：QQ 音乐、B 站等支持 DLNA 的 App，还有 iPhone、iPad、Mac 的 **AirPlay**（1.3 新增）。不需要 Roon。见[下文](#手机投歌dlna-和-airplay)。
- **耳机曲线校准**：开源 OPRA 库里的 6000 多款耳机，也可以导入自己的 EQ。
- **传奇之耳**：借著名人工头的耳朵听音乐，或者坐到德国广播电台的控制室里。
- **盲听对比**：卷积、EQ、滤波器、调制器、PCM 和 DSD 都能做 A/B、盲听和 ABX。断音时间一样、循环同一段，结果按统计概率如实说明。EQ 之间、PCM 和 DSD 之间会对齐响度，卷积之间不会。
- **Roon**（可选）：队列、曲库、搜索、歌单、试音曲、播放记录。
- **定时、场景和电源**：睡眠定时、每周定时、一键场景、睡眠 / 重启 / 关机、节能开关。
- 三种外观（银 Ag 47、科学HIFI、金 Au 79），中英文界面。

## 1.3.1 的变化
只修了两个问题，没有新功能。
- **少数电脑上，Roon 的扩展里找不到 "HQP Remote"**，音色实验室和手机投歌也用不了。日志里会写 `No such file or directory: 'nul'`，原因是 Windows 自带的 NUL 空设备打不开。现在没有它也能正常运行。
- **纯净胆味**：声音本身几乎没有泛音时，加进去的 2 次谐波可能偏少，个别音高还会多出一点杂音。平时听歌几乎听不出差别。

## 1.3.0 的变化
- **音色实验室**取代了模拟味工坊。效果都是自己写的（只有开盘机用的是 CHOW Tape Model 插件），每一档都有按钮，页面会实时显示到底加了什么。1.2 的单端胆、推挽胆、清爽磁带、留声机、早期数码，以及要另外下载的插件都去掉了；用它们存的套餐还能载入，只是不再有那些效果。
- **专辑诊断和母带修复**：放歌时就能看出削波、刺耳、低音过多，还能修复削平的波峰。曲库扫描可以提前把整个文件夹查一遍。
- **安卓手机的全部声音**（YouTube、浏览器、游戏）都能从 HQPlayer 播出来，要装新的安卓 App 1.1.0。
- **AirPlay**：iPhone、iPad 和 Mac 都能投歌。手机投歌现在默认打开；以前关着的，升级后仍然是关的。
- **更快**：采样率相同时，按“下一首”中间不断开；开关效果 2 到 4 秒就能听到。换歌时也不会再冒出上一首的尾巴。
- 进度条会显示整首歌哪里响、哪里轻。下载包现在自带 **ffmpeg**。

## 不用 Roon
Roon 是可选的。不用 Roon 时，音乐可以从手机投过来，也可以用 HQPlayer 自己的播放列表。用 HQPlayer 自己的播放列表时，页面会显示歌名和进度，声音设置都能调，但没有播放和暂停按钮，要在电脑上的 HQPlayer 里操作。队列、曲库、搜索、歌单、试音曲、听歌记录和循环播放一段需要 Roon。

<a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/without-roon-zh.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/without-roon-zh.jpg" width="49%" alt="不用 Roon 也能用：手机投放或 HQPlayer 自己的播放列表，以及不需要 Roon 的全部功能"></a>

## 截图
![HQP Remote：播放界面、切换卷积、Roon 曲库](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/zh/1-play.jpg)

![HQ参数设置：DSD 倍率、听感方案、滤波微调和实测速度](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/zh/2-filters.jpg)

![音色静态EQ 预设、大师曲线和耳机库](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/zh/3-tone.jpg)

![传奇之耳、空间音效、录音修复和聆听方式](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/zh/4-ears.jpg)

![A/B、盲听、ABX 和电脑电源](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/zh/5-compare.jpg)

![音色实验室：胆机、开盘机和黑胶](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/zh/6-tone-lab.jpg)

![专辑诊断、母带修复，以及用 DLNA 或 AirPlay 从手机投歌](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/zh/7-repair.jpg)

## 需要什么
| | |
|---|---|
| 电脑 | Windows 10 或 11（64 位），装有 **HQPlayer Desktop 5 或 6**（在 Windows 11 + 6.3.1 上开发和测试） |
| 手机 | 任何较新的浏览器，和电脑在同一个网络 |
| Roon 功能（可选） | 同一网络里有 Roon 服务器 |
| 手机投歌（可选） | HQPlayer Desktop 6 |
| 音色实验室（可选） | Roon 里打开“Squeezebox Support”，或者用手机投歌；HQPlayer 和 HQP Remote 在同一台电脑上；内存 8 GB 以上 |
| 手机开机（可选） | Releases 里的安卓 App、网络唤醒，电脑用网线连接 |

下载包自带 Python、Node.js 和 ffmpeg，不用另外安装别的。

## 安装
1. 从 [Releases](https://github.com/masa17188/hqplayer-remote/releases/latest) 下载 **HQP-Remote-v1.3.1.zip**，解压到固定位置，比如 `D:\HQP-Remote`。
2. 双击 **install.bat**，Windows 询问时点**是**，这样手机才能连上（只允许家里的网络）。服务会马上启动，以后也随 Windows 启动。
3. **用手机扫描**浏览器里自动打开的二维码，再把页面添加到主屏幕。

![三步装好](https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/screenshots/zh/0-install.jpg)

装好以后，各做一次：
- HQPlayer 里至少要有一套保存的配置：**File → Export settings…**，存到它打开的 `cfgs` 文件夹。
- 用 Roon 的话：在 Roon → **设置 → 扩展** 里启用 "HQP Remote"。
- 在手机上打开 **音色静态EQ**，点 **加上 EQ**，不用先设置 HQPlayer 的 Matrix。它会先备份你的配置，再加入 EQ 并重启 HQPlayer。

如果 Windows 提示“未知发布者”（程序没有购买数字签名）：点**运行**，或**更多信息 → 仍要运行**。想再看二维码，在电脑上打开 `http://127.0.0.1:8765/start`。

**升级**：先双击 uninstall.bat（只是停止程序，你的设置会保留），把新版解压覆盖旧文件夹，再双击 install.bat。1.0.x 时写在 `config.json` 的 `"eq"` 里的预设不再使用，由新的内置预设代替。

完整的安装说明，一页看完（A4，可以打印）：

<a href="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/install-guide-zh.jpg"><img src="https://raw.githubusercontent.com/masa17188/hqplayer-remote/main/docs/posters/install-guide-zh.jpg" width="70%" alt="HQP Remote 安装说明，一页看完：三步安装、HQPlayer 和 Roon 里各做一次的设置、音色实验室、升级"></a>

**用 git 克隆的**：需要自己安装 Python 3.8 或更高版本（[python.org](https://www.python.org/downloads/)）。想用 Roon 功能，还要装 [Node.js](https://nodejs.org)，并在 `roon-ext` 里运行 `npm install`。

## 音色实验室：VST 动态效果
HQPlayer 里的 EQ 和卷积是固定的曲线。音色实验室跟着音乐实时变化。HQPlayer 不能加载 VST 效果，所以实验室在它前面处理：

`Roon → “VST”播放区 → 音色实验室 → HQPlayer（EQ、卷积、升频照常）→ 解码器`

`手机 → HQPlayer Phone → 音色实验室 → HQPlayer → 解码器`

需要的东西都在下载包里。在手机上打开**音色实验室**并启动，然后在 Roon 里做一次：
1. **设置 → 设置（Setup）**：打开 **Enable Squeezebox Support**。
2. **设置 → 音频**：找到 **HQP Remote**，点启用，名字填 **VST**。
3. 播放区换成 **VST**，放一首歌。原来的 HQPlayer 区照常可用，不经过实验室。

只用手机投歌的话，不用做这三步：打开一个效果，[手机投来的歌](#手机投歌dlna-和-airplay)就会自动经过实验室。

| | 做什么 |
|---|---|
| 胆机、开盘机、黑胶 | 给人声或某种乐器补温暖的泛音；真实开盘机的磁带和磁头；唱针和沟槽 |
| 声场与质感 | 瞬态、微动态、人声结像、空气感、低音泛音；**耳机用的模拟人头麦（试验）**，人声可能还有点发虚 |
| 夜间聆听 | 轻的抬高、响的压低，适合小音量 |
| 专辑诊断、母带修复 | 看出削波、刺耳、低音和动态问题；修复削平的波峰，压住刺耳的瞬间和过重的低音 |

- 一开始全部是关的。先开一样，听一听，再开下一样。喜欢的组合可以存成套餐。
- 实时显示加了多少：百分比和频谱都是测出来的，不是装饰。
- **响度匹配**避免“只是更响所以更好听”；**盲听**能告诉你是不是真的听得出来。
- 全部关闭时音乐数据不变，只统一低 3 dB 留余量。
- Roon 给这个播放区最高送 192 kHz 的 PCM，更高的采样率和 DSD 会先由 Roon 转换。想听原生 DSD，请用原来的 HQPlayer 区。
- 改动约 2 到 4 秒后听到。HQPlayer 会把这种音频流缓存在内存里：44.1 kHz 每小时约 1.3 GB，192 kHz 约 5.5 GB，最多约 4.3 GB；空闲内存少时会自动少用。实验室不向网络开放端口，不启动就不运行。

## 手机投歌：DLNA 和 AirPlay
**安卓等支持 DLNA 的 App**（QQ 音乐、B 站等）：在 App 里点投放，选 **HQPlayer Phone**。

**iPhone、iPad、Mac**（AirPlay）：先放一首歌，从屏幕右上角下拉打开控制中心，点音乐卡片上的隔空播放图标，选 **HQPlayer Phone**，等几秒就从音响出声。要停下，再选回“iPhone”。

**安卓手机的全部声音**（YouTube、浏览器、游戏）：从 Releases 安装安卓 App 1.1.0，在 App 首页的**手机投歌**卡片里打开**手机全部声音**。安卓会问是否允许录制：只录其他 App 的声音，不用麦克风。投放时手机自己会静音。
- 先打开它，约 20 秒后再放，延迟最短，1 到 3 秒。看视频时口型还是对不上。
- 规格是 16 bit / 48 kHz。音乐 App 请用上面的投放按钮，播的是原文件，音质更好。
- 需要安卓 10 或更新。作者试过 YouTube、汽水音乐和网易云音乐。Apple Music、YouTube Music、Amazon Music、Deezer 用同样方法录音的 [BubbleUPnP](https://bubblesoftapps.com/bubbleupnp/) 能录，我们自己没试过。个别 App 不允许录音，就没有声音，比如 Spotify。如果一锁屏声音就停，请让屏幕亮着。目前只用一台小米手机测试过。

不管哪种方式，都从 HQPlayer 播出来，EQ、卷积和升频照常生效。

HQPlayer 自己也有 DLNA 接收功能。但有些手机 App 发来的歌曲说明不完整，HQPlayer 就会拒收。以 QQ 音乐为例，我们在 HQPlayer 6.3.1 上查到两个原因，都会报 UPnP 错误 716：歌曲说明漏了 `parentID`，整段作废，MP3 因此放不了；服务器把 FLAC 标成 `audio/x-ogg`，FLAC 也放不了。HQP Remote 按文件内容认出真实格式，补全说明、改对标签，再交给 HQPlayer。

装好后 DLNA 和 AirPlay 都是打开的。想关掉哪一个，在首页的**手机投歌**卡片里关。手机和电脑要在同一个 WiFi（不要用访客网络，先关掉 VPN）。

- **正在播放**会显示投放歌曲的歌名、封面和进度，可以暂停、拖动、从头播放、下一首。
- **音源档案**：点歌名下面那一行。能看到真实格式、FLAC 校验对不对、动态（DR）、响度、真峰值和余量，还有高频像不像有损或升频文件。最后这一项只是参考，不是证明：高质量的 AAC 和高码率的 VBR MP3 认不出来。
- **音质由 App 决定**。我们测试时，QQ 音乐发来的大多是 FLAC，最高 24bit/48kHz；网易云音乐不管在 App 里选什么音质，发来的都是 320k MP3。
- 音色实验室没有打开效果时，FLAC、MP3、WAV 原样转交，不转码。AAC 歌曲和视频会先转成 WAV。
- **AirPlay** 传过来是 16bit / 44.1kHz，途中不再压缩；音乐 App 里请选“无损”。开始、暂停、换歌会慢几秒，看视频时声音对不上画面。接收程序是开源的 Shairport Sync，不是苹果的产品，以后 iOS 更新后有可能用不了。
- **音量**：手机可以调低，调高时最多回到你在页面上设好的大小。Roon 正在放歌时，手机的停止和音量不起作用。
- “下一首”在 QQ 音乐里很快，别的 App 可能要等上一首放完。
- **配合音色实验室**：实验室在运行、又打开了效果时，投来的歌会先经过实验室，再照常进 HQPlayer。歌放到一半也能打开效果，几秒后短暂断一下就接上。整体低 3 dB 留余量。直播节目原样播放，不加效果。
- 手机和 Roon 共用一套效果，谁后开始播放就听谁的。
- 在 HQPlayer Desktop 6.3.1 上，用安卓版 QQ 音乐、B 站、网易云音乐测试过，AirPlay 用 iPhone 测试过。没有在 HQPlayer 5 上测试过。
- DLNA 使用 TCP 18019 和 UDP 1900 端口，AirPlay 使用 UDP 5353 和接收程序自己的端口，都只限家里的网络，安装时一次放行。PIN 码管不到投歌：打开以后，连着你家 WiFi 的人都能投。

## 使用前了解
- **换配置会重启 HQPlayer**（10～20 秒）。HQPlayer 只接受官方客户端发来的"载入配置"命令，所以本程序用的是和 *File → Import settings* 一样的办法。在同一套配置里换滤波器、倍率、EQ 和卷积都不用重启，只会短暂断音。
- 放在 HQPlayer 简单 **Convolution** 窗口里的卷积文件不能和 EQ 一起用。请把它们放到 **Matrix** 里（左到左、右到右）。
- 速度是在你听歌时测的，所以滤波器播放约 20 秒以后才有数字，之前显示"未测"。
- 页面上的操作会真的改动 HQPlayer。音量大幅增加、打断音乐、关电脑之前都会先问你。

## config.json
安装时根据 `config.example.json` 生成。改完后重新运行一次 install.bat。每一项都有合适的默认值；有多套系统时，值得设置一下 `groups`。

| 项 | 说明 |
|---|---|
| `port` | 网页端口（8765） |
| `pin` | 可选的 PIN 码，手机第一次打开时输入 |
| `lan_only` | `true`：只允许内网设备访问 |
| `hqplayer_exe`、`settings_dir` | 留空表示自动查找 |
| `control_port` | HQPlayer 的控制端口（4321） |
| `cast_port` | 手机投歌的端口（18019） |
| `allow_power` | `false`：不显示睡眠、重启、关机 |
| `full_speed` | `false`：不把 HQPlayer 放到快核上 |
| `eq_skip` | 不加 EQ 的矩阵配置名，比如测量用的那套 |
| `eq_headphone` | 带卷积、但其实是接耳机的矩阵配置名 |
| `roon` | `false`：关闭 Roon 部分 |
| `roon_core` | 留空表示自动查找；也可以写地址，如 `"192.168.1.10:9330"` |
| `vst3_folder` | 留空表示用 Windows 默认的 VST3 文件夹 |
| `groups` | 留空表示按名字开头自动分组；也可以自己定，写法见下面的例子 |

```json
"groups": [
  { "prefix": "音箱-", "title": "客厅音箱 · 网络解码器", "kind": "speakers",
    "naa": "192.168.1.50",
    "variants": ["标准", "夜间"],
    "variant_title": "卷积（房间校正）",
    "variant_labels": { "标准": "标准", "夜间": "小音量" },
    "variant_notes":  { "夜间": "低频多约 2 dB" },
    "variant_matrix": { "标准": "房间 标准", "夜间": "房间 夜间" } },
  { "prefix": "耳机-", "title": "耳机 · 桌面解码器", "kind": "headphones",
    "matrix_steps": { "label": "交叉馈送", "steps": [
      { "label": "关", "matrix": "耳机" },
      { "label": "中", "matrix": "耳机 交叉馈送" } ] } }
]
```

- `prefix`：名字以它开头的配置属于这套系统。名字末尾的 ★ 会显示成星级。
- `naa`：网桥的地址，页面会显示它是否在线。
- `variants`：配置名的结尾（如 `音箱-DSD512-夜间`），它们共用一组按钮。
- `variant_matrix`：每个版本对应的 HQPlayer 矩阵配置。当前配置里有它，就能不重启直接换卷积。
- `matrix_steps`：同一种效果的几个档位，每档对应一个矩阵配置，第一档是"关"。

## 安全和隐私
- 只有家里网络的设备能连接。不要把端口映射到外网；别人也用你的 WiFi 时，可以设一个 `pin`。
- 不会上传任何内容。只有两件你主动要求的事会联网：下载耳机库（约 13 MB，来自 GitHub 上的 OPRA 项目），以及"更新滤波器资料"（从本仓库下载一个小文件）。打开手机投歌时，还会按手机 App 发来的地址读取歌曲。
- 添加 EQ 之前，会把 HQPlayer 的设置和配置复制到其设置文件夹里的 `backup-eq-<日期>`。

## 安卓 App（可选）
Releases 里的 `HQPRemote-v1.1.0.apk` 显示同样的页面，并加上网页做不到的事：投放手机的全部声音、给电脑开机（网络唤醒）、下拉菜单里的快捷开关，以及削波、解码器断开、速度不够时的通知。源代码在 `android/`。

## 卸载
双击 **uninstall.bat**，再删除文件夹。要把 EQ 从配置里去掉，请先关闭 HQPlayer，再把 `backup-eq-<日期>` 里的文件复制回去。

## 感谢 Jussi Laako
没有 Jussi Laako（Signalyst）的 [HQPlayer](https://www.signalyst.com)，就没有 HQP Remote。HQPlayer 是一款伟大的软件。本项目独立开发，和 Signalyst 没有关联。

## 致谢和许可
- 程序：MIT，© Marcus17。
- `spatial/`：人工头和控制室的测量数据，来自约克大学（Apache 2.0）、Meta Reality Labs 和柏林工业大学（CC BY 4.0）、科隆工业大学（CC BY-SA 3.0，改动后的文件沿用同一许可）以及 MIT。详见 [spatial/CREDITS.txt](https://github.com/masa17188/hqplayer-remote/blob/main/spatial/CREDITS.txt)。
- 耳机 EQ：[OPRA](https://github.com/opra-project/OPRA)，CC BY-SA 4.0，第一次打开耳机列表时下载。
- `vst/`、`airplay/`：自己写的部分也是 MIT 许可。下载包里带有别人的程序和程序库：CHOW Tape Model 和 pedalboard（GPL-3.0）、numpy（BSD）、FFmpeg（LGPL）、Shairport Sync（MIT 等）、Cygwin（LGPL）、OpenSSL（Apache 2.0）。模拟人头麦用了六个人工头和一间控制室的测量数据（CC BY-SA 3.0 等）。版本、源代码地址和作者见 [vst/THIRD-PARTY.txt](vst/THIRD-PARTY.txt)、[vst/photos/CREDITS.txt](vst/photos/CREDITS.txt)。VST 是 Steinberg Media Technologies GmbH 的商标；AirPlay、iPhone 是 Apple Inc. 的商标。
- `fonts/`：许可见该文件夹（SIL Open Font License）。
- `roon-ext/`：使用 Roon Labs 的 Roon API 组件（Apache 2.0），以及它们依赖的 `ws` 和 `node-uuid`（MIT）。
- 下载包里带有原版的 [Python](https://www.python.org) 3.13.17（PSF 许可）和 [Node.js](https://nodejs.org) 26.13.1（MIT 等许可），许可全文在 `runtime/` 里。
- 滤波器的名称和评分参考 Signalyst 的 HQPlayer 6 手册，用作者自己的话写成。
