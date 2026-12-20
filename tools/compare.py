#!/usr/bin/env python3
"""Compare both formatters using PostgreSQL's scanner via pglast."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import difflib
from functools import partial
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


def tokens(source, *, fold_keywords=True):
    try:
        text, encoding = source.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        text, encoding = source.decode("latin-1"), "latin-1"
    try:
        result = []
        for token in scan(text):
            spelling = text[token.start : token.end + 1]
            if fold_keywords and token.kind != "NO_KEYWORD":
                spelling = spelling.lower()
            result.append((token.name, spelling.encode(encoding)))
        return result
    except (ParseError, ValueError):
        return None


def routine_start(words, body_index):
    """Find the routine header within this SQL statement, ignoring prior psql lines."""
    depth = 0
    for start in range(body_index - 1, -1, -1):
        word = words[start]
        if word == b")":
            depth += 1
        elif word == b"(":
            if depth == 0:
                return None
            depth -= 1
        elif depth == 0:
            if word == b";":
                return None
            if word == b"create":
                head = words[start + 1:start + 4]
                if head[:2] == [b"or", b"replace"]:
                    head = head[2:]
                return start if head and head[0] in {b"function", b"procedure"} else None
    return None


def projected_tokens(source, *, depth=32, fold_keywords=True):
    """Compare tagged routine bodies using PostgreSQL's own token boundaries."""
    observed = tokens(source, fold_keywords=fold_keywords)
    if observed is None or depth == 0:
        return observed
    significant = [(i, spelling.lower()) for i, (kind, spelling) in enumerate(observed)
                   if kind not in {"SQL_COMMENT", "C_COMMENT"}]
    projected = observed.copy()
    language_names = {b"sql", b"plpgsql"}
    signature_words = [word for _, word in significant]
    for offset, (index, _) in enumerate(significant):
        kind, spelling = observed[index]
        if kind != "SCONST" or not spelling.startswith(b"$"):
            continue
        statement_start = routine_start(signature_words, offset)
        if statement_start is None:
            continue
        before = [value for _, value in significant[max(statement_start, offset - 3):offset]]
        after = [value for _, value in significant[offset + 1:offset + 3]]
        if not before or before[-1] != b"as":
            continue
        if len(before) == 3 and before[0] == b"language":
            recognized = before[1] in language_names
        else:
            recognized = len(after) == 2 and after[0] == b"language" and after[1] in language_names
        if not recognized:
            continue
        tag_end = spelling.find(b"$", 1)
        if tag_end < 0:
            continue
        tag = spelling[:tag_end + 1]
        if len(spelling) < 2 * len(tag) or not spelling.endswith(tag):
            continue
        body = projected_tokens(spelling[len(tag):-len(tag)], depth=depth - 1, fold_keywords=False)
        if body is not None:
            projected[index] = ("routine-body", tag, tuple(body), tag)
    return projected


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
    observed = projected_tokens(output)
    return output, {
        "output parses": parses(output),
        "output scans": observed is not None,
        "unchanged from input": output == source,
        "tokens match": original is not None and observed == original,
        "byte-identical second pass": rerun == output,
        "failure": second_error is not None,
    }, second_error


def compare_case(case, formatter, reference, timeout):
    group, path = case
    source = path.read_bytes()
    original = projected_tokens(source)
    parsed = parses(source)
    ours = measure(formatter, source, original, timeout)
    theirs = measure(reference, source, original, timeout)
    reconstructed, _ = run([*formatter, "--reassemble"], source, timeout)
    before, _ = run([*formatter, "--tokens"], source, timeout)
    after = None
    if ours[0] is not None:
        after, _ = run([*formatter, "--tokens"], ours[0], timeout)
    ours[1]["lexer round trip"] = reconstructed == source
    ours[1]["native tokens match"] = before is not None and before == after
    guard, guard_error = run([*formatter, "--guard-status"], source, timeout)
    status = guard.decode("ascii", errors="replace").strip() if guard is not None else None
    if status not in {"accepted", "passthrough", "token-mismatch", "unstable-proposal"}:
        status = f"diagnostic failed ({guard_error or 'invalid response'})"
    return group, path, original is not None, parsed, ours, theirs, status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--formatter", required=True, type=Path)
    parser.add_argument("--pg-format", default="pg_format")
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--migrations", required=True, type=Path)
    parser.add_argument("--timeout", default=20, type=float)
    parser.add_argument("--jobs", default=4, type=int)
    parser.add_argument("--require-accepted", action="store_true",
                        help="fail if the guard rejects a scanner-accepted public fixture")
    parser.add_argument("--names", action="store_true", help="show local fixture names")
    parser.add_argument(
        "--diff", action="store_true",
        help="print diffs for public upstream inputs only",
    )
    args = parser.parse_args()
    if args.jobs < 1 or args.timeout <= 0:
        parser.error("--jobs and --timeout must be positive")

    formatter = [str(args.formatter.resolve())]
    reference = [args.pg_format, "-X", "-"]
    print(f"pglast {pglast.__version__} (PostgreSQL {pglast.get_postgresql_version()})")
    version, version_error = run([args.pg_format, "--version"], b"", args.timeout)
    if version_error:
        parser.error(f"pg_format --version failed ({version_error})")
    print(version.decode().strip())
    counts = {}
    failed = False

    worker = partial(compare_case, formatter=formatter, reference=reference, timeout=args.timeout)
    with ThreadPoolExecutor(max_workers=args.jobs) as executor:
        for group, path, scanned, parsed, ours_result, theirs_result, status in executor.map(
            worker, corpus(args.upstream, args.migrations)
        ):
            count = counts.setdefault(group, Counter())
            count["inputs"] += 1
            count["input scans"] += scanned
            count["input parses"] += parsed
            count[f"guard: {status}"] += 1
            if scanned:
                count[f"scannable guard: {status}"] += 1
            if status != "accepted" and group == "pgFormatter":
                relative = path.relative_to(args.upstream)
                print(f"Guard fallback {relative} (scanner {'accepted' if scanned else 'rejected'}): {status}")
                failed |= args.require_accepted and scanned
            failed |= status.startswith("diagnostic failed")
            ours, ours_checks, ours_error = ours_result
            theirs, their_checks, their_error = theirs_result
            for name, checks in (("rattle", ours_checks), ("pg_format", their_checks)):
                for check, passed in checks.items():
                    count[f"{name}: {check}"] += passed
            if ours is not None and theirs is not None:
                count["outputs identical"] += ours == theirs
                count["outputs differ"] += ours != theirs
                ours_stable = ours_checks["byte-identical second pass"]
                theirs_stable = their_checks["byte-identical second pass"]
                count["only rattle stable"] += ours_stable and not theirs_stable
                count["only pg_format stable"] += theirs_stable and not ours_stable
                if scanned:
                    ours_preserved = ours_checks["tokens match"]
                    theirs_preserved = their_checks["tokens match"]
                    count["only rattle preserves tokens"] += ours_preserved and not theirs_preserved
                    count["only pg_format preserves tokens"] += theirs_preserved and not ours_preserved

            issues = (
                ours_error
                or not ours_checks.get("byte-identical second pass", False)
                or not ours_checks.get("lexer round trip", False)
                or not ours_checks.get("native tokens match", False)
                or (scanned and not ours_checks.get("tokens match", False))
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
