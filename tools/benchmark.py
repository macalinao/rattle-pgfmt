#!/usr/bin/env python3
"""Measure end-to-end formatter latency on public fixtures and synthetic SQL."""

import argparse
import csv
import math
from pathlib import Path
import statistics
import time

from compare import run, tokens


def measure(command, source, timeout):
    start = time.perf_counter()
    output, error = run(command, source, timeout)
    return time.perf_counter() - start, None if output is not None else error


def summarize(samples):
    times = sorted(seconds for _, seconds in samples)
    p95 = times[math.ceil(0.95 * len(times)) - 1]
    throughput = sum(size for size, _ in samples) / sum(times) / (1024 * 1024)
    return statistics.median(times) * 1000, p95 * 1000, throughput


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--formatter", required=True, type=Path)
    parser.add_argument("--pg-format", default="pg_format")
    parser.add_argument("--upstream", required=True, type=Path)
    parser.add_argument("--timeout", default=20, type=float)
    parser.add_argument("--large-timeout", default=180, type=float)
    parser.add_argument("--repeats", default=1, type=int)
    parser.add_argument("--csv", type=Path, help="write individual public fixture timings")
    args = parser.parse_args()
    if args.repeats < 1 or min(args.timeout, args.large_timeout) <= 0:
        parser.error("repeat count and timeouts must be positive")

    paths = sorted([
        *args.upstream.glob("t/test-files/*.sql"),
        *args.upstream.glob("t/pg-test-files/sql/*.sql"),
    ])
    fixtures = [(path.relative_to(args.upstream), source)
                for path in paths if tokens(source := path.read_bytes()) is not None]
    if not fixtures:
        parser.error("no scanner-accepted fixtures under --upstream")
    commands = ([str(args.formatter.resolve())], [args.pg_format, "-X", "-"])
    labels = ("Rattle", "pg_format")
    failures = [0, 0]
    samples = [[], []]
    rows = []
    for i in range(args.repeats):
        for j, (name, source) in enumerate(fixtures):
            order = (0, 1) if (i + j) % 2 == 0 else (1, 0)
            measured = {slot: measure(commands[slot], source, args.timeout) for slot in order}
            for slot in order:
                seconds, error = measured[slot]
                failures[slot] += error is not None
                if args.csv:
                    rows.append((name, i + 1, labels[slot], len(source), f"{seconds * 1000:.3f}", error))
            if all(error is None for _, error in measured.values()):
                for slot in order:
                    samples[slot].append((len(source), measured[slot][0]))

    if args.csv:
        with args.csv.open("w", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(["fixture", "pass", "formatter", "input_bytes", "elapsed_ms", "failure"])
            writer.writerows(rows)

    print(f"Fixtures: {len(fixtures)}; passes: {args.repeats}; paired successes: {len(samples[0])}", flush=True)
    for label, count, measured in zip(labels, failures, samples):
        if measured:
            median, p95, throughput = summarize(measured)
            print(f"{label}: median {median:.2f} ms, p95 {p95:.2f} ms, "
                  f"{throughput:.2f} MiB/s on paired successes, {count} failures")

    unit = (b"select a.id, b.amount from accounts a join balances b on a.id=b.id "
            b"and b.active=true where a.region='west' and b.amount>10 order by a.id;\n")
    large = unit * ((1024 * 1024) // len(unit))
    print(f"Synthetic SQL bytes: {len(large)}")
    for label, command in zip(labels, commands):
        seconds, error = measure(command, large, args.large_timeout)
        if error:
            print(f"{label}: {error} after {seconds:.2f} s")
        else:
            print(f"{label}: {seconds:.3f} s, {len(large) / (1024 * 1024) / seconds:.2f} MiB/s")


if __name__ == "__main__":
    main()
