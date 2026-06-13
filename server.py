"""Flask backend for the Codebase Documentation Agent.

Serves the single-page frontend and exposes a streaming generation endpoint that
emits NDJSON progress events (one JSON object per line) as each file is
summarized, so the UI can show live progress. Reuses the doc_agent pipeline
unchanged.

Run:  python server.py     (then open http://localhost:8000)
Needs OPENAI_API_KEY in the environment or a local .env file.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv

# Load OPENAI_API_KEY from a local .env file if present (not automatic in Python).
load_dotenv()

from flask import Flask, Response, jsonify, request, send_from_directory, stream_with_context

from doc_agent import build_readme, summarize_file, walk_zip
from doc_agent.walker import project_tree

BASE = Path(__file__).parent
SAMPLE_ZIP = BASE / "sample_mini_project.zip"

app = Flask(__name__, static_folder=str(BASE / "static"), static_url_path="")


@app.get("/")
def index() -> Response:
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/health")
def health():
    return jsonify({"has_key": bool(os.getenv("OPENAI_API_KEY"))})


@app.post("/api/generate")
def generate() -> Response:
    """Stream NDJSON progress events while building the documentation."""
    has_key = bool(os.getenv("OPENAI_API_KEY"))

    # Read request inputs now, while we still have the request context.
    use_sample = request.form.get("sample") == "true"
    project_name = (request.form.get("project_name") or "").strip() or "Project"
    if use_sample:
        data = SAMPLE_ZIP.read_bytes() if SAMPLE_ZIP.exists() else None
    else:
        upload = request.files.get("file")
        data = upload.read() if upload else None

    def emit(obj: dict) -> str:
        return json.dumps(obj) + "\n"

    def stream():
        if not has_key:
            yield emit({"type": "error",
                        "message": "OPENAI_API_KEY is not set on the server."})
            return
        if data is None:
            yield emit({"type": "error", "message": "No .zip file received."})
            return

        try:
            files = walk_zip(data)
        except ValueError as exc:
            yield emit({"type": "error", "message": str(exc)})
            return

        yield emit({
            "type": "walk",
            "total": len(files),
            "paths": [f.path for f in files],
        })

        summaries = []
        for i, file in enumerate(files):
            try:
                summary = summarize_file(file)
            except Exception as exc:  # surface API/model errors to the client
                yield emit({"type": "error",
                            "message": f"Failed summarizing {file.path}: {exc}"})
                return
            summaries.append(summary)
            yield emit({
                "type": "progress",
                "index": i,
                "total": len(files),
                "file": {
                    "path": summary.path,
                    "language": summary.language,
                    "lines": summary.lines,
                    "chunks": summary.chunks,
                    "summary": summary.summary,
                },
            })

        yield emit({"type": "status", "message": "Synthesizing README"})
        try:
            readme = build_readme(project_name, files, summaries)
        except Exception as exc:
            yield emit({"type": "error",
                        "message": f"README build failed: {exc}"})
            return

        total_lines = sum(f.lines for f in files)
        chunked = sum(1 for s in summaries if s.chunks > 1)
        yield emit({
            "type": "done",
            "project_name": project_name,
            "readme": readme,
            "tree": project_tree(files),
            "stats": {
                "files": len(files),
                "lines": total_lines,
                "chunked": chunked,
                "summaries": len(summaries),
            },
        })

    return Response(
        stream_with_context(stream()),
        mimetype="application/x-ndjson",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"},
    )


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    print(f"\n  Codebase Documentation Agent running at http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, threaded=True, debug=False)
