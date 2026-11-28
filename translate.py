# -*- coding: utf-8 -*-
"""字幕翻译后端。

三种实现：
  - NllbTranslator : 本地 NLLB-200-distilled-600M (CTranslate2 int8)，纯 CPU，离线
  - ApiTranslator  : 任意 OpenAI 兼容接口（DeepSeek / 豆包 / Kimi / 智谱 / 硅基流动 / 本地 Ollama）
  - NoneTranslator : 关掉翻译，只显示原始识别结果

配置文件 config.json（放程序目录，没有就用默认值）：
{
  "backend": "auto",              // auto | local | api | off
  "local_model_dir": "models/nllb-600m-ct2",
  "api": {
    "base_url": "https://api.deepseek.com/v1",
    "api_key": "",
    "model": "deepseek-chat"
  }
}
"""
import json
import os
import re
import urllib.request

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
KANA_RE = re.compile(r"[\u3040-\u30ff]")
HANGUL_RE = re.compile(r"[\uac00-\ud7af]")

NLLB_SRC = {
    "zh": "zho_Hans",
    "en": "eng_Latn",
    "ja": "jpn_Jpan",
    "ko": "kor_Hang",
    "yue": "yue_Hant",
}
NLLB_TGT = "zho_Hans"


def guess_source(text):
    """SenseVoice 不给语言字段，用字符集判，够用。"""
    if KANA_RE.search(text):
        return "ja"
    if HANGUL_RE.search(text):
        return "ko"
    if CJK_RE.search(text):
        return "zh"
    return "en"


def tidy(text):
    """NLLB 输出的是英文标点，中文语境下换全角。"""
    if not CJK_RE.search(text):
        return text
    text = text.replace("?", "？").replace("!", "！")
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s*\.(\s|$)", "。", text)
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s*,\s*", "，", text)
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s*:\s*", "：", text)
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s*;\s*", "；", text)
    return text.strip()


class BaseTranslator:
    name = "off"

    def translate(self, text, src="auto"):
        return text

    def warmup(self):
        pass

    def close(self):
        pass


class NoneTranslator(BaseTranslator):
    name = "关"


class NllbTranslator(BaseTranslator):
    def __init__(self, model_dir, threads=8):
        import ctranslate2
        import sentencepiece

        self.name = "NLLB-600M 本地"
        self._tr = ctranslate2.Translator(
            model_dir, device="cpu", compute_type="int8",
            inter_threads=1, intra_threads=max(2, threads),
        )
        self._sp = sentencepiece.SentencePieceProcessor()
        self._sp.Load(os.path.join(model_dir, "sentencepiece.bpe.model"))
        self._cache = {}

    def translate(self, text, src="auto"):
        if not text:
            return text
        if src == "auto":
            src = guess_source(text)
        if src not in NLLB_SRC or src == "zh":
            return text
        key = (src, text)
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        toks = self._sp.encode(text, out_type=str)
        res = self._tr.translate_batch(
            [[NLLB_SRC[src]] + toks + ["</s>"]],
            target_prefix=[[NLLB_TGT]],
            beam_size=2,
            max_decoding_length=256,
        )
        hyp = [t for t in res[0].hypotheses[0] if t not in (NLLB_TGT, "</s>")]
        out = tidy(self._sp.decode(hyp))
        if len(self._cache) > 4000:
            self._cache.clear()
        self._cache[key] = out
        return out


class ApiTranslator(BaseTranslator):
    def __init__(self, base_url, api_key, model, timeout=15):
        self.name = f"API·{model}"
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.key = api_key
        self.model = model
        self.timeout = timeout
        self._cache = {}

    def translate(self, text, src="auto"):
        if not text:
            return text
        if src == "auto":
            src = guess_source(text)
        if src == "zh":
            return text
        hit = self._cache.get(text)
        if hit is not None:
            return hit
        body = json.dumps({
            "model": self.model,
            "messages": [
                {"role": "system", "content":
                 "你是影视字幕翻译。把用户给出的句子翻译成自然、口语化的简体中文。"
                 "只输出译文本身，不要解释、不要注音、不要加引号、不要重复原文。"},
                {"role": "user", "content": text},
            ],
            "temperature": 0.2,
            "max_tokens": 300,
            "stream": False,
        }, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(self.url, data=body, headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.key}",
        })
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
        out = d["choices"][0]["message"]["content"].strip()
        out = out.strip('"').strip("“”").strip("「」").strip()
        if len(self._cache) > 4000:
            self._cache.clear()
        self._cache[text] = out
        return out


DEFAULT_CFG = {
    "backend": "auto",
    "local_model_dir": "models/nllb-600m-ct2",
    "api": {
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "",
        "model": "deepseek-chat",
    },
}


def load_config(path):
    cfg = json.loads(json.dumps(DEFAULT_CFG))
    if path and os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                user = json.load(f)
            cfg.update({k: v for k, v in user.items() if k != "api"})
            cfg["api"].update(user.get("api") or {})
        except Exception as e:
            print(f"[!] 读取 {path} 失败，用默认配置：{e}")
    # 环境变量兜底，方便临时切换
    if os.environ.get("POTSUB_API_KEY"):
        cfg["api"]["api_key"] = os.environ["POTSUB_API_KEY"]
    if os.environ.get("POTSUB_API_BASE"):
        cfg["api"]["base_url"] = os.environ["POTSUB_API_BASE"]
    if os.environ.get("POTSUB_API_MODEL"):
        cfg["api"]["model"] = os.environ["POTSUB_API_MODEL"]
    return cfg


def build(cfg, base_dir, override=None, threads=8, log=print):
    """override: auto / local / api / off"""
    mode = override or cfg.get("backend", "auto")
    api = cfg.get("api") or {}
    has_key = bool((api.get("api_key") or "").strip())

    if mode == "off":
        log("翻译：已关闭，只显示原始识别结果")
        return NoneTranslator()

    if mode in ("api", "auto") and has_key:
        try:
            t = ApiTranslator(api["base_url"], api["api_key"],
                              api.get("model", "deepseek-chat"))
            log(f"翻译：{t.name}（{api['base_url']}）")
            return t
        except Exception as e:
            log(f"[!] 初始化 API 翻译失败：{e}")

    if mode == "api" and not has_key:
        log("[!] 指定了 api 后端但没有 api_key，回退到本地模型")

    model_dir = cfg.get("local_model_dir") or "models/nllb-600m-ct2"
    if not os.path.isabs(model_dir):
        model_dir = os.path.join(base_dir, model_dir)
    needed = ["model.bin", "sentencepiece.bpe.model", "shared_vocabulary.txt"]
    if all(os.path.exists(os.path.join(model_dir, f)) for f in needed):
        try:
            t = NllbTranslator(model_dir, threads)
            log(f"翻译：{t.name}")
            return t
        except Exception as e:
            log(f"[!] 本地翻译模型加载失败：{e}")

    log("翻译：本地模型缺失，本次只做识别不翻译")
    return NoneTranslator()
