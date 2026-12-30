#!/usr/bin/env python3
"""Validate local file and section (#anchor) links across all Markdown files."""

from __future__ import annotations

import argparse
import difflib
import html
import os
import re
import sys
import unicodedata
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

IGNORED_DIRS = {".git", "node_modules", ".venv", "venv"}

SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")
ATX_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})(?:[ \t]+(.*?)|[ \t]*)$")
SETEXT_UNDERLINE_RE = re.compile(r"^\s{0,3}(=+|-+)[ \t]*$")
REF_DEF_RE = re.compile(r"^\s{0,3}\[([^\]]+)\]:[ \t]*(<[^>\n]+>|\S+)")
HTML_LINK_RE = re.compile(
    r"""<(?:a\b[^>]*?\bhref|img\b[^>]*?\bsrc)\s*=\s*(?:"([^"]*)"|'([^']*)')""",
    re.IGNORECASE,
)
HTML_ID_RE = re.compile(
    r"""<[a-zA-Z][^>]*?\bid\s*=\s*(?:"([^"]+)"|'([^']+)')""",
    re.IGNORECASE,
)
HTML_ANCHOR_NAME_RE = re.compile(
    r"""<a\b[^>]*?\bname\s*=\s*(?:"([^"]+)"|'([^']+)')""",
    re.IGNORECASE,
)
LINE_ANCHOR_RE = re.compile(r"^L(\d+)(?:-L(\d+))?$")


@dataclass(frozen=True)
class LinkError:
    source: Path
    line: int
    target: str
    reason: str


def mask_inline_code(line: str) -> str:
    """Replace inline backtick code spans with spaces, preserving other text."""
    result: list[str] = []
    i = 0
    length = len(line)
    while i < length:
        if line[i] == "\\" and i + 1 < length:
            result.append(line[i : i + 2])
            i += 2
            continue
        if line[i] == "`":
            j = i
            while j < length and line[j] == "`":
                j += 1
            ticks = line[i:j]
            close_idx = line.find(ticks, j)
            while close_idx != -1:
                # Ensure the closing run has exact length.
                end_idx = close_idx + len(ticks)
                before_ok = close_idx == j or line[close_idx - 1] != "`"
                after_ok = end_idx == length or line[end_idx] != "`"
                if before_ok and after_ok:
                    result.append(" " * (end_idx - i))
                    i = end_idx
                    break
                close_idx = line.find(ticks, close_idx + 1)
            else:
                result.append(ticks)
                i = j
            continue
        result.append(line[i])
        i += 1
    return "".join(result)


def strip_html_comments(lines: list[str]) -> list[str]:
    """Strip HTML comments while preserving 1:1 line numbering."""
    output: list[str] = []
    in_comment = False
    for line in lines:
        if in_comment:
            end_idx = line.find("-->")
            if end_idx == -1:
                output.append("")
                continue
            line = line[end_idx + 3 :]
            in_comment = False

        # Process comments outside inline code spans.
        masked = mask_inline_code(line)
        cleaned: list[str] = []
        pos = 0
        while pos < len(line):
            start_idx = masked.find("<!--", pos)
            if start_idx == -1:
                cleaned.append(line[pos:])
                break
            cleaned.append(line[pos:start_idx])
            end_idx = masked.find("-->", start_idx + 4)
            if end_idx == -1:
                in_comment = True
                break
            pos = end_idx + 3
        output.append("".join(cleaned))
    return output


def iter_active_lines(raw_lines: list[str]) -> Iterator[tuple[int, str]]:
    """Yield (1-based line number, line) outside YAML frontmatter and fenced code blocks."""
    start_index = 0
    if raw_lines and raw_lines[0].strip() == "---":
        for idx in range(1, len(raw_lines)):
            if raw_lines[idx].strip() in ("---", "..."):
                start_index = idx + 1
                break

    in_fence = False
    fence_char = ""
    fence_len = 0

    non_code_lines: list[tuple[int, str, bool]] = []
    for idx in range(start_index, len(raw_lines)):
        line = raw_lines[idx]
        match = FENCE_RE.match(line)
        if match:
            marker = match.group(1)
            trailing = match.group(2)
            if not in_fence:
                # CommonMark: backtick info string cannot contain backticks.
                if marker[0] == "`" and "`" in trailing:
                    non_code_lines.append((idx + 1, line, False))
                    continue
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                non_code_lines.append((idx + 1, "", True))
                continue
            if (
                marker[0] == fence_char
                and len(marker) >= fence_len
                and trailing.strip() == ""
            ):
                in_fence = False
                non_code_lines.append((idx + 1, "", True))
                continue
        if in_fence:
            non_code_lines.append((idx + 1, "", True))
        else:
            non_code_lines.append((idx + 1, line, False))

    stripped_comments = strip_html_comments([item[1] for item in non_code_lines])
    for (lineno, _, is_code), cleaned in zip(non_code_lines, stripped_comments):
        if not is_code:
            yield lineno, cleaned


