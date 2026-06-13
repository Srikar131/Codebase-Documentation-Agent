"""Walk an uploaded codebase: unzip it and collect the source files worth reading."""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

# Extensions we treat as readable source / config. Everything else is skipped.
SOURCE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".java", ".kt", ".go", ".rs", ".rb", ".php", ".cs",
    ".c", ".h", ".cpp", ".hpp", ".cc",
    ".swift", ".scala", ".clj", ".ex", ".exs",
    ".html", ".css", ".scss", ".vue", ".svelte",
    ".sql", ".sh", ".bash",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".md", ".txt", ".env.example",
}

# Directories that never carry meaningful source for documentation purposes.
SKIP_DIRS = {
    "node_modules", ".git", "__pycache__", ".venv", "venv", "env",
    "dist", "build", ".next", ".nuxt", "target", "out",
    ".idea", ".vscode", ".pytest_cache", ".mypy_cache",
    "coverage", ".turbo", "vendor", "site-packages", ".egg-info",
}

# Hard ceiling so a single huge file can't blow up token usage.
MAX_FILE_BYTES = 200_000


@dataclass
class SourceFile:
    """A single source file pulled from the uploaded archive."""

    path: str           # archive-relative path, forward-slashed
    content: str        # decoded text
    size: int           # bytes
    language: str       # human label inferred from extension

    @property
    def lines(self) -> int:
        return self.content.count("\n") + 1


_LANGUAGE_BY_EXT = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript (React)",
    ".ts": "TypeScript", ".tsx": "TypeScript (React)", ".mjs": "JavaScript",
    ".cjs": "JavaScript", ".java": "Java", ".kt": "Kotlin", ".go": "Go",
    ".rs": "Rust", ".rb": "Ruby", ".php": "PHP", ".cs": "C#", ".c": "C",
    ".h": "C header", ".cpp": "C++", ".hpp": "C++ header", ".cc": "C++",
    ".swift": "Swift", ".scala": "Scala", ".clj": "Clojure",
    ".ex": "Elixir", ".exs": "Elixir", ".html": "HTML", ".css": "CSS",
    ".scss": "SCSS", ".vue": "Vue", ".svelte": "Svelte", ".sql": "SQL",
    ".sh": "Shell", ".bash": "Shell", ".json": "JSON", ".yaml": "YAML",
    ".yml": "YAML", ".toml": "TOML", ".ini": "INI", ".cfg": "Config",
    ".md": "Markdown", ".txt": "Text",
}


def _language_for(path: str) -> str:
    return _LANGUAGE_BY_EXT.get(Path(path).suffix.lower(), "Source")


def _is_skippable(path: str) -> bool:
    parts = Path(path).parts
    return any(part in SKIP_DIRS for part in parts)


def _looks_binary(raw: bytes) -> bool:
    # A NUL byte in the first chunk is a reliable binary signal.
    return b"\x00" in raw[:1024]


def walk_zip(data: bytes) -> list[SourceFile]:
    """Extract readable source files from an in-memory zip archive.

    Raises ``ValueError`` if the bytes are not a valid zip or contain no
    recognizable source files.
    """
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError("That doesn't look like a valid .zip archive.") from exc

    files: list[SourceFile] = []
    for info in archive.infolist():
        if info.is_dir():
            continue

        name = info.filename.replace("\\", "/")
        if _is_skippable(name):
            continue
        if Path(name).suffix.lower() not in SOURCE_EXTENSIONS:
            continue
        if info.file_size > MAX_FILE_BYTES:
            continue

        raw = archive.read(info)
        if _looks_binary(raw):
            continue

        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError:
            content = raw.decode("latin-1", errors="replace")

        if not content.strip():
            continue

        # Drop a leading top-level folder so paths read naturally
        # (most zips wrap everything in one root directory).
        files.append(
            SourceFile(
                path=name,
                content=content,
                size=info.file_size,
                language=_language_for(name),
            )
        )

    if not files:
        raise ValueError(
            "No readable source files found in the archive. "
            "Make sure you zipped the code (not just a binary or empty folder)."
        )

    # Strip a shared root prefix so displayed paths are tidy.
    files = _strip_common_root(files)
    files.sort(key=lambda f: f.path)
    return files


def _strip_common_root(files: list[SourceFile]) -> list[SourceFile]:
    """If every file lives under the same top folder, remove that prefix."""
    roots = {f.path.split("/", 1)[0] for f in files if "/" in f.path}
    if len(roots) != 1:
        return files

    root = next(iter(roots))
    # Only strip if *every* file is under that root.
    if all(f.path == root or f.path.startswith(root + "/") for f in files):
        for f in files:
            if f.path.startswith(root + "/"):
                f.path = f.path[len(root) + 1:]
    return files


def project_tree(files: list[SourceFile]) -> str:
    """Render an indented text tree of the project structure for the README."""
    lines: list[str] = []
    seen_dirs: set[str] = set()
    for f in sorted(files, key=lambda x: x.path):
        parts = f.path.split("/")
        for depth in range(len(parts) - 1):
            d = "/".join(parts[: depth + 1])
            if d not in seen_dirs:
                seen_dirs.add(d)
                lines.append(f"{'  ' * depth}{parts[depth]}/")
        lines.append(f"{'  ' * (len(parts) - 1)}{parts[-1]}")
    return "\n".join(lines)
