#!/usr/bin/env python3
"""Merge all AmnestyTech/investigations domain IOCs into one AdGuard Home filter.

Sources (from a checkout of https://github.com/AmnestyTech/investigations):
  * every ``*domain*.txt`` file (domains.txt, v2_domains.txt, ...),
  * the ``domain_name`` column of ``indicators.csv`` files,
  * ``domain-name`` indicators inside ``*.stix2`` bundles (deduplicated;
    included so future investigations published only as STIX are covered).

Everything that is not a domain name is dropped: IP addresses (v4/v6),
e-mails, hashes and any other line that fails hostname validation.
Outputs (same sorted, deduplicated domain set, two formats):
  * ``amnesty.txt`` — AdGuard filter (``||domain^`` rules; also blocks subdomains),
  * ``amnesty-hosts.txt`` — hosts file (``0.0.0.0 <domain>`` lines) for
    Pi-hole, AdAway and /etc/hosts (exact hostnames only).
Stdlib only; Python >= 3.9.
"""

from __future__ import annotations

import argparse
import csv
import ipaddress
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

UPSTREAM_URL = "https://github.com/AmnestyTech/investigations.git"
UPSTREAM_BRANCH = "master"
UPSTREAM_PAGE = "https://github.com/AmnestyTech/investigations"
# Canonical homepage of the generated filter; edit if you fork/re-name the repo.
FILTER_HOMEPAGE = "https://github.com/lazyeel/amnesty-agh-filter"

# label(.label)*.tld  where tld is letters or a punycode A-label (xn--...)
DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)"
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})$"
)
STIX_DOMAIN_RE = re.compile(
    r"domain-name:value=(?:'([^']+)'|\"([^\"]+)\")", re.IGNORECASE
)


def classify(raw: str) -> tuple[str | None, str]:
    """Normalise one candidate string.

    Returns (domain, "ok") or (None, "ip" | "invalid" | "empty").
    """
    s = raw.strip().strip('"').strip("'").strip()
    if not s or s.startswith(("#", "!", "//")):
        return None, "empty"
    # Tolerate values that already look like AdGuard rules.
    if s.startswith("||"):
        s = s[2:]
    if s.endswith("^"):
        s = s[:-1]
    if s.startswith("*."):
        s = s[2:]
    if s.startswith("[") and "]" in s:  # bracketed IPv6 literal
        s = s[1 : s.index("]")]
    else:
        if "://" in s:  # URL slipped in -> keep host part only
            s = s.split("://", 1)[1]
        s = s.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    s = s.strip().rstrip(".").lstrip(".").lower()
    if not s:
        return None, "empty"
    try:
        ipaddress.ip_address(s)
        return None, "ip"
    except ValueError:
        pass
    if ":" in s:  # port suffix or bare IPv6 (not a domain)
        head, _, tail = s.partition(":")
        if tail.isdigit() and "." in head:
            s = head
        else:
            return None, "invalid"
    if "@" in s or any(ch.isspace() for ch in s) or "_" in s:
        return None, "invalid"
    if any(ord(ch) > 127 for ch in s):
        try:
            s = s.encode("idna").decode("ascii")
        except UnicodeError:
            return None, "invalid"
    if not DOMAIN_RE.match(s):
        return None, "invalid"
    return s, "ok"


