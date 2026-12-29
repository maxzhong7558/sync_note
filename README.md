# sync_note

Automatically enrich your Markdown knowledge base by generating `aliases` and `tags` for every note using a local LLM, then merging the results back into each note's YAML frontmatter.

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> 中文说明见 [README.zh-CN.md](README.zh-CN.md)

## What it does

`sync_note.py` walks a directory tree of Markdown notes (typically an [Obsidian](https://obsidian.md) vault), sends each note's title and a snippet of its content to a local LLM, and asks the model to suggest `aliases` (alternative search names) and `tags` (topic tags). It then merges those suggestions into each note's YAML frontmatter — without discarding metadata you have already written by hand.

## Features

- **Batch processing** — recursively scans a whole vault for `.md` files.
- **Local-first** — talks to any OpenAI-compatible endpoint (LM Studio, Ollama, vLLM, llama.cpp server, etc.).
- **Dry-run mode** — preview all suggestions before writing anything.
- **Retry on empty results** — retries when the model returns an empty answer.
- **Fallback rules** — if the model keeps failing, uses the note title as an alias and its parent folder name as a tag.
- **Non-destructive merge** — unions new suggestions with existing `aliases`/`tags` (sorted and deduplicated), so manual/historical tags are preserved.
- **Atomic writes** — writes to a temporary file and `os.replace()`s it, so a crash can't corrupt a note.
- **Colored console output** — colors are auto-disabled when output is redirected to a file.

## How it works

```
Scan vault (*.md)
   │
   ├─ Read frontmatter + body
   ├─ title = frontmatter.title or filename
   │
   ├─ Call LLM (title + first 1500 chars)
   │     ├─ OK      → parse JSON → { aliases, tags }
   │     └─ Empty   → retry (up to RETRY_TIMES)
   │                     └─ still empty → fallback rules
   │
   ├─ Merge with existing aliases/tags (union, sorted, deduplicated)
   │
   └─ Write (live) or preview (dry)
```

## Requirements

- Python 3.8+
- A running OpenAI-compatible LLM server (local or remote)

## Installation

```bash
git clone <your-repo-url>
cd <your-repo>

# create and activate a virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

pip install python-frontmatter openai
```

## Configuration

Edit the configuration block at the top of `sync_note.py`:

| Variable              | Description                                     | Default                        |
|-----------------------|-------------------------------------------------|--------------------------------|
| `OBSIDIAN_VAULT_PATH` | Root directory of your Markdown notes           | `/Users/mac/Downloads/Sample`   |
| `API_BASE_URL`        | OpenAI-compatible API base URL                  | `http://192.168.1.10:8000/v1`  |
| `API_KEY`             | API key for the endpoint                        | `api_key`                     |
| `MODEL_NAME`          | Model name to request                           | `gemma-4-12B`                  |
| `RUN_MODE`            | `"live"` to write, `"dry"` to preview only      | `"dry"`                        |
| `MAX_WIDTH`           | Console line width before wrapping              | `100`                          |
| `RETRY_TIMES`         | Total attempts when the model returns empty     | `2`                            |
| `USE_COLOR`           | Colored output (auto-detected from the TTY)     | `sys.stdout.isatty()`          |

## Usage

Run a **dry-run** first to preview the suggestions without touching any files:

```bash
python sync_note.py
```

Once you are happy with the output, set `RUN_MODE = "live"` and run again to write the metadata.

## Generation rules

The prompt asks the model to output JSON with these constraints:

- **aliases**: 1–5 alternative names people might search for; include the title itself if it is already clear; never empty.
- **tags**: 2–6 lowercase kebab-case topic tags (e.g. `macos`, `shell`, `deployment`); never empty.
- If the content is mostly code/commands, infer tags from the title.

Tags are normalized to lowercase, and spaces are replaced with hyphens.

## Notes & caveats

- **Back up your vault** (or keep it under git) before running in `live` mode.
- Configuration is hardcoded at the top of the file; it does not yet read environment variables or CLI arguments.
- The example values (`API_BASE_URL`, `API_KEY`, `MODEL_NAME`) are placeholders for a local setup — replace them with your own.

## Project structure

```
.
├── sync_note.py      # Main script
└── README.md         # This file
```

## License

Distributed under the MIT License — see [LICENSE](LICENSE) for details (add the file if you plan to publish).
