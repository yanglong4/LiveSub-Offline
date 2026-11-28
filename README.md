# LiveSub-Offline

> **纯 CPU、全离线的实时字幕。** 抓取系统正在播放的声音，自动识别 中 / 英 / 日 / 韩 / 粤，翻译成中文，以三层悬浮字幕盖在任意窗口之上。

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-lightgrey)
![License](https://img.shields.io/badge/License-MIT-green)
![Offline](https://img.shields.io/badge/Network-Not%20Required-success)
![GPU](https://img.shields.io/badge/GPU-Not%20Required-success)

---

## 它解决什么问题

想看没有字幕的日语访谈、外语游戏剧情、海外直播，但你：

- 不想开会员、不想等字幕组
- 用的播放器没有在线字幕源
- 试过浏览器字幕插件，但它只对网页视频生效，抓不到播放器 / 游戏的声音
- 试过 Whisper 类工具，但需要虚拟声卡、需要显卡、延迟三五秒，字幕永远慢半拍

LiveSub-Offline 走的是另一条路：**直接截获系统输出音频**（WASAPI Loopback），本地识别、本地翻译、本地渲染。不装虚拟声卡，不联网，不上传任何音频。

## 特性

- **全离线**：识别与翻译都在本机完成，断网可用，音频不出本地
- **纯 CPU**：不需要显卡，9800X3D 上识别速度约为实时的 70 倍
- **低延迟**：端到端 0.8–2 秒（含切句、识别、翻译、渲染）
- **五种语言自动判别**：中 / 英 / 日 / 韩 / 粤，无需手动切换
- **三层字幕**：上一句译文（暗）、当前句原文（小字，可关）、当前句译文（大字）
- **透明悬浮窗**：置顶、可拖动、可穿透鼠标，不挡操作
- **零配置启动**：首次运行自动下载模型（约 230 MB，走国内镜像）

## 效果

```
┌──────────────────────────────────────────────────┐
│  前の話はもう終わったの？                        │  ← 原文（中灰小字，可关）
│  之前那件事已经结束了吗？                        │  ← 当前句译文（白色大字）
│  そう、全部終わったよ                            │  ← 上一句（最暗）
└──────────────────────────────────────────────────┘
```

> 建议在 README 顶部放一张实际截图：`docs/screenshot.png`（截一张播放器 + 字幕条的图）

## 快速开始

### 方式一：下载即用（推荐）

1. 到 [Releases](../../releases) 下载 `LiveSub-Offline-win64.zip`
2. 解压到任意目录（**不要放 C:\Program Files**，模型要写同级目录）
3. 双击 `LiveSub.exe`
4. 首次启动会自动下载识别模型，约 230 MB，等进度走完

翻译默认走本地 NLLB 模型。如果你没有下载本地模型，程序会自动降级为「只识别不翻译」，此时请改用 API 后端（见下文）。

### 方式二：从源码运行

需要 Python 3.10+（推荐 3.12）。

```bash
git clone https://github.com/yanglong4/LiveSub-Offline.git
cd LiveSub-Offline

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-full.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

python potsub.py
```

只想先看看识别效果、不要翻译：

```bash
pip install -r requirements.txt
python potsub.py --translate off
```

### 方式三：用现成脚本（Windows）

- `安装环境.bat`：自动建虚拟环境并装依赖
- `启动字幕.bat`：无控制台窗口启动
- `调试启动.bat`：带控制台启动，方便看日志

## 使用

启动后字幕条默认出现在屏幕底部居中，直接播视频 / 开游戏即可。

### 快捷键

| 操作 | 效果 |
|---|---|
| 左键拖动 | 移动字幕位置（会自动记住） |
| `Ctrl` + 滚轮 | 缩放字号 |
| 右键 | 菜单：穿透 / 字号 / 保存 / 退出 |
| `Esc` | 退出（窗口有焦点时） |

### 常用参数

```bash
python potsub.py --list                  # 列出所有音频设备
python potsub.py --device 扬声器          # 指定输出设备（名称模糊匹配）
python potsub.py --language ja            # 固定源语言为日语，跳过自动判别
python potsub.py --translate api          # 强制走 API 翻译
python potsub.py --hide-src               # 只显示译文，不显示原文
python potsub.py --font-size 30 --bottom 60   # 字号 30，距底部 60 像素
python potsub.py --test-wav test.wav      # 用音频文件自测，不抓声卡
```

完整参数：

| 参数 | 默认值 | 说明 |
|---|---|---|
| `--list` | — | 列出可用音频设备 |
| `--device` | 系统默认 | 输出设备名称片段，支持模糊匹配 |
| `--language` | `auto` | `auto` / `zh` / `en` / `ja` / `ko` / `yue` |
| `--translate` | `auto` | `auto` / `local` / `api` / `off` |
| `--model-dir` | `./models` | 模型目录 |
| `--threads` | CPU 核数一半 | 识别线程数 |
| `--font` | `Microsoft YaHei UI` | 字体 |
| `--font-size` | `26` | 字号 |
| `--alpha` | `0.95` | 字幕背景不透明度 |
| `--bottom` | `96` | 距屏幕底部像素 |
| `--width-ratio` | `0.74` | 字幕条宽度占屏比 |
| `--lines` | `2` | 保留几行历史（含当前行） |
| `--no-preview` | 关闭 | 关闭「边说边出字」的预览行 |
| `--hide-src` | 关闭 | 只显示译文 |
| `--config` | `./config.json` | 配置文件路径 |
| `--test-wav` | — | 用 wav 文件代替声卡输入 |
| `--auto-exit` | `0` | N 秒后自动退出（自测用） |

### 指定音频设备

抓的是「正在播放的声音」，所以必须选对输出端点。用蓝牙耳机 / HDMI 显示器音箱时尤其重要：

```bash
python potsub.py --list
python potsub.py --device "HyperX"
```

## 翻译后端

程序支持三种模式，通过 `config.json` 或 `--translate` 指定。

### 本地（默认，离线）

NLLB-200-distilled-600M，CTranslate2 int8 量化，纯 CPU，约 600 MB 内存。

需要手动下载模型到 `models/nllb-600m-ct2/`（含 `model.bin`、`sentencepiece.bpe.model` 等）：

```bash
pip install huggingface_hub
huggingface-cli download facebook/nllb-200-distilled-600M --local-dir nllb-src
# 再用 ct2-transformers-converter 转成 CTranslate2 格式，放到 models/nllb-600m-ct2/
```

> 已在 `models/README.md` 写了完整步骤。

### API（更准，需 key）

任意 OpenAI 兼容接口都行：DeepSeek、豆包、Kimi、智谱、硅基流动、本地 Ollama。

`config.json`：

```json
{
  "backend": "auto",
  "local_model_dir": "models/nllb-600m-ct2",
  "api": {
    "base_url": "https://api.deepseek.com/v1",
    "api_key": "sk-xxxxxxxx",
    "model": "deepseek-chat"
  }
}
```

`auto` 的规则：有 `api_key` 走 API，没有就走本地模型；本地模型也不存在就只识别不翻译。

> **商用场景请用 API 后端**，原因见下一节。

## 性能

测试环境：AMD Ryzen 7 9800X3D，32 GB，纯 CPU，无显卡加速。

| 环节 | 表现 |
|---|---|
| VAD 切句 | 实时，延迟 < 100 ms |
| SenseVoice 识别 | 约 70 倍实时 |
| NLLB 翻译 | 约 0.2 秒 / 句 |
| 端到端 | **0.8–2 秒** |
| 内存占用 | 识别约 800 MB，加翻译约 1.5 GB |

延迟主要来自「等一句话说完」——VAD 判定静音 0.3 秒后才切句送识别。想更快可以把 `--no-preview` 关掉（默认开），预览行会在说话过程中先出字。

## 与同类方案对比

| 方案 | 全离线 | 外语→中文翻译 | 抓播放器/游戏音频 | 需要 GPU | 典型延迟 |
|---|---|---|---|---|---|
| **LiveSub-Offline** | ✅ | ✅ 本地或 API | ✅ WASAPI Loopback | ❌ | 0.8–2 s |
| Windows 11 实时字幕 | ⚠️ 需下语言包 | ❌ 只转写不翻译 | ⚠️ 视播放器而定 | ❌ | 1–3 s |
| 浏览器字幕插件 | ❌ | ✅ | ❌ 仅浏览器内视频 | ❌ | 1–2 s |
| Whisper 类工具 | ✅ | ⚠️ 需另配翻译 | ⚠️ 常需虚拟声卡 | 建议有 | 3–8 s |
| 商业实时翻译软件 | ❌ | ✅ | ✅ | ❌ | 1–2 s |

## 模型与许可

**代码**：MIT，随便用。

**模型**（各自独立授权，请按需确认）：

| 模型 | 用途 | 许可 | 商用 |
|---|---|---|---|
| Silero VAD | 语音活动检测 | MIT | ✅ |
| SenseVoice-Small | 语音识别 | Apache-2.0 | ✅ |
| sherpa-onnx | 推理框架 | Apache-2.0 | ✅ |
| **NLLB-200-distilled-600M** | 本地翻译 | **CC-BY-NC-4.0** | ❌ **禁止商用** |

也就是说：**用本地 NLLB 后端做商业用途是违规的**。三种处理方式：

1. 改用 API 后端（`--translate api`），翻译由服务商提供，不涉及 NLLB 许可
2. 换成宽松许可的翻译模型（Opus-MT 是 CC-BY-4.0，M2M100 是 MIT），改 `translate.py` 里的后端即可
3. 只做识别不翻译（`--translate off`），完全规避

本仓库不分发任何模型权重，全部由用户本地下载。

## 目录结构

```
LiveSub-Offline/
├── potsub.py                  # 主程序：音频采集、识别、字幕渲染
├── translate.py               # 翻译后端：NLLB / OpenAI 兼容 API / 关闭
├── config.example.json        # 配置模板
├── requirements.txt           # 核心依赖
├── requirements-full.txt      # 含本地翻译依赖
├── requirements-build.txt     # 打包 exe 依赖
├── build_exe.ps1              # PyInstaller 打包脚本
├── models/                    # 模型目录（不进仓库）
│   ├── silero_vad.onnx
│   ├── sense-voice/
│   └── nllb-600m-ct2/
├── docs/
│   ├── ARCHITECTURE.md        # 数据流与线程模型
│   └── screenshot.png
└── .github/ISSUE_TEMPLATE/
```

## 常见问题

**字幕不出来**
先确认视频确实有声音、系统没静音；再用 `--list` 看设备名，用 `--device` 指定正确的输出端点（蓝牙耳机常被判成另一个设备）。

**有声音但识别是空的**
音量太小会触发 VAD 门槛。程序内置了温和的自动增益，但如果原始音量低于 -50 dB 仍然抓不到。调高系统音量即可。

**中文视频出现两行一样的字**
这是设计如此：源语言本来就是中文时不重复翻译，只显示一行。原文那行可以用 `--hide-src` 关掉。

**字幕挡住画面 / 点不到下面的按钮**
右键菜单里打开「鼠标穿透」，字幕就不再接收点击，完全不影响操作。

**模型下载失败**
`hf-mirror.com` 偶尔抽风。按 `models/README.md` 里的直链手动下载，放到对应路径即可，程序检测到文件存在会跳过下载。

**能跑在 macOS / Linux 上吗**
不能。音频采集用的是 Windows WASAPI Loopback，字幕窗口用了 Win32 分层窗口 API。移植需要换掉这两层。

## Roadmap

- [ ] 字幕导出 SRT / TXT
- [ ] 麦克风输入模式（线上会议、直播）
- [ ] GitHub Actions 自动打包 Release
- [ ] 多显示器与副屏定位
- [ ] 术语表：专有名词固定译法
- [ ] Opus-MT 后端，彻底规避 NLLB 非商用限制
- [ ] 多语言界面

## 参与

见 [CONTRIBUTING.md](CONTRIBUTING.md)。报 bug 请附上系统版本、音频设备名和 `livesub.log`。

## 许可证

[MIT](LICENSE) © 2026 LiveSub-Offline contributors

模型授权独立于代码授权，详见上文「模型与许可」。

## 致谢

- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) —— 离线推理框架
- [SenseVoice](https://github.com/FunAudioLLM/SenseVoice) —— 多语言语音识别
- [Silero VAD](https://github.com/snakers4/silero-vad) —— 语音活动检测
- [NLLB-200](https://huggingface.co/facebook/nllb-200-distilled-600M) —— 多语言翻译
- [soundcard](https://github.com/bastibe/SoundCard) —— WASAPI Loopback 采集