def read_domain_txt(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def read_csv_domains(path: Path) -> list[str] | None:
    """Return domain_name values, or None if the CSV has no such column."""
    with path.open(newline="", encoding="utf-8-sig", errors="replace") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            return None
        columns = {
            (name or "").strip().lstrip("\ufeff").lower(): name
            for name in reader.fieldnames
        }
        column = columns.get("domain_name") or columns.get("domain")
        if column is None:
            return None
        return [(row.get(column) or "") for row in reader]


def read_stix_domains(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return [a or b for a, b in STIX_DOMAIN_RE.findall(text)]


def discover_sources(root: Path) -> list[tuple[Path, list[str]]]:
    """Collect (path, raw candidates) for every domain source under root."""
    sources: list[tuple[Path, list[str]]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or ".git" in path.parts:
            continue
        name = path.name.lower()
        if "domain" in name and name.endswith(".txt"):
            sources.append((path, read_domain_txt(path)))
        elif name.endswith(".csv"):
            values = read_csv_domains(path)
            if values is not None:
                sources.append((path, values))
        elif name.endswith(".stix2"):
            values = read_stix_domains(path)
            if values:
                sources.append((path, values))
    return sources


def upstream_sha(root: Path) -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=15, check=False,
        )
        sha = out.stdout.strip()
        return sha[:12] if re.fullmatch(r"[0-9a-f]{40}", sha) else (sha or "unknown")
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def collect(root: Path) -> tuple[list[str], Counter, list[tuple[str, int, int, int]]]:
    """Return (sorted unique domains, stats, per-file rows).

    Per-file row: (relative path, valid occurrences, discarded IPs, discarded invalid).
    """
    stats: Counter = Counter()
    per_file: list[tuple[str, int, int, int]] = []
    domains: set[str] = set()
    for path, candidates in discover_sources(root):
        rel = str(path.relative_to(root))
        valid = ips = invalid = 0
        for raw in candidates:
            domain, kind = classify(raw)
            stats[kind] += 1
            if kind == "ok":
                assert domain is not None
                valid += 1
                domains.add(domain)
            elif kind == "ip":
                ips += 1
            elif kind == "invalid":
                invalid += 1
                print(f"  ! invalid dropped ({rel}): {raw.strip()!r}", file=sys.stderr)
        per_file.append((rel, valid, ips, invalid))
    return sorted(domains), stats, per_file


def render(domains: list[str], sha: str) -> str:
    header = [
        "! Title: Amnesty International IOCs - domains only (AdGuard Home)",
        "! Description: All domain indicators merged from AmnestyTech/investigations. IP addresses are excluded.",
        f"! Homepage: {FILTER_HOMEPAGE}",
        f"! Source: {UPSTREAM_PAGE}",
        f"! Upstream commit: {sha}",
        "! License: CC BY 2.0 (upstream indicators)",
        "! Expires: 744",
        f"! Number of rules: {len(domains)}",
        "! Format: ||domain^ blocking rules (domain and subdomains) for AdGuard Home / AdGuard DNS",
    ]
    rules = [f"||{domain}^" for domain in domains]
    return "\n".join(header + [""] + rules) + "\n"


def render_hosts(domains: list[str], sha: str) -> str:
    """Hosts-file rendering of the same domain set (Pi-hole/AdAway//etc/hosts).

    Unlike ``||domain^`` rules, hosts entries match the exact hostname only.
    Comments use ``#`` so the file is valid as /etc/hosts content verbatim.
    """
    header = [
        "# Title: Amnesty International IOCs - domains only (hosts format)",
        "# Description: All domain indicators merged from AmnestyTech/investigations. IP addresses are excluded.",
        f"# Homepage: {FILTER_HOMEPAGE}",
        f"# Source: {UPSTREAM_PAGE}",
        f"# Upstream commit: {sha}",
        "# License: CC BY 2.0 (upstream indicators)",
        f"# Number of rules: {len(domains)}",
        "# Format: hosts file (0.0.0.0 <domain>) for Pi-hole, AdAway and /etc/hosts.",
        "# Note: hosts entries block the exact hostname only, without subdomains.",
        "# For AdGuard Home subdomain blocking, use amnesty.txt instead.",
    ]
    lines = [f"0.0.0.0\t{domain}" for domain in domains]
    return "\n".join(header + [""] + lines) + "\n"


def clone_upstream(dest: Path, url: str, branch: str) -> Path:
    subprocess.run(
        ["git", "clone", "--depth", "1", "--branch", branch, url, str(dest)],
        check=True,
    )
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", default="amnesty.txt", help="output AdGuard filter file (default: amnesty.txt)")
    parser.add_argument(
        "--hosts-output",
        default="amnesty-hosts.txt",
        help="output hosts file for Pi-hole/AdAway//etc/hosts (default: amnesty-hosts.txt; empty string disables)",
    )
    parser.add_argument("--src-dir", help="use an existing upstream checkout instead of cloning")
    parser.add_argument("--upstream-url", default=UPSTREAM_URL, help="upstream git URL")
    parser.add_argument("--branch", default=UPSTREAM_BRANCH, help="upstream branch")
    args = parser.parse_args(argv)

    tmp: tempfile.TemporaryDirectory | None = None
    if args.src_dir:
        root = Path(args.src_dir).expanduser().resolve()
        if not root.is_dir():
            parser.error(f"--src-dir is not a directory: {root}")
    else:
        tmp = tempfile.TemporaryDirectory(prefix="amnesty-upstream-")
        root = clone_upstream(Path(tmp.name) / "investigations", args.upstream_url, args.branch)

    try:
        sha = upstream_sha(root)
        domains, stats, per_file = collect(root)
    finally:
        if tmp is not None:
            tmp.cleanup()

    if not per_file:
        print("error: no domain sources found in upstream checkout", file=sys.stderr)
        return 1
    if not domains:
        print("error: no valid domains collected; refusing to publish an empty filter", file=sys.stderr)
        return 1

    for rel, valid, ips, invalid in per_file:
        print(f"{rel}: valid={valid} ip-dropped={ips} invalid-dropped={invalid}")
    duplicates = stats["ok"] - len(domains)
    print(
        f"total: sources={len(per_file)} valid-occurrences={stats['ok']} "
        f"unique={len(domains)} duplicates-removed={duplicates} "
        f"ip-dropped={stats['ip']} invalid-dropped={stats['invalid']} empty={stats['empty']}"
    )
    print(f"upstream commit: {sha}")

    output = Path(args.output)
    output.write_text(render(domains, sha), encoding="utf-8", newline="\n")
    print(f"wrote {output} ({len(domains)} rules)")
    if args.hosts_output:
        hosts_output = Path(args.hosts_output)
        hosts_output.write_text(render_hosts(domains, sha), encoding="utf-8", newline="\n")
        print(f"wrote {hosts_output} ({len(domains)} rules)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
