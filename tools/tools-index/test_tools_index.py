"""Tests for tools_index. Run: python3 -m unittest -v"""

import unittest
from datetime import date

from tools_index import (
    Entry,
    IndexRefusal,
    check_index,
    parse_entry,
    relative_link,
    render,
    tools_from_tree,
    validate,
)

TODAY = date(2026, 12, 30)
TREE = [
    "README.md",
    "docs/tools-index.md",
    "tools/alpha-check/README.md",
    "tools/alpha-check/alpha.py",
    "tools/beta-tool/README.md",
    "tools/tools-index/README.md",
    "tools/tools-index/tools_index.py",
]


def entry(name="alpha-check", **overrides):
    raw = {
        "name": name,
        "summary": "Checks alpha values before anyone acts on them.",
        "category": "onchain",
        "added": "2026-12-01",
    }
    raw.update(overrides)
    return parse_entry(raw, TODAY)


def full_entries():
    return [
        entry("alpha-check"),
        entry("beta-tool", category="campaign"),
        entry("tools-index", category="reporting"),
    ]


class TreeTests(unittest.TestCase):
    def test_derives_tools_and_readmes(self):
        tools = tools_from_tree(TREE)
        self.assertEqual(
            tools, {"alpha-check": True, "beta-tool": True, "tools-index": True}
        )

    def test_missing_readme_flagged(self):
        tools = tools_from_tree(["tools/no-docs/tool.py"])
        self.assertEqual(tools, {"no-docs": False})

    def test_no_tools_refuses(self):
        with self.assertRaises(IndexRefusal) as ctx:
            tools_from_tree(["README.md", "docs/guide.md"])
        self.assertEqual(ctx.exception.code, "NO_TOOLS")

    def test_non_kebab_directory_ignored(self):
        tools = tools_from_tree(["tools/Bad_Name/x.py", "tools/good-one/README.md"])
        self.assertEqual(list(tools), ["good-one"])


class EntryTests(unittest.TestCase):
    def assert_refusal(self, code, **overrides):
        with self.assertRaises(IndexRefusal) as ctx:
            entry(**overrides)
        self.assertEqual(ctx.exception.code, code)

    def test_valid_entry(self):
        e = entry()
        self.assertEqual(e.added, date(2026, 12, 1))

    def test_unknown_field(self):
        self.assert_refusal("UNKNOWN_FIELD", url="https://example.org")

    def test_missing_field(self):
        raw = {"name": "alpha-check", "summary": "x" * 30, "category": "onchain"}
        with self.assertRaises(IndexRefusal) as ctx:
            parse_entry(raw, TODAY)
        self.assertEqual(ctx.exception.code, "MISSING_FIELD")

    def test_invalid_name(self):
        with self.assertRaises(IndexRefusal) as ctx:
            entry("Alpha_Check")
        self.assertEqual(ctx.exception.code, "INVALID_NAME")

    def test_invalid_category(self):
        self.assert_refusal("INVALID_CATEGORY", category="misc")

    def test_summary_too_short(self):
        self.assert_refusal("SUMMARY_TOO_SHORT", summary="Checks alpha.")

    def test_summary_too_long(self):
        self.assert_refusal("SUMMARY_TOO_LONG", summary="word " * 60)

    def test_placeholder_summary(self):
        self.assert_refusal(
            "PLACEHOLDER", summary="TODO: describe this tool properly later on."
        )

    def test_link_injection(self):
        self.assert_refusal(
            "LINK_INJECTION",
            summary="Checks alpha, see [docs](https://example.org) for more.",
        )

    def test_invalid_date(self):
        self.assert_refusal("INVALID_DATE", added="01/12/2026")

    def test_future_date(self):
        self.assert_refusal("FUTURE_DATE", added="2027-01-01")

    def test_whitespace_collapsed(self):
        e = entry(summary="Checks   alpha\n values before anyone acts.")
        self.assertEqual(e.summary, "Checks alpha values before anyone acts.")


class ValidateTests(unittest.TestCase):
    def test_exact_match_passes(self):
        validate(full_entries(), tools_from_tree(TREE))

    def test_unknown_tool_refuses(self):
        entries = full_entries() + [entry("ghost-tool")]
        with self.assertRaises(IndexRefusal) as ctx:
            validate(entries, tools_from_tree(TREE))
        self.assertEqual(ctx.exception.code, "UNKNOWN_TOOL")

    def test_missing_tool_refuses(self):
        with self.assertRaises(IndexRefusal) as ctx:
            validate(full_entries()[:2], tools_from_tree(TREE))
        self.assertEqual(ctx.exception.code, "MISSING_TOOL")
        self.assertIn("tools-index", ctx.exception.detail)

    def test_duplicate_entry_refuses(self):
        entries = full_entries() + [entry("alpha-check")]
        with self.assertRaises(IndexRefusal) as ctx:
            validate(entries, tools_from_tree(TREE))
        self.assertEqual(ctx.exception.code, "DUPLICATE_ENTRY")

    def test_readme_missing_refuses(self):
        tree = tools_from_tree(["tools/alpha-check/alpha.py"])
        with self.assertRaises(IndexRefusal) as ctx:
            validate([entry("alpha-check")], tree)
        self.assertEqual(ctx.exception.code, "README_MISSING")


class RenderAndCheckTests(unittest.TestCase):
    def test_relative_links(self):
        self.assertEqual(relative_link("docs", "alpha-check"), "../tools/alpha-check/")
        self.assertEqual(
            relative_link("docs/weekly", "alpha-check"), "../../tools/alpha-check/"
        )
        self.assertEqual(relative_link(".", "alpha-check"), "tools/alpha-check/")

    def test_render_groups_and_sorts(self):
        text = render(list(reversed(full_entries())), TODAY)
        self.assertIn("3 tools", text)
        self.assertLess(text.index("## On-chain checks"), text.index("## Campaign"))
        self.assertIn("[alpha-check](../tools/alpha-check/)", text)
        self.assertIn("| 2026-12-01 |", text)

    def test_render_escapes_pipes(self):
        entries = full_entries()
        entries[0] = Entry(
            "alpha-check", "Checks a | b before anyone acts on them.",
            "onchain", date(2026, 12, 1),
        )
        self.assertIn("a \\| b", render(entries, TODAY))

    def test_rendered_index_passes_own_check(self):
        check_index(render(full_entries(), TODAY), tools_from_tree(TREE))

    def test_check_catches_dead_link(self):
        text = render(full_entries(), TODAY).replace("beta-tool", "gone-tool")
        with self.assertRaises(IndexRefusal) as ctx:
            check_index(text, tools_from_tree(TREE))
        self.assertEqual(ctx.exception.code, "UNKNOWN_TOOL")

    def test_check_catches_missing_tool(self):
        text = render(full_entries(), TODAY)
        text = "\n".join(l for l in text.splitlines() if "beta-tool" not in l)
        with self.assertRaises(IndexRefusal) as ctx:
            check_index(text, tools_from_tree(TREE))
        self.assertEqual(ctx.exception.code, "MISSING_TOOL")

    def test_check_catches_duplicate_link(self):
        text = render(full_entries(), TODAY)
        text += "\n[alpha again](../tools/alpha-check/)\n"
        with self.assertRaises(IndexRefusal) as ctx:
            check_index(text, tools_from_tree(TREE))
        self.assertEqual(ctx.exception.code, "DUPLICATE_ENTRY")


if __name__ == "__main__":
    unittest.main()
