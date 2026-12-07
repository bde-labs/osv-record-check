# osv-record-check

An OSV record is one JSON object that names a vulnerability, and a CVSS checker does not read it.

[![Checks](https://github.com/bde-labs/osv-record-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/osv-record-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/osv-record-check osv-record-check samples/clean.json
pipx install git+https://github.com/bde-labs/osv-record-check
python3 -B -m osv_record_check samples/clean.json
```

From a checkout, the clean sample prints `ok`. Running `python3 -B -m osv_record_check samples/bad.json` prints `fail: events-fixed-and-last-affected`.

## What it checks

The checker reads one UTF-8 JSON object and checks selected OSV schema 1.9.3 field rules, including identifiers, timestamps, affected ranges, events, and credits. It reports the first failure.

## Scope and non-goals

This is an offline field checker. It does not determine whether a version is affected, validate dates or CVSS vectors, or check ecosystem and identifier prefix tables. Some fields are deliberately unchecked.

## Contributing

Issues, fixtures, and pull requests are welcome. Please report issues at https://github.com/bde-labs/osv-record-check/issues. Run `bash check` from the checkout.

Questions and ideas are welcome in [Discussions](https://github.com/bde-labs/osv-record-check/discussions). Report bugs in [Issues](https://github.com/bde-labs/osv-record-check/issues).
