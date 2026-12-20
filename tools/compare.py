#!/usr/bin/env python3
"""Compare both formatters using PostgreSQL's scanner via pglast."""

import argparse
from collections import Counter
import difflib
from pathlib import Path
import subprocess

import pglast
from pglast import parse_sql, scan
from pglast.parser import ParseError


def corpus(upstream, migrations):
    groups = {
        "pgFormatter": (
            upstream / "t/test-files",
            upstream / "t/pg-test-files/sql",
        ),
        "migrations": (migrations,),
    }
    for label, roots in groups.items():
        for root in roots:
            paths = sorted(root.glob("*.sql"))
            if not paths:
                raise SystemExit(f"No SQL files in {root}")
            for path in paths:
                yield label, path


def run(command, source, timeout):
    try:
        result = subprocess.run(
            command, input=source, capture_output=True, timeout=timeout, check=True
        )
    except (subprocess.SubprocessError, OSError) as exc:
        # Formatter stderr can contain private SQL, so report only the failure type.
        return None, type(exc).__name__
    return result.stdout, None


def tokens(source):
    try:
        text = source.decode("utf-8")
        result = []
        for token in scan(text):
            spelling = text[token.start : token.end + 1]
            if token.kind != "NO_KEYWORD":
                spelling = spelling.lower()
            result.append((token.name, spelling))
        return result
    except (ParseError, ValueError):
        return None


def parses(source):
    try:
        parse_sql(source.decode("utf-8"))
        return True
    except (ParseError, ValueError):
        return False


def measure(command, source, original, timeout):
    output, error = run(command, source, timeout)
    if output is None:
        return None, {"failure": True}, error
    rerun, second_error = run(command, output, timeout)
    observed = tokens(output)
    return output, {
        "output parses": parses(output),
        "output scans": observed is not None,
        "tokens match": original is not None and observed == original,
        "byte-identical second pass": rerun == output,
        "failure": second_error is not None,
    }, second_error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--formatter", required=True, type=Path)
    parser.add_argument("--pg-format", default="pg_format")
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--migrations", required=True, type=Path)
    parser.add_argument("--timeout", default=20, type=float)
    parser.add_argument("--names", action="store_true", help="show local fixture names")
    parser.add_argument(
        "--diff", action="store_true",
        help="print diffs for public upstream inputs only",
    )
    args = parser.parse_args()

    formatter = [str(args.formatter.resolve())]
    reference = [args.pg_format, "-X", "-"]
    print(f"pglast {pglast.__version__} (PostgreSQL {pglast.get_postgresql_version()})")
    version, version_error = run([args.pg_format, "--version"], b"", args.timeout)
    if version_error:
        parser.error(f"pg_format --version failed ({version_error})")
    print(version.decode().strip())
    counts = {}
    failed = False

    for group, path in corpus(args.upstream, args.migrations):
        count = counts.setdefault(group, Counter())
        count["inputs"] += 1
        source = path.read_bytes()
        original = tokens(source)
        parsed = parses(source)
        count["input scans"] += original is not None
        count["input parses"] += parsed

        ours, ours_checks, ours_error = measure(formatter, source, original, args.timeout)
        theirs, their_checks, their_error = measure(reference, source, original, args.timeout)
        for name, checks in (("rattle", ours_checks), ("pg_format", their_checks)):
            for check, passed in checks.items():
                count[f"{name}: {check}"] += passed
        if ours is not None and theirs is not None:
            count["outputs identical"] += ours == theirs
            count["outputs differ"] += ours != theirs

        issues = (
            ours_error
            or not ours_checks.get("byte-identical second pass", False)
            or not ours_checks.get("tokens match", False)
            or (parsed and not ours_checks.get("output parses", False))
        )
        failed |= bool(issues)
        if args.names and (issues or their_error or ours != theirs):
            print(f"{group}/{path.name}: rattle={ours_checks}; pg_format={their_checks}")
        if args.diff and group == "pgFormatter" and ours is not None and theirs is not None:
            diff = difflib.diff_bytes(
                difflib.unified_diff,
                theirs.splitlines(keepends=True),
                ours.splitlines(keepends=True),
                f"pg_format/{path.name}".encode(),
                f"rattle/{path.name}".encode(),
            )
            for line in diff:
                print(line.decode("utf-8", errors="backslashreplace"), end="")

    for group, count in counts.items():
        print(f"\n{group}")
        for check, value in sorted(count.items()):
            print(f"  {check}: {value}")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
