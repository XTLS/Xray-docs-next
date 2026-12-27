# Validate that all ```json code blocks contain valid JSONC (JSON with comments).
import json
import re
import sys
from pathlib import Path

CODEBLOCK_START = re.compile(r"^```json\w*")
CODEBLOCK_END = re.compile(r"^```\s*$")
VITEPRESS_ANNOTATION = re.compile(r"\[!code [^\]]*\]")
LINE_END = re.compile(r"[\r\n]")
COMMENT_CHAR = re.compile(r"[^\r\n]")


def strip_jsonc_comments(text: str) -> str:
    result = list(text)
    in_string = False
    offset = 0

    while offset < len(text):
        char = text[offset]
        if in_string:
            if char == "\\":
                offset += 2
                continue
            if char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char == "/":
            if text.startswith("//", offset):
                newline = LINE_END.search(text, offset + 2)
                end = newline.start() if newline else len(text)
            elif text.startswith("/*", offset):
                close = text.find("*/", offset + 2)
                if close == -1:
                    raise json.JSONDecodeError("Unterminated block comment", text, offset)
                end = close + 2
            else:
                offset += 1
                continue

            # Comments are whitespace and must preserve JSON error positions.
            result[offset:end] = COMMENT_CHAR.sub(" ", text[offset:end])
            offset = end
            continue
        offset += 1

    return "".join(result)


def check_file(path: Path) -> list[str]:
    errors = []
    lines = path.read_text(encoding="utf-8").splitlines()
    block_start = -1

    for i, line in enumerate(lines):
        stripped = line.strip()
        if CODEBLOCK_START.match(stripped):
            block_start = i
            continue
        if CODEBLOCK_END.match(stripped) and block_start >= 0:
            block_lines = lines[block_start + 1 : i]
            block_lines = [
                VITEPRESS_ANNOTATION.sub("", l) for l in block_lines
            ]
            fragment = "\n".join(block_lines)
            try:
                json.loads(strip_jsonc_comments(fragment))
            except json.JSONDecodeError as e:
                rel = path.as_posix()
                errors.append(f"  {rel}:{block_start + 1}  {e}")
            block_start = -1

    return errors


def main() -> int:
    root = Path.cwd()
    all_errors: list[str] = []

    for md in sorted(root.rglob("*.md")):
        text = md.read_text(encoding="utf-8")
        if "```json" not in text:
            continue
        all_errors.extend(check_file(md))

    if all_errors:
        print(f"Found {len(all_errors)} invalid JSON block(s):\n")
        for e in all_errors:
            print(e)
        return 1

    print("All JSON blocks are valid JSONC.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
