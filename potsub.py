# -*- coding: utf-8 -*-
"""
potsub.py — PotPlayer / 任意播放器 实时中文字幕

原理：WASAPI Loopback 截获系统正在播放的音频 -> Silero VAD 切句
      -> SenseVoice-Small 识别 -> 置顶悬浮窗显示
      全程离线，不联网、不需要代理、不需要虚拟声卡、不用 GPU。

用法：
    python potsub.py                  # 抓默认输出设备
    python potsub.py --list           # 列出所有设备
    python potsub.py --device 扬声器   # 指定设备（名称模糊匹配）
    python potsub.py --language zh    # 固定中文，不自动检测
    python potsub.py --test-wav models/zh.wav   # 用音频文件自测，不抓声卡

快捷键：
    左键拖动    移动位置
    Ctrl+滚轮   字号缩放
    右键        菜单（穿透 / 字号 / 保存 / 退出）
    Esc         退出（窗口有焦点时）
"""
import argparse
import ctypes
import json
import os
import queue
import re
import sys
import threading
import urllib.request
import time
from datetime import datetime

import numpy as np

# 程序根目录：源码运行时是脚本所在目录；PyInstaller 打包后是 exe 所在目录
if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

# pythonw.exe 双击启动时 stdout 为 None，print 会直接崩，先兜到日志文件
if sys.stdout is None or sys.stderr is None:
    _log = open(os.path.join(APP_DIR, "livesub.log"),
                "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log

import sherpa_onnx
import soundcard as sc
import tkinter as tk
import tkinter.font as tkfont

import translate as trans_mod

SR = 16000
BLOCK = 1600            # 0.1 s
PREVIEW_EVERY = 0.55    # 预览行刷新间隔（秒）
PREVIEW_MIN = 0.55      # 累积超过这么久才做预览识别

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000

HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

_u32 = ctypes.windll.user32

# ---------------------------------------------------------------- 共享状态


class Shared:
    def __init__(self):
        self.lock = threading.Lock()
        self.history = []        # [{"src":原文, "dst":译文 or None, "ts":时间}]
        self.preview = ""
        self.status = ""
        self.speaker = ""
        self.engine = ""
        self.quit = False

    def add_row(self, row):
        with self.lock:
            self.history.append(row)
            if len(self.history) > 3000:
                del self.history[:500]

    def set_preview(self, text):
        with self.lock:
            self.preview = text

    def set_status(self, text):
        with self.lock:
            self.status = text

    def snapshot(self, n=3):
        with self.lock:
            return list(self.history[-n:]), self.preview, self.status, self.engine


SH = Shared()

# ---------------------------------------------------------------- 文本清洗

TAG_RE = re.compile(r"<\|[^|]*\|>")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
KANA_RE = re.compile(r"[\u3040-\u30ff]")
HANGUL_RE = re.compile(r"[\uac00-\ud7af]")


def clean_text(t, language=""):
    """去掉 SenseVoice 的标签和 VAD 漏掉的噪音输出。"""
    if not t:
        return ""
    t = TAG_RE.sub("", t).strip()
    t = t.strip(" .,，。、!！?？~～")
    if len(t) < 2:
        return ""
    # 纯标点/纯符号
    if not re.search(r"[\w\u4e00-\u9fff]", t):
        return ""
    # 指定中文时，滤掉整句都是韩文/假名的幻觉（音乐、音效段常见）
    if language in ("zh", "yue") and not CJK_RE.search(t):
        if KANA_RE.search(t) or HANGUL_RE.search(t):
            return ""
    return t


def agc(samples, target_rms=0.05, max_gain=8.0):
    """播放音量偏小时做一次温和的自动增益，别把底噪一起放大。"""
    rms = float(np.sqrt(np.mean(samples ** 2))) if len(samples) else 0.0
    if rms < 1e-5:
        return samples
    if rms >= target_rms:
        return samples
    gain = min(target_rms / rms, max_gain)
    return np.clip(samples * gain, -1.0, 1.0)

# ---------------------------------------------------------------- 模型


MODEL_URLS = {
    "silero_vad.onnx":
        "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx",
    "sense-voice/model.int8.onnx":
        "https://hf-mirror.com/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/resolve/main/model.int8.onnx",
    "sense-voice/tokens.txt":
        "https://hf-mirror.com/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/resolve/main/tokens.txt",
}


def ensure_models(model_dir):
    """首次运行时自动补齐模型，走国内可直连的镜像。"""
    missing = [f for f in MODEL_URLS if not os.path.exists(os.path.join(model_dir, f))]
    if not missing:
        return
    print(f"缺少 {len(missing)} 个模型文件，开始下载（国内直连，共约 230 MB）")
    for f in missing:
        dst = os.path.join(model_dir, f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + ".part"
        print(f"  {f} ... ", end="", flush=True)
        try:
            urllib.request.urlretrieve(MODEL_URLS[f], tmp)
            os.replace(tmp, dst)
            print(f"{os.path.getsize(dst) / 1048576:.0f} MB")
        except Exception as e:
            print(f"失败：{e}")
            print("  可手动下载后放到对应路径：", MODEL_URLS[f])
            sys.exit(1)


def build_vad(model_dir, threads=2):
    cfg = sherpa_onnx.VadModelConfig()
    cfg.silero_vad.model = os.path.join(model_dir, "silero_vad.onnx")
    cfg.silero_vad.threshold = 0.5
    cfg.silero_vad.min_silence_duration = 0.30
    cfg.silero_vad.min_speech_duration = 0.25
    cfg.silero_vad.max_speech_duration = 8
    cfg.sample_rate = SR
    cfg.num_threads = threads
    return cfg, sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=60)


def build_asr(model_dir, threads=8, language=""):
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=os.path.join(model_dir, "sense-voice", "model.int8.onnx"),
        tokens=os.path.join(model_dir, "sense-voice", "tokens.txt"),
        num_threads=threads,
        use_itn=True,
        language=language,
        debug=False,
    )


