"""Pure editing helpers (no Qt)."""
import re
from datetime import datetime

LIST = re.compile(r"^(\s*)((?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?|>\s?)(.*)$")


def continue_list(line):
    """Enter pressed at end of `line`: ('insert', prefix) | ('clear', '') | None."""
    m = LIST.match(line)
    if not m:
        return None
    indent, marker, rest = m.groups()
    if not rest.strip():
        return ("clear", "")
    num = re.match(r"(\d+)([.)])(\s+)", marker)
    nxt = f"{int(num.group(1)) + 1}{num.group(2)}{num.group(3)}" + marker[num.end():] if num else marker
    return ("insert", indent + re.sub(r"\[[xX]\]", "[ ]", nxt))


def is_list_line(line):
    return bool(LIST.match(line))


def shift(line, out=False, width=4):
    """Indent or outdent one line."""
    if not out:
        return " " * width + line
    if line.startswith("\t"):
        return line[1:]
    n = min(width, len(line) - len(line.lstrip(" ")))
    return line[n:]


def toggle_wrap(text, mark):
    """Wrap `text` in `mark`, or unwrap it if already wrapped."""
    k = len(mark)
    if len(text) >= 2 * k and text.startswith(mark) and text.endswith(mark):
        return text[k:-k]
    return mark + text + mark


def fill_template(text, title, now=None):
    now = now or datetime.now()
    return (text.replace("{{date}}", now.strftime("%Y-%m-%d")).replace("{{time}}", now.strftime("%H:%M"))
            .replace("{{title}}", title))


# ¦ marks where the cursor lands after inserting a snippet.
SNIPPETS = [
    ("Math: inline  $ … $", "$¦$"),
    ("Math: display block  $$ … $$", "$$\n¦\n$$\n"),
    ("Math: matrix 2×2", "$$\n\\begin{bmatrix}\n¦a & b \\\\\nc & d\n\\end{bmatrix}\n$$\n"),
    ("Math: matrix 3×3", "$$\n\\begin{pmatrix}\n¦a_{11} & a_{12} & a_{13} \\\\\na_{21} & a_{22} & a_{23} \\\\\na_{31} & a_{32} & a_{33}\n\\end{pmatrix}\n$$\n"),
    ("Math: determinant", "$$\n\\begin{vmatrix}\n¦a & b \\\\\nc & d\n\\end{vmatrix}\n$$\n"),
    ("Math: aligned equations", "$$\n\\begin{aligned}\n¦f(x) &= (x+1)^2 \\\\\n&= x^2 + 2x + 1\n\\end{aligned}\n$$\n"),
    ("Math: piecewise (cases)", "$$\nf(x) = \\begin{cases}\n¦x & x > 0 \\\\\n-x & \\text{otherwise}\n\\end{cases}\n$$\n"),
    ("Math: fraction", "\\frac{¦}{}"),
    ("Math: sum", "\\sum_{i=1}^{n} ¦"),
    ("Math: integral", "\\int_{a}^{b} ¦ \\, dx"),
    ("Insert callout", "> [!note] ¦Title\n> Text\n"),
    ("Insert table", "| Column 1 | Column 2 |\n|----------|----------|\n| ¦ |  |\n"),
    ("Insert task list", "- [ ] ¦\n- [ ] \n"),
    ("Insert Mermaid diagram", "```mermaid\ngraph TD\n    A[Start] --> B{Decision}\n    B -->|Yes| C[¦OK]\n    B -->|No| D[End]\n```\n"),
    ("Insert code block", "```¦\n\n```\n"),
]
