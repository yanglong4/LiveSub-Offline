# models/

模型权重体积大、授权各自独立，**不进仓库**，由用户本地下载。

## 自动下载（推荐）

首次运行 `potsub.py` 时，程序会自动补齐以下两个文件，走 `hf-mirror.com`，国内可直连，共约 230 MB：

| 文件 | 来源 |
|---|---|
| `silero_vad.onnx` | [sherpa-onnx releases](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx) |
| `sense-voice/model.int8.onnx` | [csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17](https://hf-mirror.com/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17) |
| `sense-voice/tokens.txt` | 同上 |

下载失败时按上表直链手动下，放到对应路径即可，程序检测到文件存在就跳过。

## 本地翻译模型（可选）

`nllb-600m-ct2/` 需要自己转换，官方没有现成的 CTranslate2 版本。

```bash
pip install ctranslate2 sentencepiece "transformers[torch]" huggingface_hub

# 1. 下载原始模型（约 2.4 GB）
huggingface-cli download facebook/nllb-200-distilled-600M --local-dir nllb-src

# 2. 转成 CTranslate2 int8（约 600 MB）
ct2-transformers-converter ^
  --model nllb-src ^
  --output_dir models/nllb-600m-ct2 ^
  --quantization int8 ^
  --force

# 3. 转换后确认有这两个文件
#    models/nllb-600m-ct2/model.bin
#    models/nllb-600m-ct2/sentencepiece.bpe.model
```

> ⚠️ **NLLB-200 是 CC-BY-NC-4.0，禁止商业使用。** 商业场景请用 `--translate api`，或换成 Opus-MT（CC-BY-4.0）/ M2M100（MIT）。

## 目录最终形态

```
models/
├── silero_vad.onnx              # 自动下载
├── sense-voice/
│   ├── model.int8.onnx          # 自动下载
│   └── tokens.txt               # 自动下载
└── nllb-600m-ct2/               # 可选，手动转换
    ├── model.bin
    ├── config.json
    └── sentencepiece.bpe.model
```

## 授权一览

| 模型 | 许可 | 商用 |
|---|---|---|
| Silero VAD | MIT | ✅ |
| SenseVoice-Small | Apache-2.0 | ✅ |
| NLLB-200-distilled-600M | CC-BY-NC-4.0 | ❌ |
