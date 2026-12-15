[English](README.md) | [Русский](README.ru.md)

# Amnesty IOCs — one list for AdGuard Home, Pi-hole, AdAway and /etc/hosts

All domain indicators of compromise from [AmnestyTech/investigations](https://github.com/AmnestyTech/investigations),
merged into a single set of domains and published as two files in different formats from one source:
`amnesty.txt` for AdGuard Home / AdGuard DNS (`||domain^` rules) and `amnesty-hosts.txt`
for Pi-hole, AdAway and `/etc/hosts` (`0.0.0.0 <domain>` lines).
IP addresses are dropped in both files: only domains make it in.

<!-- status:start -->
- Last update check: 2026-12-15
- Last lists update: 2026-12-15
<!-- status:end -->
_(dates in UTC; check — the daily automated update run, update — the last change to the list files.)_

## AdGuard Home address (one, permanent)

```
https://raw.githubusercontent.com/lazyeel/amnesty-agh-filter/main/amnesty.txt
```

Adding to AdGuard Home: **Filters → Add filter → Add custom filter** → paste the URL above.
The address always points to the current version on the `main` branch; AdGuard Home itself periodically
re-reads the filter from this URL according to its own filter refresh interval.

## Pi-hole, AdAway and /etc/hosts

```
https://raw.githubusercontent.com/lazyeel/amnesty-agh-filter/main/amnesty-hosts.txt
```

- **Pi-hole:** add the URL as an adlist (**Adlist settings**), then update gravity.
- **AdAway:** add the URL as a hosts source in the AdAway settings.
- **/etc/hosts:** download the file and append it to `/etc/hosts` once (re-running duplicates the lines):

  ```bash
  curl -fsSL https://raw.githubusercontent.com/lazyeel/amnesty-agh-filter/main/amnesty-hosts.txt -o /tmp/amnesty-hosts.txt
  sudo sh -c 'cat /tmp/amnesty-hosts.txt >> /etc/hosts'
  ```

## What's inside

- All `*domain*.txt` files from all Amnesty investigations (including `v2_domains.txt`, `v3_domains.txt`, etc.).
- The `domain_name` column of `2018-08-01_nso/indicators.csv` (domains are paired with IPs there — only the domain is taken).
- `domain-name` indicators from `*.stix2` bundles (today they fully duplicate the domain txt files, but they will cover
  future investigations if those are published only as STIX).
- Duplicates (including across files of the same investigation) are removed, the list is sorted.
  Both files contain the same set of domains; the current rule count is in the header of each file
  (`! Number of rules: ...` in `amnesty.txt`, `# Number of rules: ...` in the hosts version).
- **Dropped:** all IP addresses (IPv4/IPv6), including those in the file named `domains.txt`
  of `2024-12-16_serbia_novispy` (there are no domains there — only IPs, so that investigation yields 0 rules),
  as well as e-mail addresses, hashes, process/file names and everything else that is not a domain name:
  it makes no sense as a DNS rule in AdGuard Home.

A `||domain^` rule blocks the domain and all of its subdomains. If the source contains both a parent domain
and its subdomains individually, both stay in the list (the duplication is harmless).
In the hosts version each line blocks only the exact name, without subdomains — that is a limitation of the format itself.

> ⚠️ Amnesty indicators are historical IOCs from many years ago. A domain from the list may have
> expired and been re-registered by someone unrelated; the rule blocks only DNS queries
> to that name. Weigh this before enabling the filter on all clients of your network.

## Automatic updates (every day)

GitHub Actions (`.github/workflows/update.yml`) on the `0 5 * * *` schedule (every day at 05:00 UTC)
rebuilds the lists from upstream and commits a lists update to `main` **only if the list files changed**.
It also updates the README check date on every run, so the first run of each day adds a small check-only commit even when the lists themselves did not change.

## Local rebuild

Only Python ≥ 3.9 is needed (standard library, no dependencies):

```bash
git clone https://github.com/lazyeel/amnesty-agh-filter.git
cd amnesty-agh-filter
python3 build.py            # clones upstream into a temp directory and rebuilds both files
```

Already have a local clone of upstream? Pass `--src-dir`:

```bash
python3 build.py --src-dir /path/to/investigations
```

`build.py` prints statistics for each source: how many valid domains,
how many IPs and invalid lines were dropped. If no valid domains are found,
the script fails instead of publishing an empty filter.
The hosts version can be disabled with `--hosts-output ""` or written elsewhere
via `--hosts-output <path>`.

## Source and license

- Upstream: [AmnestyTech/investigations](https://github.com/AmnestyTech/investigations)
  (Amnesty International Security Lab); the indicators are published under the CC BY 2.0 license —
  see the upstream README.
- The build script in this repository: MIT (see [LICENSE](LICENSE)); the MIT license does not apply
  to the indicators themselves.
- The upstream commit the current `amnesty.txt` and `amnesty-hosts.txt` were built from
  is indicated in the headers of both files (`Upstream commit: ...`).
