# 架构说明

## 数据流

```mermaid
flowchart LR
    A["系统播放的声音<br/>（任意播放器 / 游戏）"] -->|"WASAPI Loopback<br/>16 kHz / 单声道"| B["音频队列<br/>100 ms / 块"]
    B --> C["Silero VAD<br/>切句"]
    C -->|"完整句子"| D["SenseVoice-Small<br/>int8 · 纯 CPU"]
    D --> E["识别文本"]
    E --> F{"翻译后端"}
    F -->|"本地"| G["NLLB-200<br/>CTranslate2 int8"]
    F -->|"API"| H["OpenAI 兼容接口"]
    F -->|"off"| I["直接透传"]
    G --> J["译文队列"]
    H --> J
    I --> J
    E --> K["原文队列"]
    J --> L["Tk 悬浮窗<br/>三层渲染"]
    K --> L
    L --> M["屏幕底部<br/>置顶 · 可穿透"]
```

## 线程模型

```
主线程            Tk mainloop，只负责渲染和菜单
  ├─ capture      WASAPI Loopback 持续读音频，写入 audio_q
  ├─ asr          从 audio_q 取块喂 VAD；VAD 判定断句后同步识别
  │                识别结果同时写入原文队列和 trans_q
  └─ trans        从 trans_q 取句子翻译，写入译文队列
```

三条工作线程都是 `daemon=True`，主窗口关闭时随进程退出。

**为什么识别在 asr 线程里同步做而不是再开一个线程？**
因为 VAD 切句本身就是按顺序的，一句没识别完下一句不会来。单线程顺序处理避免了结果乱序，也让「原文先出、译文后补」的时序天然正确。

**预览行**：说话过程中每 0.55 秒对未完成的音频做一次识别，只用于显示，不送翻译。这样长句子不会出现「一直空着」的观感。

## 关键设计选择

### 为什么用 WASAPI Loopback 而不是虚拟声卡

虚拟声卡（VB-Cable 之类）需要用户改系统默认输出、装驱动、处理采样率不匹配，装完还要记得切回去。Loopback 直接读「输出端点的回环」，零安装、零配置，也不影响用户正常听声音。

代价是必须选对输出端点——蓝牙耳机和 HDMI 是两个不同设备。这就是 `--device` 参数存在的原因。

### 为什么用 sherpa-onnx 而不是 whisper

| | sherpa-onnx + SenseVoice | faster-whisper |
|---|---|---|
| 依赖 | 一个 wheel，无 torch | torch 2 GB+ |
| CPU 实时率 | ~70× | ~5–15× |
| 日语识别 | 原生支持 | 可用但弱 |
| 内存 | 800 MB | 2 GB+ |

实时字幕的第一需求是延迟，不是长音频准确率。SenseVoice 在这个场景明显更合适。

### 为什么字幕窗口用 Win32 分层窗口

Tk 的 `-topmost` 会被全屏独占的游戏压下去。用 `WS_EX_LAYERED | WS_EX_TRANSPARENT` 直接改窗口扩展样式，才能做到「盖在游戏上」并且「鼠标点穿」。相关常量在 `potsub.py` 顶部（`GWL_EXSTYLE` 那一组）。

### 为什么中文源不翻译

源语言是中文时，翻译只会得到一模一样的文本，白白增加 0.2 秒延迟和一次模型调用。`translate.py` 的 `guess_source()` 用字符集判断（假名 → 日语，谚文 → 韩语，汉字 → 中文），命中中文直接返回原文。

## 参数调优

| 症状 | 调什么 |
|---|---|
| 字幕出得太慢 | `--no-preview` 关掉预览行（默认已开），或减小 VAD 静音阈值 |
| 一句话被切成好几段 | 增大 `min_silence_duration`（`build_vad` 里，默认 0.30 秒） |
| 识别占用太高 | 减小 `--threads` |
| 长句延迟明显 | 减小 `max_speech_duration`（默认 8 秒强制断句） |
