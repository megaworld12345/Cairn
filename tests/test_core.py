import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from cairn import colors, history, index, layout, mdhtml, search, textlogic


class IndexTests(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "A.md").write_text("# A\nsee [[B]], [[b|alias]], [[Ghost]] and [[sub/C#h]] #Tag")
        (self.d / "B.md").write_text("back to [[A]]")
        (self.d / "sub").mkdir()
        (self.d / "sub" / "C.md").write_text("```\n[[A]] #nottag\n```")
        (self.d / ".hidden").mkdir()
        (self.d / ".hidden" / "X.md").write_text("x")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_scan_and_build(self):
        dirs, files = index.scan(self.d, {})
        self.assertEqual([p.name for p in dirs], ["sub"])
        self.assertEqual(sorted(p.name for p in files), ["A.md", "B.md", "C.md"])
        idx = index.build(files)
        a = self.d / "A.md"
        self.assertEqual({p.name for p in idx.links[a]}, {"B.md", "C.md"})
        self.assertEqual(idx.ghosts[a], {"ghost"})
        self.assertEqual(idx.gnames["ghost"], "Ghost")
        self.assertEqual(idx.tags[a], {"tag"})
        self.assertEqual(idx.tags[self.d / "sub" / "C.md"], set())  # fenced code ignored

    def test_scan_reuses_cache(self):
        _, files = index.scan(self.d, {})
        _, again = index.scan(self.d, files)
        self.assertTrue(all(again[p] is files[p] for p in files))

    def test_frontmatter_tags_headings(self):
        t = "---\ntitle: X\ntags: [one, Two]\naliases:\n  - a\n---\n# H1\ntext\n```\n# not heading\n```\n## H2 ##\n"
        props, body, off = index.split_frontmatter(t)
        self.assertEqual(props["tags"], ["one", "Two"])
        self.assertEqual(props["aliases"], ["a"])
        self.assertEqual(off, 6)
        self.assertEqual(index.tags_of(t), {"one", "two"})
        self.assertEqual([(l, s, n) for l, s, n in index.headings(t)], [(1, "H1", 6), (2, "H2", 11)])

    def test_rewrite_links_keeps_prefix_anchor_alias_and_skips_code(self):
        t = "[[Old]] [[old|Alias]] [[dir/Old#Sec]] [[Other]]\n```\n[[Old]]\n```"
        out = index.rewrite_links(t, "old", "New")
        self.assertEqual(out.split("\n")[0], "[[New]] [[New|Alias]] [[dir/New#Sec]] [[Other]]")
        self.assertIn("[[Old]]", out.split("\n", 1)[1])

    def test_contexts(self):
        self.assertIn("see", index.link_context("- see [[Target]] now", "target"))
        self.assertEqual(index.mention_context("we talk about Target here", "target"), "we talk about Target here")
        self.assertEqual(index.mention_context("Targets plural", "target"), "")

    def test_fuzzy(self):
        self.assertIsNone(index.fuzzy("xyz", "Welcome"))
        self.assertGreater(index.fuzzy("wel", "Welcome"), index.fuzzy("wcm", "Welcome"))
        self.assertGreater(index.fuzzy("gv", "Graph view"), index.fuzzy("gv", "Lagging overview"))

    def test_mask_protects_code_and_math(self):
        t, saved = index.mask("a $x_1$ `[[c]]` $$\\begin{bmatrix}1\\\\2\\end{bmatrix}$$ cost $5 or $6")
        self.assertNotIn("x_1", t)
        self.assertIn("$5 or $6", t)
        self.assertEqual(index.unmask(t, saved), "a $x_1$ `[[c]]` $$\\begin{bmatrix}1\\\\2\\end{bmatrix}$$ cost $5 or $6")


class TextLogicTests(unittest.TestCase):
    def test_continue_list(self):
        self.assertEqual(textlogic.continue_list("- item"), ("insert", "- "))
        self.assertEqual(textlogic.continue_list("  9. item"), ("insert", "  10. "))
        self.assertEqual(textlogic.continue_list("- [x] done"), ("insert", "- [ ] "))
        self.assertEqual(textlogic.continue_list("> quote"), ("insert", "> "))
        self.assertEqual(textlogic.continue_list("- "), ("clear", ""))
        self.assertIsNone(textlogic.continue_list("plain"))

    def test_shift_and_wrap(self):
        self.assertEqual(textlogic.shift("x"), "    x")
        self.assertEqual(textlogic.shift("      x", out=True), "  x")
        self.assertEqual(textlogic.shift("\tx", out=True), "x")
        self.assertEqual(textlogic.toggle_wrap("hi", "**"), "**hi**")
        self.assertEqual(textlogic.toggle_wrap("**hi**", "**"), "hi")

    def test_templates_and_snippets(self):
        from datetime import datetime
        out = textlogic.fill_template("{{title}} {{date}} {{time}}", "N", datetime(2026, 1, 2, 3, 4))
        self.assertEqual(out, "N 2026-01-02 03:04")
        self.assertTrue(all(s.count("¦") <= 1 for _, s in textlogic.SNIPPETS))
        self.assertTrue(any("bmatrix" in s for _, s in textlogic.SNIPPETS))


