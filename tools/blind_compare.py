#!/usr/bin/env python3
"""Generate anonymous formatter pairs and a separate reveal key."""

import argparse
import difflib
import json
from pathlib import Path
import re
import random

from compare import run, tokens


def text(data):
    return data.decode("utf-8", errors="backslashreplace")


def block(body, language):
    longest = max((len(part) for part in re.findall(r"`+", body)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{language}\n{body.rstrip(chr(10))}\n{fence}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--formatter", required=True, type=Path)
    parser.add_argument("--pg-format", default="pg_format")
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--seed", required=True, type=int, help="seed used to sample fixture paths")
    parser.add_argument("--order-seed", type=int, help="optional separate seed for the A/B order")
    parser.add_argument("--count", default=40, type=int)
    parser.add_argument("--timeout", default=20, type=float)
    args = parser.parse_args()

    paths = sorted([
        *args.upstream.glob("t/test-files/*.sql"),
        *args.upstream.glob("t/pg-test-files/sql/*.sql"),
    ])
    eligible = [path for path in paths if tokens(path.read_bytes()) is not None]
    if not 1 <= args.count <= len(eligible):
        parser.error("count must be between 1 and the number of scanner-accepted fixtures")
    args.out.mkdir()
    rng = random.Random(args.seed)
    pairs = rng.sample(eligible, args.count)
    order = rng if args.order_seed is None else random.Random(args.order_seed)
    manifest = []
    with (args.out / "pairs.md").open("w") as packet:
        packet.write("# Blind readability comparison\n\n")
        packet.write("Record A, B, tie, or unavailable for each pair before opening the key.\n")
        for index, path in enumerate(pairs, 1):
            source = path.read_bytes()
            ours, ours_error = run([str(args.formatter.resolve())], source, args.timeout)
            theirs, their_error = run([args.pg_format, "-X", "-"], source, args.timeout)
            swap = bool(order.getrandbits(1))
            a, b = (theirs, ours) if swap else (ours, theirs)
            manifest.append({
                "pair": index, "fixture": str(path.relative_to(args.upstream)),
                "rattle": "B" if swap else "A",
                "rattle_error": ours_error, "pg_format_error": their_error,
            })
            packet.write(f"\n## Pair {index}\n\n")
            if a is None or b is None:
                packet.write("Unavailable. One or both invocations failed.\n")
                continue
            diff = difflib.diff_bytes(
                difflib.unified_diff, a.splitlines(keepends=True), b.splitlines(keepends=True),
                b"A", b"B",
            )
            packet.write(f"### A\n\n{block(text(a), 'sql')}\n")
            packet.write(f"### B\n\n{block(text(b), 'sql')}\n")
            packet.write(f"### Diff\n\n{block(text(b''.join(diff)), 'diff')}\n")
    (args.out / "reveal.json").write_text(
        json.dumps({
            "seed": args.seed, "order_seed": args.order_seed, "eligible": len(eligible), "pairs": manifest,
        }, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
