<p align="center">
  <img src="assets/cairn-256.png" width="128" alt="Cairn logo">
</p>

<h1 align="center">Cairn</h1>

<p align="center">
  <b>Local-first Markdown notes with links, a graph, math and version history.</b><br>
  A fast, dark-and-green desktop knowledge base for Windows, macOS and Linux, built with Python and PyQt6.
</p>

<p align="center">
  <a href="https://github.com/megaworld12345/Cairn"><img alt="GitHub" src="https://img.shields.io/badge/GitHub-megaworld12345%2FCairn-22c55e?logo=github&logoColor=white"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-22c55e">
  <img alt="PyQt6" src="https://img.shields.io/badge/PyQt6-6.5%2B-22c55e">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-22c55e">
</p>

---

Your notes are plain `.md` files in a folder (a *vault*). Nothing is locked in: open the same folder with any editor, sync it with any tool, keep it in Git.

## Features

**Writing**
- Markdown editor with syntax highlighting, **live preview**, split / editor-only / preview-only modes and synced scrolling
- **Math**: inline `$…$`, display `$$…$$`, **matrices** (`bmatrix`, `pmatrix`, `vmatrix`), `aligned`, `cases` and more, rendered with bundled KaTeX (works offline)
- **Mermaid** diagrams, Obsidian-style **callouts** (`> [!tip]`), task lists, tables, footnotes, `==highlight==`, `~~strike~~`, syntax-highlighted code
- `[[Wiki links]]` with `[[Note|alias]]` and `[[Note#heading]]`, autocomplete when you type `[[`, Ctrl+click to follow, click an unresolved link to create the note
- Auto-continuing lists, Tab / Shift+Tab indent, `Ctrl B` / `Ctrl I`, paste images straight from the clipboard, YAML frontmatter

**AI assistant** (`Ctrl L`)
- A side panel with streaming answers, a pulsing "thinking" indicator, a sweeping glow bar and a smooth typewriter effect
- Works with **ChatGPT (OpenAI)**, **Claude (Anthropic)**, **Gemini**, **Groq**, **OpenRouter**, or any OpenAI-compatible server, including **local models** through Ollama or LM Studio (no key, nothing leaves your computer)
- One-click actions on the selection or the whole note: continue writing, improve, fix grammar, make shorter, summarize, outline, table, explain, translate. Also in the editor's right-click menu and the command palette
- **Search my notes**: the question is matched against your vault locally and the best excerpts are sent as context; answers cite them as clickable `[[links]]`
- Insert, replace, append, copy or save any answer as a new note; stop or regenerate at any time. Answers can contain LaTeX, matrices and Mermaid, which render once inserted into a note

**Knowledge base**
- **Graph view**: global or *local* (depth slider), filter box, ghost nodes for missing notes, colour by folder, drag nodes, zoom and pan
- Backlinks (with context), **unlinked mentions**, outline of headings, tags (inline `#tag` and frontmatter), outgoing links
- **Instant full-text search** (SQLite FTS5) with highlighted snippets
- Command palette (`Ctrl P`), daily notes, templates (`{{date}}`, `{{time}}`, `{{title}}`)

**History and file management**
- **History view**: every note grouped by Today / Yesterday / Previous 7 days / …, with hover buttons to rename or delete
- **Version history** for each note: automatic snapshots, diff view, restore or delete any version
- **Create from the file tree**: the New note / New folder buttons (or right-click → New note) add a row where you type the name. Enter creates it, Esc cancels. Type `Projects/Ideas/Plan` to create nested folders and the note in one step; the `.md` extension is optional
- ⋯ menu in the Files view: new note from a template, expand / collapse all, sort files (name or modified date), refresh, show in file manager
- Rename in place with `F2` (links in other notes are rewritten), duplicate, move (drag and drop), delete (to the system trash), multi-select
- Detects files changed outside Cairn and reloads them; atomic autosave

