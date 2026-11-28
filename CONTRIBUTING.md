# 参与贡献

## 报 Bug

请用 [Bug 报告模板](.github/ISSUE_TEMPLATE/bug_report.md)，并附上：

1. Windows 版本（`winver`）
2. 音频设备名（`python potsub.py --list` 的输出）
3. `livesub.log` 或控制台输出
4. 复现步骤：什么播放器、什么片源、什么语言

没有日志的 bug 很难定位，因为问题通常出在「选了哪个音频端点」上。

## 提功能

先开 issue 说明场景，别直接写大改动。这个项目刻意保持单文件、无框架，加依赖要慎重。

## 代码风格

- 不引入 torch / transformers 这类重依赖，识别走 sherpa-onnx
- 保持「源码直跑」可用，不要只考虑打包场景
- 中文注释，英文标识符
- 新增命令行参数必须写进 `--help` 和 README 的参数表

## 提交 PR

```bash
git checkout -b feat/your-feature
# 改代码
python potsub.py --test-wav test.wav --translate off   # 至少跑通一次
git commit -m "feat: 简述改动"
git push origin feat/your-feature
```

提交前请确认：

- [ ] `python potsub.py --list` 正常
- [ ] `python potsub.py --test-wav test.wav` 能出字幕
- [ ] 没有把模型权重、日志、`.venv` 提交进去
- [ ] README 的参数表已同步

## 许可

提交的代码视为同意以 MIT 许可发布。新增模型请确认其许可证允许再分发，并在 README「模型与许可」表里补一行。
