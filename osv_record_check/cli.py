"""Check the field rules of a saved OSV record."""
import json
import re
import sys
from typing import Optional

ID = re.compile(r"[a-zA-Z0-9:_.-]+\Z")
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?Z\Z")
HASH = re.compile(r"(0|[a-f0-9]{40}|[a-f0-9]{64})\Z")
TOP_KEYS = {
    "schema_version",
    "id",
    "modified",
    "published",
    "withdrawn",
    "aliases",
    "related",
    "upstream",
    "summary",
    "details",
    "severity",
    "affected",
    "references",
    "credits",
    "database_specific",
}
EVENT_KEYS = {"introduced", "fixed", "last_affected", "limit"}

_WS_RE = re.compile(r"[ \t\r\n]*")
_NUM_RE = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")


def _integer(value: str) -> int:
    """Convert JSON integers without depending on Python's digit limit."""
    negative = value.startswith("-")
    digits = value[1:] if negative else value
    if len(digits) <= 600:
        return int(value)
    result = 0
    for start in range(0, len(digits), 9):
        chunk = digits[start:start + 9]
        result = result * (10 ** len(chunk)) + int(chunk)
    return -result if negative else result


def _attach(stack, value):
    kind, container, key = stack[-1]
    if kind == "obj":
        container[key] = value
        stack[-1] = ("obj", container, None)
    else:
        container.append(value)


def parse_record(data: bytes) -> dict:
    """Parse one UTF-8 JSON object without recursion limits or duplicate keys."""
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError("expected bytes")
    text = data.decode("utf-8")
    n = len(text)
    pos = _WS_RE.match(text, 0).end()
    if pos >= n or text[pos] != "{":
        raise ValueError("expected JSON object")
    pos += 1
    root = {}
    stack = [("obj", root, None)]
    state = "obj_start"

    while stack:
        pos = _WS_RE.match(text, pos).end()
        if state == "obj_start":
            if pos < n and text[pos] == "}":
                pos += 1
                stack.pop()
                state = "after_value"
                continue
            state = "obj_key"

        if state == "obj_key":
            if pos >= n or text[pos] != '"':
                raise ValueError("expected object key")
            key, pos = json.decoder.scanstring(text, pos + 1, True)
            _, container, _ = stack[-1]
            if key in container:
                raise ValueError("duplicate key")
            pos = _WS_RE.match(text, pos).end()
            if pos >= n or text[pos] != ":":
                raise ValueError("expected ':'")
            pos += 1
            stack[-1] = ("obj", container, key)
            state = "value"
            continue

        if state == "arr_start":
            if pos < n and text[pos] == "]":
                pos += 1
                stack.pop()
                state = "after_value"
                continue
            state = "value"

        if state == "value":
            if pos >= n:
                raise ValueError("unexpected end of JSON")
            ch = text[pos]
            if ch == "{":
                child = {}
                _attach(stack, child)
                stack.append(("obj", child, None))
                pos += 1
                state = "obj_start"
                continue
            if ch == "[":
                child = []
                _attach(stack, child)
                stack.append(("arr", child, None))
                pos += 1
                state = "arr_start"
                continue
            if ch == '"':
                val, pos = json.decoder.scanstring(text, pos + 1, True)
            elif text.startswith("true", pos):
                val = True
                pos += 4
            elif text.startswith("false", pos):
                val = False
                pos += 5
            elif text.startswith("null", pos):
                val = None
                pos += 4
            else:
                match = _NUM_RE.match(text, pos)
                if match is None:
                    raise ValueError("invalid JSON value")
                raw = match.group(0)
                pos = match.end()
                if "." in raw or "e" in raw or "E" in raw:
                    val = float(raw)
                else:
                    val = _integer(raw)
            _attach(stack, val)
            state = "after_value"
            continue

        # state == "after_value"
        if pos >= n:
            raise ValueError("unclosed JSON container")
        ch = text[pos]
        kind = stack[-1][0]
        if kind == "obj":
            if ch == ",":
                pos += 1
                state = "obj_key"
            elif ch == "}":
                pos += 1
                stack.pop()
                state = "after_value"
            else:
                raise ValueError("expected ',' or '}'")
        else:
            if ch == ",":
                pos += 1
                state = "value"
            elif ch == "]":
                pos += 1
                stack.pop()
                state = "after_value"
            else:
                raise ValueError("expected ',' or ']'")

    pos = _WS_RE.match(text, pos).end()
    if pos != n:
        raise ValueError("trailing data")
    return root


