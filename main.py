#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The funniest single-line safety warning label for human beings,
for make.fun's "Warning Label for Humans: One Line, Big Laugh" bounty
(u-0xb3e689-warning-label-for-humans-one-line-big-laugh-40e31f85).

The program writes one text, exactly 86 characters, to
``$MAKEFUN_OUTPUT_DIR/entry.txt`` (falling back to ``/output``),
with no trailing newline. Python 3.13, standard library only,
deterministic: every run writes the same bytes.

The line was chosen by a two-run swapped-order jury simulation
(GPT-6 Luna, scored per criterion of the judge brief): one concrete
scene (whispering "quick question" at 4:58 PM) + specific numbers
(4:58 PM, Monday 9 AM) + the twist landing in the last words.
No meta commentary, one idea only, label form.
"""

import os
import sys
import tempfile
import unicodedata

LINE = (
    "WARNING: Do not whisper \"quick question\" at 4:58 PM. "
    "It becomes Monday's 9 AM meeting."
)

MAX_CHARS = 160

# Invisible "blank" characters that pass str.strip() and the Cc/Cf
# filters yet render as nothing: braille blank, Hangul fillers,
# combining grapheme joiner, variation selectors, variation
# selector supplements. A line containing one is not clean text.
_BLANK_FILLERS = frozenset(
    [0x2800, 0x3164, 0xFFA0, 0x115F, 0x1160, 0x034F]
    + list(range(0xFE00, 0xFE10))
    + list(range(0xE0100, 0xE01F0))
)


def validate(line: str) -> None:
    """Enforce the competition gate on a candidate line.

    The gate requires UTF-8 text of 1 to 160 characters, not only
    white space; MAX_CHARS counts characters (code points), exactly
    as the gate words it. We additionally reject internal newlines,
    carriage returns and every control character (Unicode category
    Cc), format characters (Cf, e.g. zero-width space and BOM,
    which would be invisible padding), line/paragraph separators
    (Zl/Zp), unassigned and private-use code points (Cn/Co),
    noncharacters, lone surrogates (which are not valid UTF-8
    text), known invisible blank fillers, and leading/trailing
    whitespace, so the file the program writes is always one
    clean line.
    """
    if not isinstance(line, str):
        raise ValueError("entry must be a string")
    if not 1 <= len(line) <= MAX_CHARS:
        raise ValueError(
            f"entry must be 1 to {MAX_CHARS} characters, got {len(line)}"
        )
    if line.strip() == "":
        raise ValueError("entry must not be only white space")
    if line != line.strip():
        raise ValueError("entry must not have leading/trailing whitespace")
    if "\n" in line or "\r" in line:
        raise ValueError("entry must be a single line")
    for ch in line:
        code = ord(ch)
        if unicodedata.category(ch) in ("Cc", "Cf", "Zl", "Zp", "Cn", "Co"):
            raise ValueError(
                f"entry contains a disallowed character U+{code:04X}"
            )
        if code in _BLANK_FILLERS:
            raise ValueError(
                f"entry contains an invisible blank character U+{code:04X}"
            )
        if 0xD800 <= code <= 0xDFFF:
            raise ValueError(f"entry contains a lone surrogate U+{code:04X}")
    line.encode("utf-8")  # defense-in-depth: confirm encodable UTF-8


def output_dir() -> str:
    """Where entry.txt goes: $MAKEFUN_OUTPUT_DIR, else /output.

    A nonempty, non-blank value is used exactly as given; an empty
    or whitespace-only value falls back to /output (a blank value
    would otherwise create a directory literally named spaces).
    """
    directory = os.environ.get("MAKEFUN_OUTPUT_DIR", "")
    return directory if directory.strip() != "" else "/output"


def _write_atomically(directory: str, text: str) -> None:
    """Write text to entry.txt in directory, atomically.

    The bytes go to a temporary file in the same directory first
    and are swapped into place with os.replace, so a failed write
    never leaves a truncated entry.txt behind, and replacing a
    read-only entry.txt succeeds while the directory is writable.
    """
    path = os.path.join(directory, "entry.txt")
    fd, tmp_path = tempfile.mkstemp(
        dir=directory, prefix=".entry-", suffix=".tmp"
    )
    try:
        try:
            handle = os.fdopen(fd, "w", encoding="utf-8", newline="")
        except BaseException:
            os.close(fd)  # fdopen did not take ownership: close it here
            raise
        with handle:
            handle.write(text)  # exactly one line, no trailing newline
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def main() -> int:
    try:
        validate(LINE)
        directory = output_dir()
        os.makedirs(directory, exist_ok=True)
        _write_atomically(directory, LINE)
    except (OSError, ValueError) as exc:
        print(f"error: cannot write entry: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
