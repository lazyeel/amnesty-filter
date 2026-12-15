#!/usr/bin/env python3
"""Update the status block near the top of README.md.

The block lives between ``<!-- status:start -->`` and ``<!-- status:end -->``
markers and looks like::

    - Последняя проверка обновления: 2026-12-15
    - Последнее обновление списков: 2026-12-15

"Проверка" (check) is the date of this run (UTC). "Обновление" (update) is
the date the lists last changed: it is bumped to today only when
``--lists-changed`` is given, otherwise the previous value is preserved
(``—`` if never recorded). Everything outside the markers is left untouched,
and re-running with the same arguments is a no-op. Stdlib only.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

START = "<!-- status:start -->"
END = "<!-- status:end -->"
CHECK_RE = re.compile(r"Последняя проверка обновления:\s*(\d{4}-\d{2}-\d{2}|—)")
UPDATE_RE = re.compile(r"Последнее обновление списков:\s*(\d{4}-\d{2}-\d{2}|—)")


def parse_existing(block: str) -> tuple[str, str]:
    check = CHECK_RE.search(block)
    update = UPDATE_RE.search(block)
    return (
        check.group(1) if check else "—",
        update.group(1) if update else "—",
    )


def update_readme(readme: Path, *, lists_changed: bool, today: str) -> tuple[str, str]:
    text = readme.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise ValueError(f"status markers not found in {readme} (need {START!r} ... {END!r})")
    head, rest = text.split(START, 1)
    block, tail = rest.split(END, 1)
    _old_check, old_update = parse_existing(block)
    new_update = today if lists_changed else old_update
    new_block = (
        "\n"
        f"- Последняя проверка обновления: {today}\n"
        f"- Последнее обновление списков: {new_update}\n"
    )
    readme.write_text(head + START + new_block + END + tail, encoding="utf-8", newline="\n")
    return today, new_update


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
        check, update = update_readme(readme, lists_changed=args.lists_changed, today=today)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"status: check={check} lists-updated={update} lists-changed={args.lists_changed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
