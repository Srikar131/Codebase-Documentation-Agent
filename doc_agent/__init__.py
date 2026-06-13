"""Documentation agent: walk a codebase, summarize files, synthesize a README.

Powered by LangChain + OpenAI (gpt-4o-mini).
"""

from .readme_builder import build_readme
from .summarizer import FileSummary, summarize_file
from .walker import SourceFile, project_tree, walk_zip

__all__ = [
    "SourceFile",
    "FileSummary",
    "walk_zip",
    "project_tree",
    "summarize_file",
    "build_readme",
]
