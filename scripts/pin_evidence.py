#!/usr/bin/env python3
"""Pin one evidence entry of a block manifest to a file's content hash.

`manifests/sg13g2-dll.json` cites each item's evidence with the content hash
of the input it was produced from, and `klt signoff --manifest` grades an item
whose pin disagrees with the envelope's `provenance.input.content_hash`
`stale_evidence`. The pin for T1 item 1 was hand-kept while
`scripts/check-signoff.sh --write` regenerated the inventory it hashes, so a
design change that moved the inventory left the pin behind: item 1 graded
`stale_evidence`, the regenerated record agreed with it, and the CI check
stayed green (issue #428). `--write` now derives the pin through this module.

Only the characters of that one hash are replaced, so the manifest keeps its
layout and key order, and an unchanged hash leaves the file untouched. The
hash is the one `klt signoff --attest` records: SHA-256 of the file's raw
bytes. Stdlib only; nothing else is written.

    python3 -I scripts/pin_evidence.py MANIFEST ITEM FILE
"""

import hashlib
import json
import sys

USAGE = "usage: python3 -I scripts/pin_evidence.py MANIFEST ITEM FILE"

_DECODER = json.JSONDecoder()


def content_hash(path):
    """The `sha256:`-prefixed digest of `path`'s raw bytes."""
    with open(path, "rb") as fh:
        return "sha256:" + hashlib.sha256(fh.read()).hexdigest()


def _skip_ws(text, i):
    while text[i] in " \t\n\r":
        i += 1
    return i


def _members(text, i):
    """Yield (key, offset of its value) for each member of the object whose '{' is text[i]."""
    i = _skip_ws(text, i + 1)
    while text[i] != "}":
        key, i = _DECODER.raw_decode(text, i)
        i = _skip_ws(text, _skip_ws(text, i) + 1)
        yield key, i
        _, i = _DECODER.raw_decode(text, i)
        i = _skip_ws(text, i)
        if text[i] == ",":
            i = _skip_ws(text, i + 1)


def _offset(text, path):
    """Offset of the value at `path`, a chain of object keys, in the JSON object `text`."""
    i = 0
    for key in path:
        i = _skip_ws(text, i)
        i = {k: v for k, v in _members(text, i)}[key]
    return i


def _entry(doc, item):
    """The parsed evidence.<item> object; ValueError unless it is one with a string content_hash."""
    evidence = doc.get("evidence") if isinstance(doc, dict) else None
    entry = evidence.get(item) if isinstance(evidence, dict) else None
    if not (isinstance(entry, dict) and isinstance(entry.get("content_hash"), str)):
        raise ValueError(f'evidence."{item}" is not an object with a string content_hash')
    return entry


def repin(text, item, content_hash):
    """`text` with evidence.<item>.content_hash set to `content_hash`.

    Only the characters of that one string are replaced; an unchanged pin
    returns `text` itself.
    """
    before = json.loads(text)
    entry = _entry(before, item)
    if entry["content_hash"] == content_hash:
        return text
    entry["content_hash"] = content_hash
    start = _offset(text, ("evidence", item, "content_hash"))
    _, end = _DECODER.raw_decode(text, start)
    after = text[:start] + json.dumps(content_hash) + text[end:]
    if json.loads(after) != before:
        raise ValueError(f'evidence."{item}": the rewrite changed more than content_hash')
    return after


def main(argv):
    if len(argv) != 3:
        print(USAGE, file=sys.stderr)
        return 2
    manifest, item, source = argv
    try:
        with open(manifest, encoding="utf-8", newline="") as fh:
            before = fh.read()
        after = repin(before, item, content_hash(source))
        if after != before:
            with open(manifest, "w", encoding="utf-8", newline="") as fh:
                fh.write(after)
    except (OSError, ValueError) as e:
        print(f"pin_evidence.py: {manifest}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