class SearchTests(unittest.TestCase):
    docs = [("a.md", "Alpha", "the quick brown fox"), ("b.md", "Beta", "lazy dogs sleep"), ("c.md", "Fox notes", "nothing")]

    def check(self, s):
        hits = s.query("fox")
        self.assertEqual({h[0] for h in hits}, {"a.md", "c.md"})
        self.assertTrue(any(search.MARK_A in h[2] for h in hits if h[0] == "a.md"))
        self.assertEqual(s.query("qui")[0][0], "a.md")  # prefix
        s.put("b.md", "Beta", "now about foxes")
        self.assertIn("b.md", {h[0] for h in s.query("fox")})
        s.remove("a.md")
        self.assertNotIn("a.md", {h[0] for h in s.query("fox")})
        self.assertEqual(s.query("   "), [])

    def test_fts(self):
        s = search.SearchIndex(self.docs)
        self.assertTrue(s.fts)
        self.check(s)

    def test_fallback(self):
        s = search.SearchIndex(())
        s.fts, s.rows = False, {p: (t, b) for p, t, b in self.docs}
        self.check(s)


class LayoutTests(unittest.TestCase):
    def test_converges_and_separates(self):
        rng = np.random.default_rng(0)
        n = 60
        edges = sorted({tuple(sorted(rng.choice(n, 2, replace=False))) for _ in range(80)})
        L = layout.Layout(rng.normal(0, 100, (n, 2)), edges)
        while L.active:
            L.step()
        d = np.linalg.norm(L.pos[:, None] - L.pos[None], axis=2) + np.eye(n) * 1e9
        self.assertGreater(d.min(), 8)
        self.assertLess(np.abs(L.pos).max(), 3000)

    def test_grid_matches_exact(self):
        rng = np.random.default_rng(1)
        p = rng.normal(0, 400, (650, 2))
        L = layout.Layout(p, [])
        grid = L._repel(p)
        d = p[:, None] - p[None]
        r2 = (d * d).sum(2)
        w = np.where(r2 < layout.REACH ** 2, 1 / (r2 + 36), 0)
        exact = (d * w[:, :, None]).sum(1) * layout.REP
        np.testing.assert_allclose(grid, exact, rtol=1e-9, atol=1e-9)

    def test_big_graph_is_fast(self):
        rng = np.random.default_rng(2)
        L = layout.Layout(rng.normal(0, 800, (3000, 2)), [(i, (i * 7 + 3) % 3000) for i in range(3000)])
        t = time.time()
        for _ in range(5):
            L.step()
        self.assertLess((time.time() - t) / 5, 0.25)