def decode(asr, samples):
    s = asr.create_stream()
    s.accept_waveform(SR, samples)
    asr.decode_stream(s)
    return s.result.text

# ---------------------------------------------------------------- 设备


def pick_speaker(args):
    if args.device:
        for spk in sc.all_speakers():
            if args.device.lower() in spk.name.lower():
                return spk
        print(f"[!] 没找到名称含 '{args.device}' 的输出设备，回退到默认设备")
    return sc.default_speaker()


def loopback_of(spk):
    return sc.get_microphone(id=str(spk.id), include_loopback=True)

# ---------------------------------------------------------------- 采集线程


def capture_worker(sh, args, audio_q, stop):
    """把系统播放的音频切块塞进队列；检测到输出设备变化时自动重连。"""
    cur = None
    silent = 0.0
    warned = False
    while not stop.is_set():
        spk = pick_speaker(args)
        if cur is not None and spk.id != cur.id:
            sh.set_status("输出设备已切换")
        cur = spk
        sh.speaker = f"{spk.name}"
        try:
            mic = loopback_of(spk)
            with mic.recorder(samplerate=SR, channels=1, blocksize=BLOCK) as rec:
                sh.set_status("")
                while not stop.is_set():
                    now = pick_speaker(args)
                    if now.id != spk.id:
                        break
                    data = rec.record(numframes=BLOCK)
                    if data is None or len(data) == 0:
                        continue
                    mono = data.mean(axis=1).astype(np.float32) if data.ndim > 1 else data.astype(np.float32)
                    rms = float(np.sqrt(np.mean(mono ** 2)))
                    if rms < 1e-4:
                        silent += BLOCK / SR
                        if silent > 20 and not warned:
                            warned = True
                            sh.set_status("长时间无音频：确认播放器音频输出不是 WASAPI 独占 / ASIO 模式")
                    else:
                        if warned:
                            warned = False
                            sh.set_status("")
                        silent = 0.0
                    audio_q.put(agc(mono))
        except Exception as e:
            sh.set_status(f"设备错误：{type(e).__name__}  2 秒后重连")
            time.sleep(2.0)
        if args.test_wav:
            break
    audio_q.put(None)

# ---------------------------------------------------------------- 识别线程


