"""Per-file summarization using LangChain + OpenAI (gpt-4o-mini).

For small files we summarize in a single call. For large files we summarize each
chunk, then fold the chunk notes into one cohesive file summary (a map-reduce
pattern) so the README synthesis step gets a clean, bounded summary per file.
"""

from __future__ import annotations

from dataclasses import dataclass

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from .chunking import chunk_text
from .walker import SourceFile

# Low temperature: we want faithful description, not creative writing.
_LLM = None


def _get_llm() -> ChatOpenAI:
    """Lazily build the model so importing this module never needs a key."""
    global _LLM
    if _LLM is None:
        _LLM = ChatOpenAI(model="gpt-4o-mini", temperature=0.1)
    return _LLM


_FILE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a senior engineer writing concise documentation notes for a "
            "codebase. Describe what a file does plainly and accurately. Never "
            "invent behavior that isn't in the code. Do not use em dashes.",
        ),
        (
            "human",
            "File: `{path}` ({language})\n\n"
            "Write a short summary of this file with exactly these parts:\n"
            "1. **Purpose** - one or two sentences on what this file is responsible for.\n"
            "2. **Key functions / classes** - a short bullet list naming the important "
            "definitions and what each does. If there are none, say so.\n\n"
            "Keep it tight and skimmable. Here is the source:\n\n"
            "```{language}\n{content}\n```",
        ),
    ]
)

_CHUNK_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are documenting one slice of a larger source file. Note only what "
            "this slice contains. Do not use em dashes.",
        ),
        (
            "human",
            "File `{path}` ({language}), part {index} of {total}.\n"
            "List the functions, classes, or logic defined in this slice and what "
            "each does, in a few bullets.\n\n```{language}\n{content}\n```",
        ),
    ]
)

_FOLD_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You merge per-slice notes into one summary of a whole file. Do not use "
            "em dashes.",
        ),
        (
            "human",
            "File: `{path}` ({language}). Below are notes from each slice of the "
            "file. Merge them into one summary with:\n"
            "1. **Purpose** - one or two sentences.\n"
            "2. **Key functions / classes** - a deduplicated bullet list.\n\n"
            "Notes:\n{notes}",
        ),
    ]
)


@dataclass
class FileSummary:
    path: str
    language: str
    lines: int
    chunks: int
    summary: str


def summarize_file(file: SourceFile) -> FileSummary:
    """Summarize a single source file, chunking first if it is large."""
    llm = _get_llm()
    pieces = chunk_text(file.content)

    if len(pieces) == 1:
        chain = _FILE_PROMPT | llm | StrOutputParser()
        summary = chain.invoke(
            {
                "path": file.path,
                "language": file.language,
                "content": pieces[0],
            }
        )
    else:
        # Map: summarize each chunk.
        chunk_chain = _CHUNK_PROMPT | llm | StrOutputParser()
        notes = []
        for i, piece in enumerate(pieces, start=1):
            note = chunk_chain.invoke(
                {
                    "path": file.path,
                    "language": file.language,
                    "index": i,
                    "total": len(pieces),
                    "content": piece,
                }
            )
            notes.append(f"--- Slice {i} ---\n{note}")

        # Reduce: fold chunk notes into one file summary.
        fold_chain = _FOLD_PROMPT | llm | StrOutputParser()
        summary = fold_chain.invoke(
            {
                "path": file.path,
                "language": file.language,
                "notes": "\n\n".join(notes),
            }
        )

    return FileSummary(
        path=file.path,
        language=file.language,
        lines=file.lines,
        chunks=len(pieces),
        summary=summary.strip(),
    )
