from pathlib import Path

NOTES = {
    "Welcome.md": r"""# Welcome to Cairn

Cairn is a **local-first** Markdown knowledge base. Every note is a plain `.md` file on your disk.

## Get started
- `Ctrl N` new note · `Ctrl K` search everything · `Ctrl P` command palette · `Ctrl G` [[Graph view]]
- Link notes with double brackets: [[Linking notes]], [[Projects/Roadmap]]
- The **History** view (left rail) lists all notes by date. Hover a row to rename or delete it
- Every note keeps automatic version history: use the clock button in the note header
- Math, matrices and diagrams work out of the box: see [[Math and diagrams]]

> [!tip] Callouts
> Start a quote with `[!tip]`, `[!warning]`, `[!note]` ... to get a callout. #knowledge

See also: [[Markdown cheatsheet]] and [[Future idea]] (not written yet; click it to create).
""",
    "Math and diagrams.md": r"""---
title: Math showcase
tags: [math, demo]
---
# Math and diagrams

Inline math: $E = mc^2$ and $\alpha + \beta = \gamma$. Prices like $5 or $6 stay plain text.

## Matrices
$$
A = \begin{bmatrix} a & b \\ c & d \end{bmatrix}, \qquad
\det A = \begin{vmatrix} a & b \\ c & d \end{vmatrix} = ad - bc
$$

$$
\mathbf{M} = \begin{pmatrix} 1 & 2 & 3 \\ 4 & 5 & 6 \\ 7 & 8 & 9 \end{pmatrix}
$$

## Equations
$$
\begin{aligned}
f(x) &= (x + 1)^2 \\
     &= x^2 + 2x + 1
\end{aligned}
$$

$$
\int_{-\infty}^{\infty} e^{-x^2}\,dx = \sqrt{\pi}
\qquad
\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}
$$

$$
|x| = \begin{cases} x & x \ge 0 \\ -x & x < 0 \end{cases}
$$

## Diagram
```mermaid
graph LR
    A[Idea] --> B[Note]
    B --> C{Linked?}
    C -->|yes| D[Graph]
    C -->|no| B
```

Use the command palette (`Ctrl P`) and type "matrix" to insert templates. Back to [[Welcome]].
""",
    "Linking notes.md": r"""# Linking notes

Use `[[Note name]]`, `[[Note name|custom label]]` or `[[Note#heading]]`.

Backlinks, unlinked mentions and the outline of this note appear in the right panel (`Ctrl J`).
Renaming a note rewrites the links that point to it.

Back to [[Welcome]] · Related: [[Graph view]] · [[Ideas/Zettelkasten]]
""",
    "Graph view.md": r"""# Graph view

The graph shows every note as a node and every `[[link]]` as an edge.

- Hover a node to highlight its neighbours; click to open
- **Local** shows only the notes around the current one (adjust depth)
- **Ghost nodes** show links to notes that do not exist yet
- **Folder colors** tints notes by their top-level folder

Start from [[Welcome]] or [[Linking notes]].
""",
    "Markdown cheatsheet.md": r"""# Markdown cheatsheet

**bold**, *italic*, ~~strike~~, ==highlight==, `inline code`, H~2~O, x^2^ and [a link](https://example.com).

## Lists
1. First
2. Second

- [x] Write a note
- [ ] Link it to [[Welcome]]

## Table
| Key | Action |
|:----|-------:|
| Ctrl N | New note |
| Ctrl P | Command palette |

## Code
```python
def hello():
    return "cairn"
```

Footnote reference[^1].

[^1]: Footnotes work too.
""",
    "Projects/Roadmap.md": r"""# Roadmap

#project #planning

- [x] Core editor
- [x] Graph view
- [ ] Plugins

Context: [[Welcome]], [[Ideas/Zettelkasten]], [[Journal/2025-01-01]]
""",
    "Ideas/Zettelkasten.md": r"""# Zettelkasten

Small, atomic notes connected by links. See [[Linking notes]] and [[Projects/Roadmap]].
""",
    "Journal/2025-01-01.md": r"""# 2025-01-01

Started using Cairn. First goals live in [[Projects/Roadmap]].
""",
    "Templates/Daily.md": "# {{date}}\n\n## Plan\n- [ ] \n\n## Notes\n\n",
}


def ensure_vault(root: Path):
    if root.exists():
        return
    for rel, text in NOTES.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, "utf-8")