def strip_markdown_inline(text: str) -> str:
    """Convert Markdown heading text into plain text matching GitHub heading rendering."""
    text = re.sub(r"[ \t]+#+[ \t]*$", "", text.strip())
    # Images ![alt](url) -> alt
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    # Inline links [label](url) -> label
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    # Reference links [label][ref] -> label
    text = re.sub(r"\[([^\]]+)\]\[[^\]]*\]", r"\1", text)
    # Inline code `code` -> code
    text = re.sub(r"(`+)(.*?)\1", r"\2", text)
    # HTML tags
    text = re.sub(r"<[^>]+>", "", text)
    # HTML entities
    text = html.unescape(text)
    # Bold / strikethrough / italic
    text = re.sub(r"(\*\*|__|~~)", "", text)
    text = text.replace("*", "")
    text = re.sub(r"(?<!\w)_|_(?!\w)", "", text)
    # Backslash escapes
    text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!~|<>])", r"\1", text)
    return text.strip()


def github_slug(heading: str) -> str:
    """Generate GitHub-compatible GFM heading anchor slug (github-slugger rules)."""
    plain = strip_markdown_inline(heading).lower()
    out: list[str] = []
    for ch in plain:
        if ch == " " or ch == "-":
            out.append("-")
            continue
        cat = unicodedata.category(ch)
        if cat[0] in ("L", "M", "N") or cat == "Pc":
            out.append(ch)
    return "".join(out)


