import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from check_json import check_file, main, strip_jsonc_comments


class CheckJSONCommentsTest(unittest.TestCase):
    def check_markdown(self, text: str, newline: str = "\n") -> list[str]:
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "example.md"
            page.write_bytes(newline.join(text.split("\n")).encode("utf-8"))
            return check_file(page)

    def test_json_fence_styles_and_vitepress_options(self):
        for opening, closing in (
            ("~~~json", "~~~"),
            ("~~~JSON", "~~~"),
            ("~~~~ jsonc", "~~~~~"),
            ("````json", "````"),
            ("   ``` json{1,3}", "   ````  "),
            ("```jsonc:line-numbers [test]", "```"),
        ):
            with self.subTest(opening=opening):
                errors = self.check_markdown(f"{opening}\n[1,]\n{closing}\n", "\r\n")
                self.assertEqual(len(errors), 1)
                self.assertIn("example.md:1  ", errors[0])

    def test_only_matching_fence_closes_the_block(self):
        page = (
            "````md\n"
            "```json\n[1,]\n```\n"
            "~~~\n"
            "````\n"
            "~~~json\n[2,]\n~~~\n"
        )
        errors = self.check_markdown(page)
        self.assertEqual(len(errors), 1)
        self.assertIn("example.md:7  ", errors[0])

    def test_unrelated_language_prefixes_are_ignored(self):
        for language in ("json5", "jsonl", "json-schema"):
            with self.subTest(language=language):
                self.assertEqual(self.check_markdown(f"```{language}\n[1,]\n```\n"), [])

    def test_unclosed_json_block_ends_at_eof(self):
        errors = self.check_markdown("~~~json\n[1,]")
        self.assertEqual(len(errors), 1)
        self.assertIn("example.md:1  ", errors[0])

    def test_command_checks_tilde_only_page(self):
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "example.md"
            page.write_text("~~~json\n[1,]\n~~~\n", encoding="utf-8")
            with patch.object(Path, "cwd", return_value=page.parent):
                with redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(main(), 1)
            self.assertIn("example.md:1  ", output.getvalue())

    def test_markdown_accepts_multiline_and_inline_comments(self):
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=newline):
                page = (
                    "```jsonc\n"
                    "{\n"
                    '  /* Comments can contain " and //\n'
                    "     and span lines. */\n"
                    '  "enabled" /* note */ : true, // keep line comments\n'
                    '  "count": 1 // [!code highlight]\n'
                    "}\n"
                    "```\n"
                )
                self.assertEqual(self.check_markdown(page, newline), [])

    def test_comment_markers_in_strings_are_unchanged(self):
        values = ["https://example.com/a/*literal*/", 'a"//"b', "trailing \\"]
        fragment = f'[/* before */ {", ".join(map(json.dumps, values))}] // after'
        self.assertEqual(json.loads(strip_jsonc_comments(fragment)), values)

    def test_comment_removal_preserves_error_positions(self):
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=newline):
                fragment = "/* first" + newline + 'second */ {"value": typo}'
                cleaned = strip_jsonc_comments(fragment)
                self.assertEqual(len(cleaned), len(fragment))
                self.assertEqual(cleaned.splitlines(keepends=True)[0], " " * 8 + newline)
                with self.assertRaises(json.JSONDecodeError) as error:
                    json.loads(cleaned)
                self.assertEqual(error.exception.pos, fragment.index("typo"))
                self.assertEqual(error.exception.lineno, 2)

    def test_block_comment_does_not_join_numbers(self):
        with self.assertRaises(json.JSONDecodeError):
            json.loads(strip_jsonc_comments("[1/* comment */2]"))

    def test_reports_unterminated_comment_and_continues_checking(self):
        page = (
            "```jsonc\n"
            "{} /* unfinished\n"
            "```\n\n"
            "```json\n"
            '{"invalid": }\n'
            "```\n"
        )
        errors = self.check_markdown(page)
        self.assertEqual(len(errors), 2)
        self.assertIn("example.md:1  Unterminated block comment", errors[0])
        self.assertIn("example.md:5  Expecting value", errors[1])


if __name__ == "__main__":
    unittest.main()
