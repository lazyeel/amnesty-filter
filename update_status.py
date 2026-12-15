#!/usr/bin/env python3
"""Update the status block near the top of a README file.

The block lives between ``<!-- status:start -->`` and ``<!-- status:end -->``
markers. The main README.md is English::

    - Last update check: 2026-12-15
    - Last lists update: 2026-12-15

and README.ru.md is Russian::

    - Последняя проверка обновления: 2026-12-15
    - Последнее обновление списков: 2026-12-15

The language is detected from the existing labels (falling back to the
``.ru.md`` filename suffix), so each file is rewritten in its own language.

"Check" is the date of this run (UTC). "Update" is the date the lists last
changed: it is bumped to today only when ``--lists-changed`` is given,
otherwise the previous value is preserved (``—`` if never recorded).
Everything outside the markers is left untouched, and re-running with the
same arguments is a no-op. Stdlib only.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

START = "<!-- status:start -->"
END = "<!-- status:end -->"
# (check label, update label) per language.
LABELS = {
    "en": ("Last update check", "Last lists update"),
    "ru": ("Последняя проверка обновления", "Последнее обновление списков"),
}
DATE_VALUE = r"(\d{4}-\d{2}-\d{2}|—)"


def detect_language(block: str, readme: Path) -> str:
    if LABELS["ru"][0] in block:
        return "ru"
    if LABELS["en"][0] in block:
        return "en"
    return "ru" if readme.name.endswith(".ru.md") else "en"


def parse_existing(block: str, lang: str) -> tuple[str, str]:
    check_label, update_label = LABELS[lang]
    check = re.search(rf"{re.escape(check_label)}:\s*{DATE_VALUE}", block)
    update = re.search(rf"{re.escape(update_label)}:\s*{DATE_VALUE}", block)
    return (
        check.group(1) if check else "—",
        update.group(1) if update else "—",
    )


def update_readme(readme: Path, *, lists_changed: bool, today: str) -> tuple[str, str, str]:
    text = readme.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise ValueError(f"status markers not found in {readme} (need {START!r} ... {END!r})")
    head, rest = text.split(START, 1)
    block, tail = rest.split(END, 1)
    lang = detect_language(block, readme)
    check_label, update_label = LABELS[lang]
    _old_check, old_update = parse_existing(block, lang)
    new_update = today if lists_changed else old_update
    new_block = (
        "\n"
        f"- {check_label}: {today}\n"
        f"- {update_label}: {new_update}\n"
    )
    readme.write_text(head + START + new_block + END + tail, encoding="utf-8", newline="\n")
    return lang, today, new_update


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Update README status dates (check / lists update).")
    parser.add_argument("--readme", default="README.md", help="README file (default: README.md)")
    parser.add_argument(
        "--lists-changed",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="whether amnesty.txt/amnesty-hosts.txt changed in this run "
             "(use --lists-changed or --no-lists-changed; default: --no-lists-changed)",
    )
    parser.add_argument("--date", help="date override YYYY-MM-DD (default: today, UTC)")
    args = parser.parse_args(argv)

    if args.date:
        try:
            today = datetime.strptime(args.date, "%Y-%m-%d").date().isoformat()
        except ValueError:
            parser.error(f"--date must be YYYY-MM-DD, got {args.date!r}")
    else:
        today = datetime.now(timezone.utc).date().isoformat()

    readme = Path(args.readme)
    if not readme.is_file():
        print(f"error: README not found: {readme}", file=sys.stderr)
        return 1
    try:
        lang, check, update = update_readme(readme, lists_changed=args.lists_changed, today=today)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"status: file={readme} lang={lang} check={check} lists-updated={update} lists-changed={args.lists_changed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