def _matches(pattern, value) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _range(item) -> Optional[str]:
    if not isinstance(item, dict):
        return "bad-range"
    if "type" not in item:
        return "missing-type"
    kind = item["type"]
    if not isinstance(kind, str) or kind not in ("SEMVER", "ECOSYSTEM", "GIT"):
        return "range-bad-type"
    if kind == "GIT":
        if "repo" not in item:
            return "git-missing-repo"
        if not isinstance(item["repo"], str):
            return "git-bad-repo"
    if "events" not in item:
        return "missing-events"
    events = item["events"]
    if not isinstance(events, list):
        return "bad-events"
    found = set()
    for event in events:
        if not isinstance(event, dict):
            return "bad-event"
        keys = EVENT_KEYS.intersection(event)
        if len(keys) != 1:
            return "event-keys"
        key = next(iter(keys))
        value = event[key]
        if not isinstance(value, str):
            return "event-bad-value"
        if kind == "GIT" and not _matches(HASH, value):
            return "git-bad-hash"
        found.add(key)
    if "introduced" not in found:
        return "events-missing-introduced"
    if "fixed" in found and "last_affected" in found:
        return "events-fixed-and-last-affected"
    return None


def decide(obj) -> Optional[str]:
    """Return the first validation error, or None for a valid record."""
    if any(key not in TOP_KEYS for key in obj):
        return "unknown-key"
    for key, pattern in (("id", ID), ("modified", TIME)):
        if key not in obj:
            return "missing-" + key
        if not _matches(pattern, obj[key]):
            return "bad-" + key
    if "schema_version" in obj and not isinstance(obj["schema_version"], str):
        return "bad-schema-version"
    for key in ("published", "withdrawn"):
        if key in obj and not _matches(TIME, obj[key]):
            return "bad-" + key
    for key, item_error in (
        ("aliases", "bad-alias"),
        ("related", "bad-related-id"),
        ("upstream", "bad-upstream-id"),
    ):
        if key not in obj or (key == "aliases" and obj[key] is None):
            continue
        if not isinstance(obj[key], list):
            return "bad-" + key
        if any(not _matches(ID, value) for value in obj[key]):
            return item_error
    affected = obj.get("affected")
    if affected is not None:
        if not isinstance(affected, list):
            return "bad-affected"
        for item in affected:
            if not isinstance(item, dict):
                return "bad-affected-item"
            if "package" in item:
                package = item["package"]
                if not isinstance(package, dict):
                    return "bad-package"
                for key in ("ecosystem", "name"):
                    if key not in package:
                        return "package-missing-" + key
                    if not isinstance(package[key], str):
                        return "package-bad-" + key
            if "ranges" in item:
                if not isinstance(item["ranges"], list):
                    return "bad-ranges"
                for value in item["ranges"]:
                    error = _range(value)
                    if error:
                        return error
            if "severity" in obj and item.get("severity") is not None:
                return "package-severity"
    if "credits" in obj:
        if not isinstance(obj["credits"], list):
            return "bad-credits"
        for credit in obj["credits"]:
            if not isinstance(credit, dict):
                return "bad-credit"
            if "name" not in credit:
                return "credit-missing-name"
            if not isinstance(credit["name"], str):
                return "credit-bad-name"
    return None


def run(argv, read, out, err) -> int:
    if len(argv) != 2:
        err("usage: osv-record-check FILE\n")
        return 2
    try:
        data = read(argv[1])
    except OSError:
        out("fail: unreadable\n")
        return 2
    try:
        obj = parse_record(data)
    except ValueError:
        out("fail: not-json\n")
        return 2
    error = decide(obj)
    if error:
        out("fail: " + error + "\n")
        return 1
    out("ok\n")
    return 0


def _read_file(path: str) -> bytes:
    with open(path, "rb") as source:
        return source.read()


def main() -> int:
    return run(sys.argv, _read_file, sys.stdout.write, sys.stderr.write)
