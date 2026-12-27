# Validate fenced JSON and JSONC examples in Markdown.
import json
import re
import sys
from pathlib import Path

FENCE = re.compile(r"`{3,}|~{3,}")
JSON_LANGUAGE = re.compile(r"jsonc?(?=$|[\s:{])", re.IGNORECASE)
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
    i = 0
    while i < len(lines):
        line = lines[i].lstrip()
        opening = FENCE.match(line)
        i += 1
        if not opening:
            continue

        marker = opening[0]
        info = line[opening.end() :].strip()
        if marker[0] == "`" and "`" in info:
            continue

        # Skip the entire fence, including examples inside Markdown code blocks.
        start = i
        while i < len(lines):
            closing = lines[i].strip()
            if closing.startswith(marker) and not closing.strip(marker[0]):
                break
            i += 1
        end = i
        i += 1
        if not JSON_LANGUAGE.match(info):
            continue

        fragment = "\n".join(
            VITEPRESS_ANNOTATION.sub("", line) for line in lines[start:end]
        )
        try:
            json.loads(strip_jsonc_comments(fragment))
        except json.JSONDecodeError as e:
            errors.append(f"  {path.as_posix()}:{start}  {e}")

    return errors


def main() -> int:
    root = Path.cwd()
    all_errors: list[str] = []

    for md in sorted(root.rglob("*.md")):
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
