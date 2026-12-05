from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Modality = Literal["text", "table", "image"]


@dataclass
class Element:
    """One parsed unit of a document page/slide before chunking."""
    doc_id: str
    source: str            # relative file path
    page: int              # 1-based page or slide number
    modality: Modality
    content: str           # text / markdown table / OCR text (+caption)
    section: str = ""
    bbox: tuple[float, float, float, float] | None = None
    meta: dict[str, Any] = field(default_factory=dict)   # e.g. ocr_chars, img_w, img_h, caption, extractor

    def to_dict(self):
        return asdict(self)


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    source: str
    page: int
    modality: Modality
    text: str              # what the LLM sees
    embed_text: str        # what is embedded (text + contextual header)
    section: str = ""
    n_tokens: int = 0
    meta: dict[str, Any] = field(default_factory=dict)    # ontology tags live here

    def to_dict(self):
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Chunk":
        return Chunk(**d)


@dataclass
class Retrieved:
    chunk: Chunk
    score: float
    dense: float = 0.0
    bm25_rank: int | None = None
    dense_rank: int | None = None
    rerank: float | None = None
