# 从下载到第一条 MP4

只要分镜和生图提示词时，直接读 [创作模板](prompts.md)。合成在本机完成，无需平台密钥。首次安装依赖需要联网。

## 第一次运行

[下载项目](https://github.com/lawapa781-cloud/cadillac-one-to-a-thousand/archive/refs/heads/main.zip) 并解压到可写目录。进入能同时看到 `prepare.py`、`film.py` 和 `requirements.txt` 的文件夹。已有合适环境的助手可先用当前 Python 运行 `prepare.py --check`，通过就复用同一解释器。

**Windows**　在资源管理器地址栏输入 `powershell` 回车。若只有 `python` 命令，把前两行的 `py` 换为 `python`。

```powershell
py --version
py prepare.py
.\.venv\Scripts\python.exe film.py --demo
```

**Mac 或 Linux**　打开终端。输入 `cd` 和一个空格，把解压后的项目文件夹拖入终端，按回车。

```bash
python3 --version
python3 prepare.py
.venv/bin/python film.py --demo
```

没有 Python 时可从 [Python 官网](https://www.python.org/downloads/) 安装 64 位版本，建议 3.11 或 3.12。若使用电脑助手，先说明准备装什么、装在哪里，在授权范围内执行。

`prepare.py` 创建独立的 `.venv`，用 pip 安装 [四个依赖](../requirements.txt)。Pillow 读图和排字，NumPy 计算亮度和坐标，OpenCV 处理轮廓、视频和画面，imageio-ffmpeg 负责视频编码和复核。默认安装只接受二进制包。自检会生成临时视频，看到「已写入并读回 12 帧 MP4」说明通过。

`--demo` 使用 [原片分镜](storyboard.jpg) 的缩略图，请保留这张图的原始尺寸。看到「复核通过，300 帧」后，打开 `projects/demo/output/` 最新文件夹中的 `preview.mp4`。这是 20 秒低清无声演示，近景为静帧。用下面的步骤换高清素材。

## 换成自己的照片

先建一个新目录。以下命令里的 `journey` 可换成你自己的项目名。已经建好就跳过这一行。

| 操作 | Windows PowerShell | Mac 或 Linux |
|---|---|---|
| 建空项目 | `.\.venv\Scripts\python.exe film.py --init projects/journey` | `.venv/bin/python film.py --init projects/journey` |
| 看八帧 | `.\.venv\Scripts\python.exe film.py --project projects/journey --stills` | `.venv/bin/python film.py --project projects/journey --stills` |
| 看完整预演 | `.\.venv\Scripts\python.exe film.py --project projects/journey` | `.venv/bin/python film.py --project projects/journey` |
| 正式导出 | `.\.venv\Scripts\python.exe film.py --project projects/journey --full` | `.venv/bin/python film.py --project projects/journey --full` |

**最少只需把照片放进 `photos`，或把拼图放进 `sheets`。** 一张图也能验证流程，实用起点是几十张不同构图的图片。想换成自己的标志，再放入一张 `logo.png`。

```text
projects/journey/
├── config.json        新建时生成，可改字幕、镜像、时间和音量
├── photos/            单张照片，支持子目录
├── sheets/            4×4 拼图，每张拆成 16 格
├── focus/             可选，01.jpg 至 09.jpg
├── clips/             可选，01.mp4 至 09.mp4
├── logo.png           可选，透明底彩色图案
├── ambience.wav       可选，也可用 .m4a 或 .mp3
└── output/            运行时自动创建，每次新建带时间的文件夹
```

- **照片**　支持 JPG、PNG 和 WebP，按 3∶2 居中裁切。拼图选择一张横版、四行四列、无边距的成品。脚本在内存中分割，不会写回原图。同一组拼图和切好的单图只放一份。
- **近景**　`focus/01.jpg` 是开场，建议用宽度大于 1920 的原图。人物放在中央。其余八张按 [九格表](cadillac.md#九格的位置) 编号。没有主图时退回第一张可用照片。每个编号只保留一个文件。
- **动态**　同编号 MP4 在该格亮起时播放，首格从 0 秒开始。用恒定帧率 H.264，建议 5 秒左右，最多取前 6 秒。片段结束即停在末帧，远景渐回底图。若没有对应的近景照片，使用视频首帧作底。不会直接混入九段视频的音轨。
- **轮廓**　省略 `logo.png` 时使用案例盾形、内部光路和白色照片外框。换图后按透明度取轮廓，保留镂空、分离部件和原图比例，按标志颜色选照片。自定义图案会淡出示例内线，仅描实际边界。纯白底 JPEG 改扩展名无效。图案要有透明区和实心区，优先用粗线条、大色块，避免小字。
- **声音**　只读取项目根目录里的 `ambience.wav`、`ambience.m4a` 或 `ambience.mp3`，按此顺序取第一份。使用自己有权使用的录音。结尾淡出，短音频补静音，长音频截到 20 秒。没提供时输出无声 MP4。

## 配置示例

`config.json` 是 UTF-8 纯文本。以下示例可以整段替换，未列出的配置沿用脚本默认值。示例字幕为原创练习文案。

```json
{
  "title": "OUR FIRST MORNING",
  "subtitle": "一起出发的清晨",
  "seed": 47,
  "mirror": true,
  "no_mirror": ["photos/team.jpg", "sheets/B01.png#07"],
  "exclude": ["sheets/R02.png#11"],
  "margin": 3,
  "hero_event": 4.12,
  "gain": 0.22,
  "font": ""
}
```

| 字段 | 如何用 |
|---|---|
| `title`、`subtitle` | 英文在上，中文在下。默认都为空，不需要哪一行就留空。用已确认的文案。 |
| `seed` | 固定非负整数。相同素材、配置和环境下可重复排布。换数字试另一种组合。 |
| `mirror` | 默认关闭。打开后复用照片时交替水平镜像。近景和视频保持原方向。 |
| `no_mirror`、`exclude` | 前者禁翻，后者从照片墙候选中排除。含字、号码、仪表或特定方向的照片建议禁翻。使用 `layout.json` 中的相对路径，Windows 也用正斜杠。拼图从左上到右下编号 01–16。另行指定的近景请直接替换。 |
| `margin` | 拼图每边留出的安全像素，默认 3。发现串边时可略增。遇到错行或多出一列的拼图，请换图或手动切好后只放进 `photos/`。 |
| `hero_event` | 开场源视频里的关键动作秒数，取值大于 0 且不超过 6。比如脚在素材第 4.625 秒离台，填 4.625，脚本就把该时刻对齐成片第 4.12 秒。静态开场无需设置。 |
| `gain` | 环境声振幅倍率，0 到 1。默认 0.22，原录音很轻时建议试听后上调。 |
| `font` | 默认为空，自动尝试系统字体。若缺字，填项目内能显示两种文字的字体文件相对路径，如 `fonts/myfont.ttf`。字体自行准备。 |

## 怎样验收

1. `--stills` 输出 `storyboard.jpg` 和 `final.png`。确认近景人物、远景形状、标题位置。`seams.json` 保存接缝坐标，`review` 为真时在 `review/` 有对应的 16 格检查图。`layout.json` 记录底图及外框用图，近景按编号覆盖相应位置。
2. 预演为 768×432、15 fps，正式成片为 1920×1080、60 fps。两者均为 20 秒 H.264 MP4。可加 `--fps 30` 等选项。程序会读回视频验证画幅、帧率和总帧数。播放时再检查人物、闪帧、字幕和环境音。
3. 正式片为 `film.mp4`。保留素材、`config.json` 与运行命令便于重做。`settings.json` 保存本次实际配置。每次输出单独存放，无需清理旧版再试。

## 卡住时

| 现象 | 先试这一件事 |
|---|---|
| 找不到脚本 | 回到能看到 `film.py` 的解压目录，重新打开终端。 |
| 依赖装不上 | 查看 Python 版本和最后一行错误。若当前系统没有相应二进制包，换兼容的 64 位 Python 新建环境。 |
| 自检通过却说模块缺失 | 使用自检末尾打印的 Python 路径。 |
| 字是方块 | 指定支持该文字的本地字体，先重跑 `--stills`。 |
| 片尾完全不显色 | 脚本按原图选色。先检查透明度，再补相近颜色的照片。 |
| 切缝警告 | 先打开对应的 `review/` 检查图。提示代表模型信心偏低，需查看是否确实串边。 |
| 只有手机或聊天窗口 | 先拿分镜、提示词和素材命名表，再把项目交给能运行本地命令的助手。 |

[回到工作流](../README.md)