def is_setext_paragraph_candidate(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if ATX_HEADING_RE.match(line):
        return False
    if REF_DEF_RE.match(line):
        return False
    if stripped.startswith((">", "|", "- ", "* ", "+ ")):
        return False
    if re.match(r"^\d+[.)]\s", stripped):
        return False
    if "|" in stripped and stripped.endswith("|"):
        return False
    return True


def extract_anchors(md_path: Path) -> set[str]:
    """Extract all valid GitHub heading slugs and explicit HTML anchors from a Markdown file."""
    anchors: set[str] = set()
    used_slugs: set[str] = set()
    raw_lines = md_path.read_text(encoding="utf-8").splitlines()
    active_lines = list(iter_active_lines(raw_lines))

    def register_heading(heading_text: str) -> None:
        base = github_slug(heading_text)
        slug = base
        if slug in used_slugs:
            suffix = 1
            while f"{base}-{suffix}" in used_slugs:
                suffix += 1
            slug = f"{base}-{suffix}"
        used_slugs.add(slug)
        anchors.add(slug)

    prev_lineno = -1
    prev_line = ""
    for lineno, line in active_lines:
        atx = ATX_HEADING_RE.match(line)
        if atx:
            register_heading(atx.group(2) or "")
            prev_lineno = lineno
            prev_line = ""
        elif (
            lineno == prev_lineno + 1
            and prev_line
            and SETEXT_UNDERLINE_RE.match(line)
            and is_setext_paragraph_candidate(prev_line)
        ):
            register_heading(prev_line)
            prev_lineno = lineno
            prev_line = ""
        else:
            prev_lineno = lineno
            prev_line = line

        masked = mask_inline_code(line)
        for m in HTML_ID_RE.finditer(masked):
            anchors.add(m.group(1) or m.group(2))
        for m in HTML_ANCHOR_NAME_RE.finditer(masked):
            anchors.add(m.group(1) or m.group(2))

    return anchors


def parse_destination(segment: str, start: int) -> tuple[str, int] | None:
    """Parse Markdown inline link destination starting right after '('."""
    length = len(segment)
    i = start
    while i < length and segment[i] in " \t":
        i += 1
    if i >= length:
        return None
    if segment[i] == ")":
        return "", i + 1

    if segment[i] == "<":
        i += 1
        dest_chars: list[str] = []
        while i < length:
            ch = segment[i]
            if ch == "\\" and i + 1 < length:
                dest_chars.append(segment[i + 1])
                i += 2
                continue
            if ch == ">":
                i += 1
                break
            dest_chars.append(ch)
            i += 1
        else:
            return None
        # Skip optional title until closing ')'
        close_idx = find_closing_paren(segment, i)
        if close_idx == -1:
            return None
        return "".join(dest_chars).strip(), close_idx + 1

    dest_chars = []
    paren_depth = 0
    while i < length:
        ch = segment[i]
        if ch == "\\" and i + 1 < length:
            dest_chars.append(segment[i + 1])
            i += 2
            continue
        if ch == "(":
            paren_depth += 1
            dest_chars.append(ch)
            i += 1
            continue
        if ch == ")":
            if paren_depth == 0:
                return "".join(dest_chars).strip(), i + 1
            paren_depth -= 1
            dest_chars.append(ch)
            i += 1
            continue
        if ch in " \t":
            close_idx = find_closing_paren(segment, i)
            if close_idx == -1:
                return None
            return "".join(dest_chars).strip(), close_idx + 1
        dest_chars.append(ch)
        i += 1
    return None


def find_closing_paren(segment: str, start: int) -> int:
    """Find the closing ')' after an optional link title."""
    i = start
    length = len(segment)
    in_quote: str | None = None
    paren_depth = 0
    while i < length:
        ch = segment[i]
        if ch == "\\" and i + 1 < length:
            i += 2
            continue
        if in_quote:
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            in_quote = ch
        elif ch == "(":
            paren_depth += 1
        elif ch == ")":
            if paren_depth == 0:
                return i
            paren_depth -= 1
        i += 1
    return -1


def extract_inline_links(line: str) -> list[str]:
    """Extract destinations from inline Markdown links/images on a masked line."""
    destinations: list[str] = []
    i = 0
    length = len(line)
    while i < length:
        if line[i] == "\\" and i + 1 < length:
            i += 2
            continue
        if line[i] == "]" and i + 1 < length and line[i + 1] == "(":
            parsed = parse_destination(line, i + 2)
            if parsed is not None:
                dest, next_idx = parsed
                destinations.append(dest)
                i = next_idx
                continue
        i += 1
    return destinations


def extract_links(md_path: Path) -> list[tuple[int, str]]:
    """Extract (line_number, raw_destination) for all links in a Markdown file."""
    links: list[tuple[int, str]] = []
    raw_lines = md_path.read_text(encoding="utf-8").splitlines()

    for lineno, line in iter_active_lines(raw_lines):
        masked = mask_inline_code(line)

        ref_match = REF_DEF_RE.match(masked)
        if ref_match:
            dest = ref_match.group(2).strip()
            if dest.startswith("<") and dest.endswith(">"):
                dest = dest[1:-1].strip()
            links.append((lineno, dest))
            continue

        for dest in extract_inline_links(masked):
            links.append((lineno, dest))

        for html_match in HTML_LINK_RE.finditer(masked):
            dest = (html_match.group(1) or html_match.group(2) or "").strip()
            links.append((lineno, dest))

    return links


def is_external_link(dest: str) -> bool:
    if dest.startswith("//"):
        return True
    return bool(SCHEME_RE.match(dest))


def find_directory_readme(directory: Path) -> Path | None:
    for candidate in ("README.md", "readme.md", "Readme.md"):
        path = directory / candidate
        if path.is_file():
            return path
    return None


def validate_line_anchor(file_path: Path, frag: str) -> str | None:
    match = LINE_ANCHOR_RE.match(frag)
    if not match:
        return f"unsupported section anchor '#{frag}' for non-Markdown file"
    start_line = int(match.group(1))
    end_line = int(match.group(2)) if match.group(2) else start_line
    if start_line < 1 or end_line < start_line:
        return f"invalid line range '#{frag}'"
    try:
        total_lines = len(file_path.read_text(encoding="utf-8").splitlines())
    except UnicodeDecodeError:
        return f"line anchor '#{frag}' points to a binary file"
    if end_line > total_lines:
        return f"line anchor '#{frag}' exceeds file length ({total_lines} lines)"
    return None


def validate_link(
    source_md: Path,
    lineno: int,
    raw_dest: str,
    root: Path,
    anchor_cache: dict[Path, set[str]],
) -> tuple[bool, LinkError | None]:
    """Validate one link. Returns (was_local, optional LinkError)."""
    dest = raw_dest.strip()
    if not dest:
        return True, LinkError(source_md, lineno, raw_dest, "empty link destination")

    if is_external_link(dest):
        return False, None

    # Split fragment BEFORE URL-decoding so encoded '%23' in filenames (e.g. C%23.md) stays in path.
    if "#" in dest:
        raw_path, raw_frag = dest.split("#", 1)
    else:
        raw_path, raw_frag = dest, ""

    if "?" in raw_path:
        raw_path, raw_query = raw_path.split("?", 1)
    else:
        raw_query = ""

    decoded_path = urllib.parse.unquote(raw_path)
    decoded_frag = urllib.parse.unquote(raw_frag)

    if not decoded_path:
        target = source_md.resolve()
    elif decoded_path.startswith("/"):
        target = (root / decoded_path.lstrip("/")).resolve()
    else:
        target = (source_md.parent / decoded_path).resolve()

    if target != root and root not in target.parents:
        return True, LinkError(
            source_md,
            lineno,
            raw_dest,
            "link target escapes repository root",
        )

    if not target.exists():
        rel_missing = target.relative_to(root).as_posix()
        return True, LinkError(
            source_md,
            lineno,
            raw_dest,
            f"target path does not exist: '{rel_missing}'",
        )

    if not decoded_frag:
        return True, None

    if target.is_dir():
        readme = find_directory_readme(target)
        if readme is None:
            rel_dir = target.relative_to(root).as_posix()
            return True, LinkError(
                source_md,
                lineno,
                raw_dest,
                f"directory '{rel_dir}' has no README.md to resolve anchor '#{decoded_frag}'",
            )
        check_file = readme
    else:
        check_file = target

    query_params = urllib.parse.parse_qs(raw_query)
    if check_file.suffix.lower() != ".md" or "plain" in query_params:
        line_err = validate_line_anchor(check_file, decoded_frag)
        if line_err:
            return True, LinkError(source_md, lineno, raw_dest, line_err)
        return True, None

    if check_file not in anchor_cache:
        anchor_cache[check_file] = extract_anchors(check_file)

    anchors = anchor_cache[check_file]
    if decoded_frag not in anchors:
        rel_target = check_file.relative_to(root).as_posix()
        suggestion = ""
        matches = difflib.get_close_matches(decoded_frag, sorted(anchors), n=1, cutoff=0.6)
        if matches:
            suggestion = f" (did you mean '#{matches[0]}'?)"
        return True, LinkError(
            source_md,
            lineno,
            raw_dest,
            f"section anchor '#{decoded_frag}' not found in '{rel_target}'{suggestion}",
        )

    return True, None


def iter_markdown_files(root: Path) -> list[Path]:
    md_files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIRS)
        for filename in sorted(filenames):
            if filename.lower().endswith(".md"):
                md_files.append(Path(dirpath) / filename)
    return md_files


