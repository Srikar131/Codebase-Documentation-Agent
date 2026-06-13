"""Synthesize a project README from the per-file summaries."""

from __future__ import annotations

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from .summarizer import FileSummary
from .walker import SourceFile, project_tree

_README_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a senior engineer writing the README for a project you have "
            "just read in full. Write clear, accurate Markdown grounded only in the "
            "provided summaries and file tree. Do not invent commands, dependencies, "
            "or features that the evidence does not support. If setup or usage cannot "
            "be determined with confidence, give a reasonable best effort and keep it "
            "brief. Do not use em dashes anywhere.",
        ),
        (
            "human",
            "Project name: {project_name}\n\n"
            "Detected primary language(s): {languages}\n\n"
            "File tree:\n```\n{tree}\n```\n\n"
            "Per-file summaries:\n{summaries}\n\n"
            "Write a complete README.md with these sections, using `##` headings:\n\n"
            "## Overview - what the project does and who it is for (2-4 sentences).\n"
            "## Setup - how to install and configure it. Infer dependencies and the "
            "run/install commands from the files (e.g. requirements.txt, package.json). "
            "Use fenced code blocks for commands.\n"
            "## Project Structure - a short annotated list of the key files and "
            "directories and their role.\n"
            "## Usage - how to actually run or use the project, with example "
            "commands or code where it helps.\n\n"
            "Start directly with a top-level `# {project_name}` title and a one-line "
            "description. Be concise and professional.",
        ),
    ]
)


def _detect_languages(files: list[SourceFile]) -> str:
    counts: dict[str, int] = {}
    for f in files:
        # Ignore docs/config when deciding the "primary" language.
        if f.language in {"Markdown", "Text", "JSON", "YAML", "TOML", "INI", "Config"}:
            continue
        counts[f.language] = counts.get(f.language, 0) + 1
    if not counts:
        return "Mixed / configuration"
    ranked = sorted(counts, key=lambda k: counts[k], reverse=True)
    return ", ".join(ranked[:3])


def build_readme(
    project_name: str,
    files: list[SourceFile],
    summaries: list[FileSummary],
) -> str:
    """Generate the final README markdown string."""
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.2)
    chain = _README_PROMPT | llm | StrOutputParser()

    summaries_block = "\n\n".join(
        f"### `{s.path}` ({s.language}, {s.lines} lines)\n{s.summary}"
        for s in summaries
    )

    return chain.invoke(
        {
            "project_name": project_name,
            "languages": _detect_languages(files),
            "tree": project_tree(files),
            "summaries": summaries_block,
        }
    ).strip()
