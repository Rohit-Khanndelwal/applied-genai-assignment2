"""Token counting with the generation model's tokenizer (falls back gracefully when offline)."""
from __future__ import annotations

import base64
import os
from functools import lru_cache
from pathlib import Path

QWEN_PAT = (r"""(?i:'s|'t|'re|'ve|'m|'ll|'d)|[^\r\n\p{L}\p{N}]?\p{L}+|\p{N}| ?[^\s\p{L}\p{N}]+[\r\n]*|"""
            r"""\s*[\r\n]+|\s+(?!\S)|\s+""")


@lru_cache(maxsize=1)
def _counter(tokenizer_name: str):
    try:
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(tokenizer_name)
        return lambda s: len(tok.encode(s, add_special_tokens=False)), tokenizer_name
    except Exception:  # noqa: BLE001 - offline / no transformers
        pass
    tk_file = os.environ.get("QWEN_TIKTOKEN_FILE")
    if tk_file and Path(tk_file).exists():
        import tiktoken
        ranks = {base64.b64decode(t): int(r) for t, r in
                 (l.split() for l in Path(tk_file).read_bytes().splitlines() if l)}
        enc = tiktoken.Encoding("qwen", pat_str=QWEN_PAT, mergeable_ranks=ranks, special_tokens={})
        return lambda s: len(enc.encode(s, disallowed_special=())), "qwen-bpe(tiktoken)"
    return lambda s: max(1, len(s) // 4), "chars/4 estimate"


def count_tokens(text: str, tokenizer_name: str = "Qwen/Qwen2.5-7B-Instruct") -> int:
    return _counter(tokenizer_name)[0](text or "")


def tokenizer_label(tokenizer_name: str = "Qwen/Qwen2.5-7B-Instruct") -> str:
    return _counter(tokenizer_name)[1]


def vlm_image_tokens(w: int, h: int, patch: int = 28, max_pixels: int = 1280 * 28 * 28) -> int:
    """Approximate visual tokens a Qwen2.5-VL style model would spend on an image (one token per 28x28
    patch after resize, capped by max_pixels). Used for the 'send the image' naive baseline."""
    if w <= 0 or h <= 0:
        return 0
    scale = min(1.0, (max_pixels / (w * h)) ** 0.5)
    return max(4, int((w * scale) // patch) * int((h * scale) // patch))
