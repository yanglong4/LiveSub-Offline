# Changelog

本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [0.1.0] - 2026-11-28

首次公开发布。

### 新增
- WASAPI Loopback 系统音频采集，无需虚拟声卡
- Silero VAD 切句，静音 0.3 秒自动断句
- SenseVoice-Small 多语言识别（中 / 英 / 日 / 韩 / 粤），int8 量化，纯 CPU
- 三层悬浮字幕：上一句译文 / 当前句原文 / 当前句译文
- 鼠标穿透、拖动定位、Ctrl+滚轮缩放、位置记忆
- 翻译后端三选一：本地 NLLB-200、OpenAI 兼容 API、关闭
- 首次运行自动下载识别模型（hf-mirror 国内直连）
- `--test-wav` 离线自测，不开声卡也能验证链路
- PyInstaller 打包脚本，产出免安装 zip

### 已知限制
- 仅支持 Windows（WASAPI + Win32 分层窗口）
- 字幕定位以主屏为基准
- 延迟下限受 VAD 断句影响，约 0.3 秒
