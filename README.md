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

**Knowledge base**
- **Graph view**: global or *local* (depth slider), filter box, ghost nodes for missing notes, colour by folder, drag nodes, zoom and pan
- Backlinks (with context), **unlinked mentions**, outline of headings, tags (inline `#tag` and frontmatter), outgoing links
- **Instant full-text search** (SQLite FTS5) with highlighted snippets
- Command palette (`Ctrl P`), daily notes, templates (`{{date}}`, `{{time}}`, `{{title}}`)

**History and file management**
- **History view**: every note grouped by Today / Yesterday / Previous 7 days / …, with hover buttons to rename or delete
- **Version history** for each note: automatic snapshots, diff view, restore or delete any version
- Rename (links in other notes are rewritten), duplicate, move (drag and drop), delete (to the system trash), multi-select
- Detects files changed outside Cairn and reloads them; atomic autosave

**Design**
- Minimal dark theme with a green accent (plus a light theme), crisp hierarchy, smooth animations, geometric logo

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
| `Ctrl J` | Backlinks and outline | `Ctrl \` | Toggle sidebar |
| `Ctrl Shift H` | Version history | `Ctrl ,` | Settings |
| `Ctrl O` | Switch vault | `Ctrl W` | Close tab |
| `Ctrl B` / `Ctrl I` | Bold / italic | `Ctrl+click` | Follow `[[link]]` |
| `Delete` | Delete selected note(s) | `F2` | Rename |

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
├── Journal/1987-07-27.md        # daily notes (folder configurable)
├── Templates/Daily.md           # templates (folder configurable)
├── attachments/                 # pasted images
└── .cairn/history/…             # automatic version snapshots (hidden)
```

Everything except `.cairn/` is ordinary Markdown and image files.

## Settings

Open with `Ctrl ,`: theme (dark / light), editor font size, autosave delay, version snapshot interval, daily-notes folder, templates folder, preview engine (`auto` / `web` / `text`) and whether deleted notes go to the trash. App state (open tabs, window size, last vault) is stored with `QSettings`.

## Project structure

| Path | Purpose |
|---|---|
| `main.py` | Entry point, crash logging, WebEngine self-test |
| `cairn/window.py` | Main window, tabs, commands, file actions |
| `cairn/explorer.py` | Sidebar (files, tags, history, search results) and the backlinks / outline panel |
| `cairn/editor.py` | Editor, highlighter, previews, note page |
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

## Known limitations

- Renaming a *folder* does not rewrite path-style links such as `[[folder/Note]]` (plain `[[Note]]` links keep working).
- Theme and preview engine changes apply after a restart or to notes opened afterwards.
- Without WebEngine the preview cannot render math or Mermaid.

## Credits

[PyQt6](https://www.riverbankcomputing.com/software/pyqt/), [NumPy](https://numpy.org/), [Python-Markdown](https://python-markdown.github.io/), [PyMdown Extensions](https://facelessuser.github.io/pymdown-extensions/), [Pygments](https://pygments.org/), [KaTeX](https://katex.org/) (MIT) and [Mermaid](https://mermaid.js.org/) (MIT) bundled in `vendor/`. Icon shapes are drawn in the style of [Lucide](https://lucide.dev/) (ISC); the GitHub mark is from Lucide.

## License

[MIT](LICENSE) © megaworld12345 — project home: <https://github.com/megaworld12345/Cairn>


with love

````markdown
 CCC                
C        ii         
C     aa    rrr nnn 
C    a a ii r   n  n
 CCC aaa ii r   n  n
````