def asr_worker(sh, args, audio_q, stop, translator, trans_q):
    t_load = time.time()
    cfg, vad = build_vad(args.model_dir)
    asr = build_asr(args.model_dir, args.threads, args.sense_language())
    print(f"  识别引擎就绪（{time.time() - t_load:.2f}s）")
    last_preview = 0.0
    lang = args.language
    need_trans = translator is not None and translator.name != "关"

    def emit(text):
        row = {"src": text, "dst": None if need_trans else text, "ts": datetime.now()}
        sh.add_row(row)
        if need_trans:
            trans_q.put(row)

    while not stop.is_set():
        try:
            chunk = audio_q.get(timeout=0.3)
        except queue.Empty:
            continue
        if chunk is None:
            break

        vad.accept_waveform(chunk)

        # 定稿：VAD 切出的完整句子
        while not vad.empty():
            seg = np.asarray(vad.front.samples, dtype=np.float32)
            vad.pop()
            if len(seg) < SR * 0.2:
                continue
            txt = clean_text(decode(asr, seg), lang)
            if txt:
                emit(txt)
                sh.set_preview("")
            last_preview = 0.0

        # 预览：正在说的半句，让画面别空着
        if args.preview and args.test_wav is None:
            now = time.time()
            if now - last_preview >= PREVIEW_EVERY:
                cur = vad.current_segment
                if cur is not None:
                    buf = np.asarray(cur.samples, dtype=np.float32)
                    if len(buf) >= SR * PREVIEW_MIN:
                        last_preview = now
                        t = clean_text(decode(asr, buf), lang)
                        sh.set_preview(t)

    # 收尾：把 VAD 里残留的语音吐出来
    vad.flush()
    while not vad.empty():
        seg = np.asarray(vad.front.samples, dtype=np.float32)
        vad.pop()
        txt = clean_text(decode(asr, seg), lang)
        if txt:
            emit(txt)


# ---------------------------------------------------------------- 翻译线程


def trans_worker(sh, translator, trans_q, stop, source):
    while not stop.is_set():
        try:
            row = trans_q.get(timeout=0.3)
        except queue.Empty:
            continue
        if row is None:
            break
        src = row["src"]
        try:
            out = translator.translate(src, source)
        except Exception as e:
            out = src
            sh.set_status(f"翻译失败：{type(e).__name__}（显示原文）")
        row["dst"] = out or src


# ---------------------------------------------------------------- 界面


