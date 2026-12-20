# rattle-pgfmt

A PostgreSQL stdin-to-stdout formatter prototype written in [Rattle], Anthropic's
Rust-like research language. Rattle checks contracts in the AnTT proof assistant
and targets x86-64 Linux.

## Build

With Nix flakes enabled on x86-64 Linux, the flake pins Nixpkgs and Rattle
and verifies the SHA-256 of the independently reproduced bootstrap compiler. The package builds the same
`//:pgfmt` target, including the theorem and verdict actions.

```sh
nice -n 19 ionice -c3 nix build
nice -n 19 ionice -c3 nix run . < query.sql
nix develop
```

The development shell supplies Bazelisk, the pinned Rattle toolchain and
the comparison dependencies. It exports `RATTLE_WORKSPACE` for Bazel's
`--override_module=rattle="$RATTLE_WORKSPACE"` flag.

### Build from source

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

On NixOS, the upstream scripts expect a `/bin/bash`. On hosts where it is
absent, mount Bash in a private Bubblewrap namespace for the bootstrap. Use the
GNU coreutils from Nix ahead of Bazelisk's checksum helper for the Bazel build.

```sh
nix shell nixpkgs#bash nixpkgs#bubblewrap nixpkgs#coreutils nixpkgs#bazelisk
gnu=$(nix eval --raw nixpkgs#coreutils.outPath)
bash_exe=$(readlink -f "$(command -v bash)")
export PATH="$gnu/bin:$PATH"
with_bash() {
  nice -n 19 ionice -c3 bwrap --bind / / --tmpfs /usr/bin \
    --ro-bind "$bash_exe" /usr/bin/bash \
    --ro-bind "$(readlink -f /bin/sh)" /usr/bin/sh \
    --ro-bind "$gnu/bin/env" /usr/bin/env \
    --dev-bind /dev /dev --proc /proc --chdir "$PWD" "$@"
}
(cd ../../anthropics/rattle/rattle && with_bash /bin/bash ./bootstrap.sh)
```

For Bazel actions that start with an empty environment, provide a shell that
supplies the GNU tool directory and Bash's Nix store path.

```sh
scratch=$(mktemp -d)
cat > "$scratch/action-shell" <<EOF
#!$bash_exe
export PATH="$(dirname "$bash_exe"):$gnu/bin:/run/current-system/sw/bin:/usr/bin:/bin"
exec "$bash_exe" "\$@"
EOF
chmod u+x "$scratch/action-shell"
with_bash bazelisk --batch build --spawn_strategy=local \
  --shell_executable="$scratch/action-shell" --repo_env=PATH //:pgfmt
```

## Run

After a successful build:

```sh
printf 'select a,b from t where a>1;\n' | bazel-bin/pgfmt
bazel-bin/pgfmt -s 2 -u 1 -w 80 < query.sql
```

`-s` sets the indent width (default 4). `-u 0|1|2` keeps, lowercases or uppercases
recognized keywords (default 2). `-w` sets a soft wrap width (default 0, disabled).
`--nocomment` explicitly permits comment removal in the outer SQL. The formatter
keeps psql commands and inline COPY blocks verbatim while formatting the
surrounding SQL.
An inline COPY block must end with a `\.` line for formatting to resume.

The routine recognizer binds a top-level dollar-quoted `AS` body to an
adjacent `LANGUAGE SQL` or `LANGUAGE PLPGSQL` attribute in a
`CREATE FUNCTION` or `CREATE PROCEDURE` statement. A recognized body has the
same inner significant-token stream. Its opening and closing tags, comments,
and inner token spellings stay byte-exact. Bodies whose language cannot be
established by the recognizer retain their original bytes. The projection
recurses for nested recognized routines up to 32 levels and retains deeper
tokens verbatim.

## Verification status

- [Lexer step](src/lex.rt#L339) proves that the scanner
  follows its byte-level AnTT model, partitions the original bytes, and
  strictly shortens the remaining slice for nonempty input.
- [Lexer reassembly](src/lex.rt#L362) proves termination
  and byte-for-byte recovery of the input.
- [Token signatures](src/layout.rt#L165) exactly encode
  the concrete lexer model's significant tokens. [Token framing](specs/Tokens.antt#L40)
  proves that equal signatures have identical kinds, spellings, and boundaries.
- [Formatter contract](src/layout.rt#L1093) proves both cases. Outer tokens
  retain their ordered projection, including exact dollar tags and opaque
  literals. Recognized routine bodies retain the same inner token stream.
  The outer projection ignores whitespace, includes exact comment bytes by
  default, and folds unquoted ASCII words when case conversion is enabled.
  The inner projection always preserves comments and case.

The [renderer contract](src/layout.rt#L1053) proves that
the executable proposal implements the AnTT layout model. The
[publication guard](src/layout.rt#L1017) proves the exact
acceptance decision, including the token comparison and second proposed
layout. The [idempotence theorem](specs/Formatter.antt#L59) applies
to that model. The public formatter contract proves that its bytes equal the
model's output and that those bytes are a fixed point under the same options.
Together those clauses give byte-for-byte idempotence for two concrete calls.

The corpus checked idempotence on all 692 inputs. The independent PostgreSQL
scanner verified preservation on all 684 inputs it could scan, and the guard
accepted every one of them. Rattle was preferred or tied on 26 of 40 pairs in
the latest readability sample, with a target of 36. See the
[scorecard](SCORECARD.md) for comparative results and remaining layout gaps.

The first checked binary was built while the local source bootstrap was
running, using an [independently reproduced compiler] at the pinned Rattle
revision. The compiler executable matched the reported SHA-256
`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`.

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
  --upstream /path/to/pgFormatter --migrations /path/to/migrations \
  --require-accepted
```

`--diff` shows diffs for the public pgFormatter fixtures. `--require-accepted`
fails on any publication guard fallback on a scanner-accepted public fixture.
The harness checks
strict PostgreSQL grammar and lexical token preservation independently. The Rattle scanner checks byte round trips (`--reassemble`) and token
sequences (`--tokens`) for every fixture, including those the PostgreSQL scanner rejects.
Keyword spelling is compared case-insensitively and comments byte-for-byte.
A second formatter pass checks byte idempotence.

[Rattle]: https://github.com/anthropics/rattle
[upstream threat model]: https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md
[independently reproduced compiler]: https://github.com/anthropics/rattle/issues/13

## Benchmark

The public fixture benchmark measured 2.49 ms median per file for Rattle and
115.38 ms for pg_format. The synthetic 1 MiB case took 0.296 s and 17.790 s,
respectively. The [scorecard](SCORECARD.md#performance) gives the tested
revision, throughput, and failure counts.

```sh
python3 tools/benchmark.py --formatter bazel-bin/pgfmt \
  --upstream /path/to/pgFormatter --csv timings.csv
```

## Editor highlighting

GitHub highlights `.rt` files as Rust. The pinned Rattle checkout includes
[AnTT editor grammars] and has no Rattle grammar. For Rattle-specific keywords
and contracts, open this checkout in a VS Code extension development window.

```sh
code --extensionDevelopmentPath="$PWD/editors/vscode-rattle" .
```

The [Rattle TextMate grammar](editors/vscode-rattle/syntaxes/rattle.tmLanguage.json)
can also be loaded in other TextMate-compatible editors.

[AnTT editor grammars]: https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/editors
