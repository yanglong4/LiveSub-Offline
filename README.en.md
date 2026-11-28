# LiveSub-Offline

> **Real-time subtitles with zero cloud and zero GPU.** Captures whatever your PC is playing, recognizes Chinese / English / Japanese / Korean / Cantonese, translates to Chinese, and renders it as a floating overlay on top of any window.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-lightgrey)
![License](https://img.shields.io/badge/License-MIT-green)
![Offline](https://img.shields.io/badge/Network-Not%20Required-success)

[中文说明](README.md)

---

## Demo

![LiveSub-Offline realtime subtitle demo](docs/demo.gif)

---

## Why

Watching an unsubtitled Japanese stream, playing a foreign-language game, or sitting in a cross-border meeting? Existing options all fall short:

- Subtitle plugins only work inside the browser tab — they can't hear your player or your game
- Whisper-based tools need a virtual audio cable, a GPU, and 3–8 seconds of latency
- Cloud services upload your audio and require a stable connection

LiveSub-Offline takes a different path: capture the system audio directly via **WASAPI Loopback**, recognize locally, translate locally, render locally. No virtual cable. No network. No audio leaves your machine.

## Features

- **Fully offline** — recognition and translation both run on-device
- **CPU only** — no GPU required; ~70× realtime ASR on a Ryzen 7 9800X3D
- **Low latency** — 0.8–2 s end-to-end
- **Auto language detection** — zh / en / ja / ko / yue
- **Three-layer subtitle** — previous translation (dim), current source (small, optional), current translation (large)
- **Click-through overlay** — always-on-top, draggable, transparent to mouse
- **Zero setup** — models download automatically on first run

## Quick start

### Prebuilt

1. Download `LiveSub-Offline-win64.zip` from [Releases](../../releases)
2. Extract anywhere **except** `C:\Program Files` (the app writes models next to itself)
3. Run `LiveSub.exe`; the ASR model (~230 MB) downloads on first launch

### From source

```bash
git clone https://github.com/yanglong4/LiveSub-Offline.git
cd LiveSub-Offline

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-full.txt

python potsub.py
```

Recognition only, no translation:

```bash
pip install -r requirements.txt
python potsub.py --translate off
```

## Usage

| Action | Effect |
|---|---|
| Left-drag | Move the overlay (position is remembered) |
| `Ctrl` + wheel | Resize font |
| Right-click | Menu: click-through / font size / save / quit |
| `Esc` | Quit |

Common flags:

```bash
python potsub.py --list                 # list audio devices
python potsub.py --device "HyperX"      # pick output device by name fragment
python potsub.py --language ja          # pin source language
python potsub.py --translate api        # force API translation backend
python potsub.py --hide-src             # translation only
python potsub.py --font-size 30 --bottom 60
python potsub.py --test-wav test.wav    # offline self-test on a wav file
```

Run `python potsub.py --help` for the full list.

## Translation backends

| Mode | Model | Offline | Notes |
|---|---|---|---|
| `local` | NLLB-200-distilled-600M (CTranslate2 int8) | ✅ | **CC-BY-NC-4.0, non-commercial only** |
| `api` | Any OpenAI-compatible endpoint | ❌ | DeepSeek / Doubao / Kimi / Ollama, etc. |
| `off` | — | ✅ | Recognition only |

`config.json`:

```json
{
  "backend": "auto",
  "local_model_dir": "models/nllb-600m-ct2",
  "api": {
    "base_url": "https://api.deepseek.com/v1",
    "api_key": "",
    "model": "deepseek-chat"
  }
}
```

`auto` means: use the API if a key is present, otherwise fall back to the local model, otherwise recognition only.

## Models & licensing

Code is **MIT**. Models carry their own licenses:

| Model | Purpose | License | Commercial use |
|---|---|---|---|
| Silero VAD | Voice activity detection | MIT | ✅ |
| SenseVoice-Small | Speech recognition | Apache-2.0 | ✅ |
| sherpa-onnx | Inference runtime | Apache-2.0 | ✅ |
| NLLB-200-distilled-600M | Local translation | **CC-BY-NC-4.0** | ❌ |

**Using the local NLLB backend commercially violates its license.** Use the API backend, swap in a permissive model (Opus-MT is CC-BY-4.0, M2M100 is MIT), or disable translation.

No model weights are distributed in this repository — they are downloaded by the user.

## Limitations

- Windows only (WASAPI + Win32 layered windows)
- Overlay position is single-display aware
- Latency is bounded by VAD sentence segmentation (~0.3 s of silence)

## License

[MIT](LICENSE) © 2026 LiveSub-Offline contributors

## Credits

- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)
- [SenseVoice](https://github.com/FunAudioLLM/SenseVoice)
- [Silero VAD](https://github.com/snakers4/silero-vad)
- [NLLB-200](https://huggingface.co/facebook/nllb-200-distilled-600M)
- [soundcard](https://github.com/bastibe/SoundCard)