**Vaults**
- Open any folder as a vault, create a new one (with or without sample notes), and switch between recent vaults from the sidebar footer, `Ctrl O`, the command palette or the start screen
- Manage vaults in one dialog: open, remove from the list, show in the file manager

**Design**
- Minimal dark theme with a green accent, a light theme, and six accent colours (green, emerald, blue, violet, rose, orange); crisp hierarchy, smooth animations, geometric logo

## Quick start

Requires **Python 3.10+**.

```bash
git clone https://github.com/megaworld12345/Cairn.git
cd Cairn
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
python main.py                 # or: python main.py /path/to/your/vault
```

On first launch Cairn creates a sample vault in your home folder (`~/Cairn Vault`) with a few linked notes, a math showcase and a daily-note template. Use **Switch vault** (`Ctrl O`) to open any folder of Markdown files.

> **Full preview (math, diagrams)** needs `PyQt6-WebEngine`, which is included in `requirements.txt`. Cairn tests it in a separate process at startup and uses it only if the test passes; otherwise you get the basic preview. See [Troubleshooting](#troubleshooting).

## Keyboard shortcuts

| Shortcut | Action | Shortcut | Action |
|---|---|---|---|
| `Ctrl N` | New note | `Ctrl P` | Command palette |
| `Ctrl K` | Search all notes | `Ctrl G` | Graph view |
| `Ctrl D` | Daily note | `Ctrl E` | Cycle editor / split / preview |
| `Ctrl L` | AI assistant |
| `Ctrl J` | Backlinks and outline | `Ctrl \` | Toggle sidebar |
| `Ctrl Shift H` | Version history | `Ctrl ,` | Settings |
| `Ctrl O` | Vaults: open / create / switch | `Ctrl W` | Close tab |
| `Ctrl B` / `Ctrl I` | Bold / italic | `Ctrl+click` | Follow `[[link]]` |
| `Delete` | Delete selected note(s) | `F2` | Rename in place |

## Math and Markdown examples

````markdown
Inline math: $E = mc^2$. Prices like $5 or $6 stay plain text.

$$
A = \begin{bmatrix} a & b \\ c & d \end{bmatrix}, \qquad
\det A = \begin{vmatrix} a & b \\ c & d \end{vmatrix}
$$

> [!warning] Heads up
> Callouts support **Markdown** and $math$.

```mermaid
graph LR
    A[Idea] --> B[Note] --> C{Linked?}
```
````

Open the command palette and type *matrix*, *callout* or *mermaid* to insert ready-made snippets.

## Vault layout

```
My Vault/
├── Welcome.md
├── Projects/Roadmap.md
├── Journal/2026-01-01.md        # daily notes (folder configurable)
├── Templates/Daily.md           # templates (folder configurable)
├── attachments/                 # pasted images
└── .cairn/history/…             # automatic version snapshots (hidden)
```

Everything except `.cairn/` is ordinary Markdown and image files.

## Settings

Open with `Ctrl ,`. Sections:

| Section | Options |
|---|---|
| **General** | restore open tabs, confirm before deleting, move deleted notes to the trash, default view (split / editor / preview) |
| **Editor** | font size, reading width, autosave delay, continue lists on Enter, auto-close `[[` links |
| **AI assistant** | provider, API key, model (with a refresh-list button), base URL, connection test, creativity, answer length, memory, default context switches, system prompt |
| **Files & notes** | where new notes go, daily-notes folder, templates folder, attachments folder, version history on/off, snapshot interval, versions kept per note |
| **Appearance** | theme (dark / light), accent colour, preview engine (`auto` / `web` / `text`) |
| **Vault** | current vault and stats, open / create / manage vaults, show in file manager, rebuild index, clear version history |
| **About** | version, link to GitHub, log folder |

Most options apply immediately; theme, accent colour and preview engine apply after a restart. *Reset to defaults* restores every option (press Save to keep it). App state (open tabs, window size, recent vaults) is stored with `QSettings`.

## Project structure

| Path | Purpose |
|---|---|
| `main.py` | Entry point, crash logging, WebEngine self-test |
| `cairn/window.py` | Main window, tabs, commands, vault switching, file actions |
| `cairn/vaultdlg.py`, `settingsdlg.py`, `commandbar.py`, `historydlg.py` | Vault manager, settings, command palette, version history dialogs |
| `cairn/explorer.py` | Sidebar (files, tags, history, search results) and the backlinks / outline panel |
| `cairn/editor.py` | Editor, highlighter, previews, note page |
| `cairn/ai.py`, `aipanel.py` | AI provider layer (streaming, retrieval, prompts; no Qt) and the assistant panel |
| `cairn/graph.py`, `layout.py` | Graph view and force-directed layout (NumPy, grid-accelerated) |
| `cairn/vault.py` | Vault state, async I/O, file watching, rename / move / delete |
| `cairn/index.py`, `search.py`, `history.py`, `textlogic.py`, `mdhtml.py` | Pure-Python core (no Qt): link index, FTS search, versions, editing helpers, Markdown rendering |
| `cairn/theme.py`, `colors.py`, `styles.qss` | Design system and stylesheet (tokens) |
| `vendor/` | Bundled KaTeX and Mermaid (MIT) |
| `tests/` | Unit tests for the core |

## Development

```bash
python -m unittest discover -s tests      # core logic tests (no GUI needed)
python tools/screenshot.py dark           # render the main views to ./shots
pip install -r requirements-dev.txt
python build.py                           # standalone app via PyInstaller (dist/)
```

A GitHub Actions workflow (`.github/workflows/build.yml`) runs the tests and builds on Windows, macOS and Linux.

## Troubleshooting

- **Logs:** errors, Qt messages and native crashes are written to `~/.cairn/cairn.log` (Windows: `C:\Users\<you>\.cairn\cairn.log`).
- **Math shows as plain text:** the full preview is not active. Install `PyQt6-WebEngine` (`pip install PyQt6-WebEngine`), restart, and wait for the status-bar message *"Full preview … is ready"*, or choose `web` under Settings → Preview engine.
- **The full preview crashed:** Cairn switches to the basic preview on the next start and tells you so. Moving the project to a path without non-ASCII characters often helps on Windows.
- **Reset settings:** delete the `Cairn` entry in the Windows registry (`HKEY_CURRENT_USER\Software\Cairn`) or the equivalent `QSettings` file on your OS.

## AI assistant: setup and privacy

1. Open **Settings → AI assistant**, pick a provider, paste your API key and press **Test connection** (or choose Ollama / LM Studio for a local model).
2. Press `Ctrl L`, then ask a question or use a quick action.

Your API key is stored on this computer in the app settings (not encrypted); alternatively leave it empty and set an environment variable such as `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`. With a hosted provider, your request plus the context you enable (current note, selected text, excerpts of found notes) is sent to that provider; the two switches above the input control this. Nothing is sent until you ask.

## Known limitations

- Renaming a *folder* does not rewrite path-style links such as `[[folder/Note]]` (plain `[[Note]]` links keep working).
- Theme and preview engine changes apply after a restart or to notes opened afterwards.
- Without WebEngine the preview cannot render math or Mermaid (the assistant panel always shows math as plain LaTeX).
- Retrieval for "Search my notes" is keyword based (SQLite FTS5), not semantic.

## Credits

[PyQt6](https://www.riverbankcomputing.com/software/pyqt/), [NumPy](https://numpy.org/), [Python-Markdown](https://python-markdown.github.io/), [PyMdown Extensions](https://facelessuser.github.io/pymdown-extensions/), [Pygments](https://pygments.org/), [KaTeX](https://katex.org/) (MIT) and [Mermaid](https://mermaid.js.org/) (MIT) bundled in `vendor/`. Icon shapes are drawn in the style of [Lucide](https://lucide.dev/) (ISC); the GitHub mark is from Lucide.

## License

[MIT](LICENSE) © megaworld12345 — project home: <https://github.com/megaworld12345/Cairn>
