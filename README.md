# rattle-pgfmt

A PostgreSQL stdin-to-stdout formatter prototype written in [Rattle], Anthropic's
Rust-like research language. Rattle checks contracts in the AnTT proof assistant
and targets x86-64 Linux.

## Build

Use x86-64 Linux with AVX2, Bash, GNU tools, GCC, rustup, and Bazelisk 1.30 or
another Bazelisk capable of selecting Bazel 9.3.1. Upstream estimates four to six
hours and 32 GiB RAM for a source bootstrap on a 12-core host.

Run from the formatter checkout. These commands use the directory layout in
[MODULE.bazel](MODULE.bazel).

```sh
mkdir -p ../../anthropics
git clone https://github.com/anthropics/rattle ../../anthropics/rattle
git -C ../../anthropics/rattle checkout 3237c1496bb7566637d2bacf51c67d8c984d4e56
(cd ../../anthropics/rattle/antt && rustup target add x86_64-unknown-linux-musl)
(cd ../../anthropics/rattle/rattle && nice -n 19 ionice -c3 ./bootstrap.sh)
nice -n 19 ionice -c3 bazelisk build //:pgfmt
```

The bootstrap produces `../../anthropics/rattle/rattle/build/rattle`. The final
Bazel command uses the proof-checking build rules with cached upstream proof
tarballs disabled. Build instructions and bootstrap assumptions are in the
[upstream guide](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md).

## Run

After a successful build:

```sh
printf 'select a,b from t where a>1;\n' | bazel-bin/pgfmt
bazel-bin/pgfmt -s 2 -u 1 -w 80 < query.sql
```

`-s` sets the indent width (default 4). `-u 0|1|2` keeps, lowercases or uppercases
recognized keywords (default 2). `-w` sets a soft wrap width (default 0, disabled).
`--nocomment` explicitly permits comment removal. The scanner treats dollar-quoted
bodies as opaque, including PL/pgSQL and SQL bodies at this stage. The formatter
preserves complete scripts that contain psql commands or COPY syntax as a
conservative way to handle their line-sensitive input.

## Verification status

The lexer contracts in [src/lex.rt](src/lex.rt) state progress, byte partition,
and exact reassembly of the original input. [specs/Guard.antt](specs/Guard.antt)
models the guard around a deterministic layout proposal. Its theorems describe
preservation of a token projection and fixed-point behavior under the guard's
acceptance conditions. Linking those conditions to the concrete PostgreSQL
scanner and layout implementation is open. See [SCORECARD.md](SCORECARD.md) for
the measured status of the formatter and the corpus.

Rattle and AnTT are research previews with known soundness holes and frontend
miscompilations. The trusted base includes the frontend that lowers Rattle
source to MIR, AnTT and its cache, the bootstrapped compiler and build driver,
the library contracts, the x86 and Linux models, and the Bazel build. Resource
exhaustion can still abort a program. See the [upstream threat model].

## Compare against pg_format

Pass local corpus paths. The harness uses Python 3 with `pglast` and the
`pg_format` executable from pgFormatter (available as `nixpkgs#pgformatter`).
The corpora stay in their source checkouts.

```sh
python3 tools/compare.py --formatter bazel-bin/pgfmt \
  --upstream /path/to/pgFormatter --migrations /path/to/migrations
```

`--diff` shows diffs for the public pgFormatter fixtures. The harness checks
strict PostgreSQL grammar and lexical token preservation independently.
Keyword spelling is compared case-insensitively and comments byte-for-byte.
A second formatter pass checks byte idempotence.

[Rattle]: https://github.com/anthropics/rattle
[upstream threat model]: https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md
