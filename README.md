# Codebase Documentation Agent

An AI agent that turns a zipped codebase into a clear, structured `README` you
can download. Upload a `.zip` of a project, and the agent walks every source
file, summarizes each file's purpose and key functions, then synthesizes a full
project README with **Overview**, **Setup**, **Project Structure**, and **Usage**.

It ships with a custom, animated single-page web app: drag-and-drop upload,
**live streaming progress** (each file lights up as it is summarized), per-file
summaries in expandable cards, and a generated README with copy and download.

Built with **LangChain** + **OpenAI (`gpt-4o-mini`)** on a **Flask** backend.

---

## Table of contents

- [Features](#features)
- [How it works](#how-it-works)
- [Tech stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Running the app](#running-the-app)
- [Using it](#using-it)
- [Project structure](#project-structure)
- [API reference](#api-reference)
- [Sample project](#sample-project)
- [Notes and limitations](#notes-and-limitations)
- [Troubleshooting](#troubleshooting)
- [License](#license)

---

## Features

- **Zip upload** of any small codebase (drag-and-drop or browse).
- **Per-file summaries** describing each file's purpose and its key functions or
  classes, shown in smooth expandable cards.
- **Generated README** covering Overview, Setup, Project Structure, and Usage,
  with one-click **copy** and **download** as `README.md`.
- **Live streaming progress**: the server streams events file-by-file, so you
  watch the agent work in real time instead of staring at a spinner.
- **Smart file walking**: finds readable source and config files and skips
  `node_modules`, `.git`, build output, and binaries automatically.
- **Large-file chunking**: big files are split on code boundaries, summarized in
  parts, then folded back into one coherent summary (a map-reduce approach) so
  they stay within the model's budget.
- **Polished UI**: animated motion graphics, scroll reveals, animated counters,
  a single-accent dark theme, full responsive layout, and
  `prefers-reduced-motion` support. No frontend build step and no external JS
  libraries.

## How it works

The pipeline runs in four stages:

1. **Upload** — you send a `.zip`. It is processed entirely in memory; nothing is
   stored after the request.
2. **Walk** — the archive is unzipped and readable source files are collected
   (`walker.py`). Junk directories and binaries are skipped.
3. **Summarize** — each file is summarized by `gpt-4o-mini` (`summarizer.py`).
   Files larger than the chunk threshold are split first (`chunking.py`), each
   chunk is summarized, and the notes are merged into one file summary.
4. **Synthesize** — all file summaries plus the project tree are passed to a
   final chain (`readme_builder.py`) that writes the complete README.

Each model call is a standard LangChain `ChatOpenAI` chain expressed with LCEL
(`prompt | llm | parser`). The `/api/generate` endpoint runs the whole pipeline
inside a streaming generator and emits one JSON event per line (NDJSON), which
the frontend reads incrementally to update the UI live.

## Tech stack

| Layer      | Technology                                             |
| ---------- | ------------------------------------------------------ |
| LLM        | OpenAI `gpt-4o-mini`                                    |
| Orchestration | LangChain (`langchain`, `langchain-openai`, `langchain-text-splitters`) |
| Backend    | Flask (streaming NDJSON endpoint)                      |
| Frontend   | Vanilla HTML, CSS, and JavaScript (no build step)      |
| Config     | `python-dotenv` for loading `OPENAI_API_KEY`           |

## Prerequisites

- **Python 3.10 or newer**
- An **OpenAI API key** with access to `gpt-4o-mini`
  (create one at https://platform.openai.com/api-keys)

## Installation

```bash
# 1. Clone the repository
git clone https://github.com/Srikar131/Codebase-Documentation-Agent.git
cd Codebase-Documentation-Agent

# 2. (Recommended) create and activate a virtual environment
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

## Configuration

The server reads your OpenAI key from the `OPENAI_API_KEY` environment variable.
The easiest way is a local `.env` file (it is loaded automatically and is
git-ignored, so your key is never committed):

```bash
cp .env.example .env
```

Then edit `.env` and set your key:

```env
OPENAI_API_KEY=sk-...
```

Alternatively, set it directly for the current shell session:

```powershell
# PowerShell
$env:OPENAI_API_KEY = "sk-..."
```

```bash
# macOS / Linux
export OPENAI_API_KEY=sk-...
```

## Running the app

```bash
python server.py
```

Open **http://localhost:8000** in your browser. To use a different port, set
`PORT` (for example `PORT=5000 python server.py`).

## Using it

1. **Drop a `.zip`** of a codebase onto the upload area, or click **browse**.
   You can also click **Use sample project** to try the bundled example.
2. Optionally edit the **Project name** (used as the README title).
3. Click **Generate documentation** and watch each file get summarized live.
4. Expand any file to read its summary.
5. **Copy** the generated README or **Download .md**.

## Project structure

```
Codebase-Documentation-Agent/
├── server.py                  # Flask app: serves the UI + streaming /api/generate
├── doc_agent/                 # The documentation agent (framework-agnostic)
│   ├── walker.py              # Unzips and collects readable source files
│   ├── chunking.py            # Splits large files on code boundaries
│   ├── summarizer.py          # Per-file summaries (map-reduce for big files)
│   └── readme_builder.py      # Synthesizes the final README from summaries
├── static/                    # Frontend (no build step)
│   ├── index.html             # Single-page UI
│   ├── css/styles.css         # Dark, single-accent design system + animations
│   └── js/app.js              # Canvas backdrop, streaming client, rendering
├── sample_project/            # Source of the bundled sample (a CLI expense tracker)
├── sample_mini_project.zip    # Zipped sample to try the agent end to end
├── requirements.txt
├── .env.example               # Copy to .env and add your key
└── README.md
```

## API reference

### `GET /api/health`

Returns whether the server has an API key configured.

```json
{ "has_key": true }
```

### `POST /api/generate`

Runs the pipeline and **streams** NDJSON (one JSON object per line).

**Form fields**

- `file` — the uploaded `.zip` (omit when using the sample)
- `sample` — set to `true` to use the bundled sample project
- `project_name` — the README title

**Event types streamed back**

| `type`     | Payload                                                        |
| ---------- | ------------------------------------------------------------- |
| `walk`     | `total` and `paths` of the files found                        |
| `progress` | per-file: `index`, `total`, and the file's summary object     |
| `status`   | a status message (e.g. synthesizing the README)               |
| `done`     | `project_name`, `readme`, `tree`, and `stats`                 |
| `error`    | a human-readable `message` if something fails                 |

## Sample project

`sample_mini_project.zip` contains a tiny command-line **expense tracker**:

```
expense_tracker/
  __init__.py
  models.py      # Expense domain model
  storage.py     # JSON-file persistence
  reports.py     # totals and category/monthly aggregations
  cli.py         # argparse command-line interface
tests/
  test_reports.py
pyproject.toml
```

Click **Use sample project** in the UI to generate a README for it in seconds.

## Notes and limitations

- Designed for **small codebases**. Very large repositories will be slower and
  use more tokens.
- Files larger than **200 KB** and recognized binaries are skipped.
- Per-file summarization runs sequentially; a small project completes in well
  under a minute.
- Generation uses the OpenAI API and will consume tokens on your account.
- Nothing is persisted: each uploaded archive is processed in memory per request.

## Troubleshooting

- **"API key not set"** in the header — make sure `.env` exists with
  `OPENAI_API_KEY=...`, or that the variable is exported in your shell, then
  restart the server.
- **`401`/auth errors during generation** — your key is invalid or lacks access
  to `gpt-4o-mini`. Verify it at the OpenAI dashboard.
- **Port already in use** — run with a different port: `PORT=5000 python server.py`.

## License

Released under the MIT License. See `LICENSE` if present, or add one to suit your
needs.
