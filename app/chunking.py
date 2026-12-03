"""Section-aware chunking: split on Markdown headings first, then cut each
section into 480-token windows with 50-token overlap (app/config.py).
Every chunk keeps: section path, source doc, acl metadata."""
import re
from dataclasses import dataclass, field
from . import tokens
from .config import CHUNK_TOKENS, CHUNK_OVERLAP

@dataclass
class Chunk:
    id: str
    text: str
    source: str
    section: str
    meta: dict = field(default_factory=dict)

HEADING = re.compile(r"^(#{1,3})\s+(.*)$")

def split_sections(md: str):
    """Yield (section_path, text) keeping the heading hierarchy."""
    path, buf, out = [], [], []
    def flush():
        if buf:
            out.append((" > ".join(path) or "(root)", "\n".join(buf).strip()))
            buf.clear()
    for line in md.splitlines():
        m = HEADING.match(line)
        if m:
            flush()
            level = len(m.group(1))
            path[:] = path[: level - 1]
            path.append(m.group(2).strip())
            buf.append(line)
        else:
            buf.append(line)
    flush()
    return [(s, t) for s, t in out if t.strip()]

def window(text: str, size=CHUNK_TOKENS, overlap=CHUNK_OVERLAP):
    toks = tokens.encode(text)
    if len(toks) <= size:
        yield text
        return
    step = size - overlap
    for start in range(0, len(toks), step):
        piece = toks[start : start + size]
        if not piece:
            break
        yield tokens.decode(piece)
        if start + size >= len(toks):
            break

def chunk_document(doc_id: str, md: str, meta: dict):
    chunks = []
    for section, text in split_sections(md):
        for i, piece in enumerate(window(text)):
            chunks.append(Chunk(
                id=f"{doc_id}::{len(chunks)}",
                text=piece, source=doc_id, section=section, meta=dict(meta)))
    return chunks