class Overlay:
    def __init__(self, root, sh, args):
        self.root = root
        self.sh = sh
        self.args = args
        self.size = args.font_size
        self.through = False
        self.ui_file = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "potsub_ui.json")

        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-alpha", args.alpha)
        root.configure(bg="#000000")

        saved = self._load_ui()
        sw, sh_ = root.winfo_screenwidth(), root.winfo_screenheight()
        w = int(sw * args.width_ratio)
        h = int(self.size * 4.4)
        if saved and isinstance(saved.get("x"), int):
            self.size = max(12, min(64, saved.get("size", self.size)))
            h = int(self.size * 4.4)
            x = max(0, min(sw - w, saved["x"]))
            bottom = max(0, min(sh_ - h, saved.get("bottom", args.bottom)))
            y = sh_ - h - bottom
            self.user_moved = True
            args.bottom = bottom
        else:
            x = (sw - w) // 2
            y = sh_ - h - args.bottom
            self.user_moved = False
        root.geometry(f"{w}x{h}+{x}+{y}")
        self.w, self.h, self.x = w, h, x

        self.txt = tk.Text(
            root, bg="#000000", fg="#ffffff", borderwidth=0,
            highlightthickness=0, padx=16, pady=4, wrap="word",
            cursor="arrow", spacing3=2, spacing1=2,
        )
        # 用 place 而不是 pack：overrideredirect + 动态改 geometry 时 pack 不会重新排布
        self.txt.place(x=0, y=0, relwidth=1.0, relheight=1.0)
        self.txt.configure(state="disabled")

        self.apply_tags()

        root.bind("<Button-1>", self.on_press)
        root.bind("<B1-Motion>", self.on_drag)
        root.bind("<ButtonRelease-1>", lambda e: self._save_ui())
        root.bind("<Control-MouseWheel>", self.on_wheel)
        root.bind("<Button-3>", self.on_menu)
        root.bind("<Escape>", lambda e: self.quit())

        self.show_src = tk.BooleanVar(value=not args.hide_src)
        self.menu = tk.Menu(root, tearoff=0, bg="#1b1b1b", fg="#e8e8e8",
                            activebackground="#2d6cdf", activeforeground="#ffffff",
                            borderwidth=0, selectcolor="#e8e8e8")
        self.menu.add_checkbutton(label="显示原文（小字）", variable=self.show_src,
                                  command=self.render)
        self.menu.add_separator()
        self.menu.add_command(label="切换点击穿透", command=self.toggle_through)
        self.menu.add_separator()
        self.menu.add_command(label="字号 +", command=lambda: self.zoom(2))
        self.menu.add_command(label="字号 -", command=lambda: self.zoom(-2))
        self.menu.add_separator()
        self.menu.add_command(label="保存本次文本", command=self.save)
        self.menu.add_command(label="退出", command=self.quit)

        self._drag = (0, 0)
        self._lh = None
        self.hwnd = None
        self._top_tick = 0
        self._last_saved = (self.size, self.x, int(self.args.bottom))
        # tk 的 -topmost 只在窗口创建时设一次，之后很容易被播放器等
        # 自认为"总在最前"的窗口顶掉。这里改用 Win32 SetWindowPos 周期性重提。
        self.root.after(60, self.init_topmost)
        self.refresh()

    # -- 记住位置和字号
    def _load_ui(self):
        try:
            with open(self.ui_file, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else None
        except Exception:
            return None

    def _save_ui(self):
        try:
            y = self.root.winfo_y()
            bottom = max(0, self.root.winfo_screenheight() - (y + self.h))
            d = {"size": self.size, "x": self.x, "bottom": bottom}
            with open(self.ui_file, "w", encoding="utf-8") as f:
                json.dump(d, f)
            self._last_saved = (self.size, self.x, int(bottom))
        except Exception:
            pass

    # -- 强制置顶
    def init_topmost(self):
        self.root.update_idletasks()
        hid = self.root.winfo_id()
        hwnd = _u32.GetParent(hid) or hid
        self.hwnd = hwnd

        # WS_EX_TOOLWINDOW：不出现在任务栏和 Alt+Tab 里，减少被抢焦点的机会
        ex = _u32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ex = (ex | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW
        if self.through:
            ex |= WS_EX_TRANSPARENT
        _u32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex)
        self.keep_top()

    def keep_top(self):
        if not self.hwnd:
            return
        _u32.SetWindowPos(
            self.hwnd, HWND_TOPMOST, 0, 0, 0, 0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )

    # -- 样式
    def apply_tags(self):
        f = self.args.font
        s = self.size
        self.txt.tag_configure("prev", foreground="#6e757f",
                               font=(f, max(s - 7, 10)), justify="center")
        self.txt.tag_configure("src", foreground="#9aa3ad",
                               font=(f, max(s - 9, 10)), justify="center")
        self.txt.tag_configure("cur", foreground="#ffffff",
                               font=(f, s, "bold"), justify="center")
        self.txt.tag_configure("preview", foreground="#a8b6c4",
                               font=(f, max(s - 3, 11), "italic"), justify="center")
        self.txt.tag_configure("status", foreground="#d08b3a",
                               font=(f, max(s - 8, 9)), justify="center")
        self._lh = None

    def zoom(self, d):
        self.size = max(12, min(64, self.size + d))
        if not self.through:
            self.apply_tags()
            self.render()
            self._save_ui()

    def _measure(self, rows):
        """按真实字体度量算出这批行需要多高，含自动折行。"""
        key = (self.args.font, self.size)
        if getattr(self, "_font_key", None) != key:
            f, s = self.args.font, self.size
            self._fonts = {
                "prev": tkfont.Font(family=f, size=max(s - 7, 10)),
                "src": tkfont.Font(family=f, size=max(s - 9, 10)),
                "cur": tkfont.Font(family=f, size=s, weight="bold"),
                "preview": tkfont.Font(family=f, size=max(s - 3, 11), slant="italic"),
                "status": tkfont.Font(family=f, size=max(s - 8, 9)),
            }
            self._font_key = key
        avail = max(80, self.w - 40)
        total = 0
        for text, tag in rows:
            ft = self._fonts.get(tag) or self._fonts["cur"]
            lh = ft.metrics("linespace")
            w = ft.measure(text)
            n = max(1, (w + avail - 1) // avail)
            total += n * lh
        return max(1, total) + 16

    # -- 交互
    def on_press(self, e):
        self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def on_drag(self, e):
        if self.through:
            return
        self.user_moved = True
        self.x = e.x_root - self._drag[0]
        y = e.y_root - self._drag[1]
        # 记录底边到屏幕底的距离：之后字幕条长高时底边不动，往上长
        self.args.bottom = max(0, self.root.winfo_screenheight() - (y + self.h))
        self.root.geometry(f"+{self.x}+{y}")
        self.keep_top()

    def on_wheel(self, e):
        self.zoom(2 if e.delta > 0 else -2)

    def on_menu(self, e):
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    def toggle_through(self):
        self.through = not self.through
        self.root.update_idletasks()
        hid = self.root.winfo_id()
        hwnd = self.hwnd or (_u32.GetParent(hid) or hid)
        ex = _u32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if self.through:
            ex |= WS_EX_LAYERED | WS_EX_TRANSPARENT
        else:
            ex &= ~WS_EX_TRANSPARENT
        _u32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex)
        self.keep_top()
        self.sh.set_status("已开启点击穿透（右键菜单可关闭）" if self.through else "")

    def save(self):
        d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "transcripts")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, datetime.now().strftime("potsub_%Y%m%d_%H%M%S.txt"))
        with self.sh.lock:
            rows = list(self.sh.history)
        with open(p, "w", encoding="utf-8") as f:
            for r in rows:
                ts = r["ts"]
                if r["dst"] and r["dst"].strip() != r["src"].strip():
                    f.write(f"[{ts:%H:%M:%S}] {r['dst']}\n")
                    f.write(f"[{ts:%H:%M:%S}]   ({r['src']})\n")
                else:
                    f.write(f"[{ts:%H:%M:%S}] {r['src']}\n")
        self.sh.set_status(f"已保存 {len(rows)} 行 -> transcripts/{os.path.basename(p)}")

    def quit(self):
        self._save_ui()
        self.sh.quit = True
        self.root.destroy()

    # -- 渲染
    def refresh(self):
        if self.sh.quit:
            return
        self.render()
        self._top_tick += 1
        if self._top_tick % 3 == 0:
            self.keep_top()
        # 兜底：位置/字号变了就落盘，避免被强杀时丢掉摆放
        if self._top_tick % 40 == 0:
            cur = (self.size, self.x, int(self.args.bottom))
            if cur != self._last_saved:
                self._save_ui()
        self.root.after(120, self.refresh)

    def render(self):
        hist, preview, status, engine = self.sh.snapshot(self.args.lines)
        show_src = self.show_src.get()
        rows = []

        # 之前的句子：只留一行译文，避免字幕条太厚
        for r in hist[:-1]:
            line = r["dst"] if r["dst"] else r["src"]
            rows.append((line, "prev"))

        # 当前句：原文小字（可关）+ 译文大字
        if hist:
            cur = hist[-1]
            dst = cur["dst"]
            if show_src and dst and dst.strip() != cur["src"].strip():
                rows.append((cur["src"], "src"))
            elif show_src and dst is None:
                rows.append((cur["src"], "src"))
            if dst:
                rows.append((dst, "cur"))
            else:
                rows.append((cur["src"] + " …", "cur"))

        if preview:
            tail = (hist[-1]["src"] if hist else "")
            if preview != tail:
                rows.append((preview, "preview"))

        if status:
            rows.append((status, "status"))

        if os.environ.get("POTSUB_DEBUG"):
            print(f"[dbg] show_src={show_src} hist={len(hist)} rows={[(t[:18], g) for t, g in rows]}")

        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        for i, (t, tag) in enumerate(rows):
            if i < len(rows) - 1:
                self.txt.insert("end", t.rstrip("\n") + "\n", tag)
            else:
                self.txt.insert("end", t.rstrip("\n"), tag)
        self.txt.configure(state="disabled")
        self.txt.see("end")

        # 高度 = 逐行 font metrics 累加（含自动折行）。
        # 不用 count("displaylines")（内容超出时不准），也不用 bbox（会越量越小）。
        new_h = self._measure(rows)

        if abs(new_h - self.h) > 3:
            self.h = new_h
            # 底边固定，字幕条往上长；拖到哪就一直在那，不会随行数跳动
            y = max(0, self.root.winfo_screenheight() - self.h - self.args.bottom)
            self.root.geometry(f"{self.w}x{self.h}+{self.x}+{y}")
            self.keep_top()