def check_repository(root: Path) -> tuple[int, int, list[LinkError]]:
    root = root.resolve()
    md_files = iter_markdown_files(root)
    anchor_cache: dict[Path, set[str]] = {}
    local_link_count = 0
    errors: list[LinkError] = []

    for md_file in md_files:
        for lineno, raw_dest in extract_links(md_file):
            was_local, err = validate_link(md_file, lineno, raw_dest, root, anchor_cache)
            if was_local:
                local_link_count += 1
            if err is not None:
                errors.append(err)

    return len(md_files), local_link_count, errors


def escape_gha_message(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def write_step_summary(
    summary_path: Path,
    root: Path,
    file_count: int,
    link_count: int,
    errors: list[LinkError],
) -> None:
    lines = [
        "## Markdown Link Check",
        "",
        f"- Markdown files checked: **{file_count}**",
        f"- Local links checked: **{link_count}**",
        f"- Broken links found: **{len(errors)}**",
        "",
    ]
    if errors:
        lines.append("| File | Line | Link | Error |")
        lines.append("| --- | ---: | --- | --- |")
        for err in errors:
            rel = err.source.relative_to(root).as_posix()
            target = err.target.replace("|", "\\|")
            reason = err.reason.replace("|", "\\|")
            lines.append(f"| `{rel}` | {err.line} | `{target}` | {reason} |")
        lines.append("")
    with summary_path.open("a", encoding="utf-8") as fp:
        fp.write("\n".join(lines))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check that all local links in Markdown files point to existing files and sections."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="Repository root directory (default: current working directory)",
    )
    args = parser.parse_args(argv)
    root = args.root.resolve()

    file_count, link_count, errors = check_repository(root)
    is_gha = os.environ.get("GITHUB_ACTIONS", "").lower() == "true"

    print(f"Checked {file_count} Markdown files and {link_count} local links.")

    for err in errors:
        rel = err.source.relative_to(root).as_posix()
        msg = f"Broken link '{err.target}': {err.reason}"
        print(f"ERROR: {rel}:{err.line}: {msg}", file=sys.stderr)
        if is_gha:
            print(
                f"::error file={rel},line={err.line},title=Broken Markdown link::{escape_gha_message(msg)}"
            )

    summary_env = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_env:
        write_step_summary(Path(summary_env), root, file_count, link_count, errors)

    if errors:
        print(f"Found {len(errors)} broken Markdown link(s).", file=sys.stderr)
        return 1

    print("All local Markdown links and section anchors are valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
