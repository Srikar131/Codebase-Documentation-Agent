"""Split large source files before sending them to the model.

gpt-4o-mini has a large context window, but sending a whole 4k-line file in one
prompt is wasteful and degrades summary quality. We chunk on natural code
boundaries (blank lines, brackets, then characters) so each piece stays coherent.
"""

from __future__ import annotations

from langchain_text_splitters import RecursiveCharacterTextSplitter

# ~3.5 chars per token is a safe rule of thumb for code. 6000 chars keeps each
# chunk comfortably inside the per-file summarization budget with room for the
# prompt and the response.
CHUNK_SIZE = 6000
CHUNK_OVERLAP = 400

# Files below this size go to the model whole, no splitting.
CHUNK_THRESHOLD = 7000

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\nclass ", "\n\ndef ", "\n\nfunction ", "\n\n", "\n", " ", ""],
    keep_separator=True,
)


def needs_chunking(content: str) -> bool:
    return len(content) > CHUNK_THRESHOLD


def chunk_text(content: str) -> list[str]:
    """Return one chunk for small files, several for large ones."""
    if not needs_chunking(content):
        return [content]
    return _splitter.split_text(content)