# ---------------------------------------------------------------- 启动


def list_devices():
    print("输出设备（用 --device 指定其中任意一段名称）：")
    for s in sc.all_speakers():
        mark = "  ← 默认" if s.name == sc.default_speaker().name else ""
        print(f"  {s.name}{mark}")
    print("\n可用 loopback 端点：")
    for m in sc.all_microphones(include_loopback=True):
        if m.isloopback:
            print(f"  {m.name}")


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--list", action="store_true", help="列出音频设备")
    ap.add_argument("--device", default=None, help="输出设备名称片段")
    ap.add_argument("--language", default="auto",
                    choices=["auto", "zh", "en", "ja", "ko", "yue"],
                    help="源语言（auto=SenseVoice 自动判别）")
    ap.add_argument("--model-dir", default=None)
    ap.add_argument("--threads", type=int, default=max(2, (os.cpu_count() or 8) // 2))
    ap.add_argument("--font", default="Microsoft YaHei UI")
    ap.add_argument("--font-size", type=int, default=26)
    ap.add_argument("--alpha", type=float, default=0.95)
    ap.add_argument("--bottom", type=int, default=96, help="距屏幕底部像素")
    ap.add_argument("--width-ratio", type=float, default=0.74)
    ap.add_argument("--lines", type=int, default=2, help="保留几行历史（含当前行）")
    ap.add_argument("--preview", dest="preview", action="store_true", default=True)
    ap.add_argument("--no-preview", dest="preview", action="store_false")
    ap.add_argument("--test-wav", default=None, help="用 wav 文件代替声卡输入自测")
    ap.add_argument("--auto-exit", type=float, default=0, help="N 秒后自动退出（自测用）")
    ap.add_argument("--translate", default=None, choices=["auto", "local", "api", "off"],
                    help="翻译后端：auto=有 key 走 API 否则本地 / local=本地 NLLB / api / off")
    ap.add_argument("--hide-src", action="store_true", help="只显示中文，不显示原文小字")
    ap.add_argument("--config", default=None, help="配置文件路径，默认程序目录下 config.json")
    args = ap.parse_args()

    if args.list:
        list_devices()
        return

    base_dir = APP_DIR
    if args.model_dir is None:
        args.model_dir = os.path.join(base_dir, "models")
    args.model_dir = os.path.abspath(args.model_dir)

    args.sense_language = lambda: ("" if args.language == "auto" else args.language)

    ensure_models(args.model_dir)

    cfg_path = args.config or os.path.join(base_dir, "config.json")
    cfg = trans_mod.load_config(cfg_path)
    translator = trans_mod.build(cfg, base_dir, args.translate, args.threads, log=print)

    print("启动监听 ...")

    audio_q = queue.Queue(maxsize=200)
    trans_q = queue.Queue()
    stop = threading.Event()

    if args.test_wav:
        import wave
        w = wave.open(args.test_wav)
        sr = w.getframerate()
        d = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        if w.getnchannels() > 1:
            d = d.reshape(-1, w.getnchannels()).mean(axis=1)
        if sr != SR:
            idx = (np.arange(int(len(d) * SR / sr)) * sr / SR).astype(np.int64)
            d = d[np.clip(idx, 0, len(d) - 1)]

        def feed():
            for i in range(0, len(d), BLOCK):
                audio_q.put(d[i:i + BLOCK])
                time.sleep(0.1)
            audio_q.put(None)

        threading.Thread(target=feed, daemon=True).start()
    else:
        threading.Thread(target=capture_worker, args=(SH, args, audio_q, stop), daemon=True).start()

    threading.Thread(target=asr_worker,
                     args=(SH, args, audio_q, stop, translator, trans_q),
                     daemon=True).start()
    if translator.name != "关":
        threading.Thread(target=trans_worker,
                         args=(SH, translator, trans_q, stop, args.language),
                         daemon=True).start()

    root = tk.Tk()
    app = Overlay(root, SH, args)
    if args.auto_exit:
        root.after(int(args.auto_exit * 1000), app.quit)
    try:
        root.mainloop()
    finally:
        stop.set()
        if SH.history:
            app.save()
        print("已退出")


if __name__ == "__main__":
    main()