class MarkdownTests(unittest.TestCase):
    DOC = (
        "---\ntitle: T\ntags: [a]\n---\n# H #tag\n\nInline $E = mc^2$ and $5 or $6, [[Other]] [[Ghost|g]]\n"
        "$$\n\\begin{bmatrix} a & b \\\\ c & d \\end{bmatrix}\n$$\ntext\n\\begin{cases} 1 & x>0 \\\\ 0 & x\\le 0 \\end{cases}\n\n"
        "> [!warning] Careful\n> body $a^2$\n\n- [x] done\n- [ ] todo\n\n~~s~~ ==m== H~2~O\n\n"
        "```python\nx = '$no$ [[nolink]]'\n```\n\n```mermaid\ngraph TD; A-->B;\n```\n"
    )

    def render(self, web=True, names=("other",)):
        return mdhtml.render(self.DOC, set(names), colors.DARK, web=web)

    def test_math_blocks_and_inline(self):
        h = self.render()
        self.assertEqual(h.count('class="arithmatex"'), 4)  # inline, bmatrix, cases, callout inline
        self.assertIn("bmatrix", h)
        self.assertIn("$5 or $6", h)

    def test_features(self):
        h = self.render()
        for needle in ('class="admonition warning"', 'type="checkbox"', "<mark>", "<del>", "<sub>", 'class="mermaid"',
                       'class="props"', 'href="wiki:Other"', 'wiki:Ghost'):
            self.assertIn(needle, h, needle)
        self.assertNotIn("wiki:nolink", h)

    def test_qt_fallback_has_no_scripts_or_inputs(self):
        h = self.render(web=False)
        self.assertNotIn("<input", h)
        self.assertNotIn("arithmatex", h)
        self.assertIn("☑", h)

    def test_page_loads_vendor_only_when_needed(self):
        vendor = Path(__file__).resolve().parent.parent / "vendor"
        pg = mdhtml.page(self.render(), colors.DARK, "Inter", "Mono", vendor)
        self.assertIn("katex.min.js", pg)
        self.assertIn("mermaid.min.js", pg)
        plain = mdhtml.page("<p>hi</p>", colors.DARK, "Inter", "Mono", vendor)
        self.assertNotIn("katex.min.js", plain)

    def test_images_resolve_relative_and_embed(self):
        d = Path(tempfile.mkdtemp())
        (d / "attachments").mkdir()
        (d / "attachments" / "pic one.png").write_bytes(b"x")
        h = mdhtml.render("![](attachments/pic%20one.png)\n\n![[pic one.png|120]]", set(), colors.DARK, base=d, root=d, web=True)
        self.assertEqual(h.count("file://"), 2)
        self.assertIn('width="120"', h)
        shutil.rmtree(d)

    @unittest.skipUnless(shutil.which("node") and (Path(__file__).resolve().parent.parent / "vendor/katex/katex.min.js").exists(),
                         "node not available")
    def test_all_math_parses_in_bundled_katex(self):
        import html as H, json, re
        h = self.render()
        items = []
        for m in re.finditer(r'<(span|div) class="arithmatex">(.*?)</\1>', h, re.S):
            t, disp = H.unescape(m.group(2)).strip(), m.group(1) == "div"
            if t.startswith("\\("):
                t, disp = t[2:-2], False
            elif t.startswith("\\["):
                t, disp = t[2:-2], True
            items.append([t, disp])
        js = ("const k=require(process.argv[1]);const L=JSON.parse(process.argv[2]);let bad=0;"
              "for(const [t,d] of L){try{k.renderToString(t,{displayMode:d,throwOnError:true,strict:'ignore'})}catch(e){bad++;console.log(t,e.message)}}"
              "process.exit(bad?1:0)")
        vendor = Path(__file__).resolve().parent.parent / "vendor/katex/katex.min.js"
        r = subprocess.run(["node", "-e", js, str(vendor), json.dumps(items)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.note = self.root / "n.md"

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_record_interval_dedupe_and_prune(self):
        self.assertIsNone(history.record(self.root, self.note, "  ", now=1000))
        self.assertIsNotNone(history.record(self.root, self.note, "v1", interval=300, now=1000))
        self.assertIsNone(history.record(self.root, self.note, "v2", interval=300, now=1100))   # too soon
        self.assertIsNone(history.record(self.root, self.note, "v1", interval=300, now=2000))   # unchanged
        self.assertIsNotNone(history.record(self.root, self.note, "v2", interval=300, now=2000))
        vs = history.versions(self.root, self.note)
        self.assertEqual([history.read(f) for _, f in vs], ["v2", "v1"])
        for i in range(history.KEEP + 10):
            history.record(self.root, self.note, f"x{i}", interval=0, now=3000 + i)
        self.assertEqual(len(history.versions(self.root, self.note)), history.KEEP)

    def test_move_and_purge(self):
        history.record(self.root, self.note, "v1", now=1000)
        new = self.root / "renamed.md"
        history.move(self.root, self.note, new)
        self.assertEqual(len(history.versions(self.root, new)), 1)
        self.assertEqual(history.versions(self.root, self.note), [])
        history.purge(self.root, new)
        self.assertEqual(history.versions(self.root, new), [])

    def test_diff_and_labels(self):
        d = history.diff("a\nb\nc", "a\nB\nc")
        self.assertIn(("-", "b"), d)
        self.assertIn(("+", "B"), d)
        now = time.time()
        self.assertEqual(history.group_label(now, now), "Today")
        self.assertEqual(history.group_label(now - 86400, now), "Yesterday")
        self.assertEqual(history.group_label(now - 3 * 86400, now), "Previous 7 days")
        self.assertEqual(history.ago(now - 120, now), "2 min ago")

    def test_palettes_have_same_keys(self):
        self.assertEqual(set(colors.DARK), set(colors.LIGHT))
        self.assertEqual(colors.DARK["accent"], "#22c55e")


if __name__ == "__main__":
    unittest.main()
