#!/usr/bin/env python3
"""jcs.py — RFC 8785 JSON Canonicalization Scheme (JCS), stdlib only.

The content pack's validated_sha256 is the SHA-256 of the JCS
canonical UTF-8 bytes of {case_body, findings, key, image_hashes}
(validation metadata excluded). Drafting side and verify_pack.py
must agree byte for byte; fixtures/jcs-golden-vectors.json pins
the agreement, cross-checked against an independent implementation
(ECMAScript JSON.stringify with UTF-16 key ordering) when the
vectors were cut.

Input domain, stated plainly: objects with string keys, arrays,
strings, true/false/null, and integers with |n| <= 2**53 - 1. The
pack schema carries no fractional numbers, so floats are refused
(JCSError) rather than serialized by a hand-rolled ES Number
formatter — an unsupported value is an error, never a guess. Lone
surrogates in strings are refused for the same reason (RFC 8785
§3.2.2.2 requires well-formed Unicode).

Usage:
    python3 jcs.py FILE.json      # prints canonical form + sha256
"""
import hashlib
import json
import sys

MAX_SAFE_INT = 2 ** 53 - 1


class JCSError(ValueError):
    pass


def _string(s):
    out = ['"']
    for ch in s:
        o = ord(ch)
        if 0xD800 <= o <= 0xDFFF:
            raise JCSError("lone surrogate in string")
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\b":
            out.append("\\b")
        elif ch == "\f":
            out.append("\\f")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif o < 0x20:
            out.append("\\u%04x" % o)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _utf16_key(k):
    # RFC 8785 §3.2.3: sort by UTF-16 code units. Big-endian UTF-16
    # bytes compare in the same order as the code-unit sequence.
    return k.encode("utf-16-be")


def _serialize(v):
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, int):
        if abs(v) > MAX_SAFE_INT:
            raise JCSError(f"integer outside the I-JSON safe range: {v}")
        return str(v)
    if isinstance(v, float):
        raise JCSError("fractional numbers are outside this pack "
                       "schema's JCS domain")
    if isinstance(v, str):
        return _string(v)
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_serialize(x) for x in v) + "]"
    if isinstance(v, dict):
        for k in v:
            if not isinstance(k, str):
                raise JCSError(f"non-string object key: {k!r}")
        items = sorted(v.items(), key=lambda kv: _utf16_key(kv[0]))
        return "{" + ",".join(_string(k) + ":" + _serialize(x)
                              for k, x in items) + "}"
    raise JCSError(f"unsupported type: {type(v).__name__}")


def canonicalize(value):
    """Return the RFC 8785 canonical form as UTF-8 bytes."""
    return _serialize(value).encode("utf-8")


def sha256_hex(value):
    return hashlib.sha256(canonicalize(value)).hexdigest()


def case_hash_input(case, image_sha_by_id):
    """The validated_sha256 input for a case: exactly four members,
    validation metadata excluded (no circularity). image_hashes is
    the referenced images' sha256 values in image_refs order, so
    swapping an image binary under a signed case changes the hash."""
    return {
        "case_body": case["case_body"],
        "findings": case["findings"],
        "key": case["key"],
        "image_hashes": [image_sha_by_id[i] for i in case["image_refs"]],
    }


def main(argv):
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as fh:
        data = json.load(fh)
    raw = canonicalize(data)
    sys.stdout.write(raw.decode("utf-8") + "\n")
    print("sha256:", hashlib.sha256(raw).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
