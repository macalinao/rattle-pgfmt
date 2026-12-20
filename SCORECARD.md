# Comparison scorecard

pgFormatter 5.11 ran with `-X` to disable local configuration. The public
inputs are the two fixture directories used by its regression driver at
[c12828d](https://github.com/darold/pgFormatter/tree/c12828d5aa6baa67fd2f12e388040403fa75184f).
The harness uses pglast 7.13 (PostgreSQL 17.7). The scanner compares token
kinds and byte spellings, folding PostgreSQL keywords and comparing comments
and dollar-quoted tokens verbatim. It uses Latin-1 to recover byte positions
in legacy-encoded fixtures. The strict parser requires UTF-8.

| Measure | pgFormatter fixtures | Migrations |
| --- | ---: | ---: |
| Inputs | 369 | 323 |
| Inputs accepted by PostgreSQL's scanner | 361 | 323 |
| Inputs accepted by PostgreSQL's strict parser | 208 | 323 |
| Rattle accepted by the guard, scanner-accepted inputs | 361 | 323 |
| Rattle guard fallbacks, all inputs | 2 | 0 |
| Rattle byte round trips through the lexer | 369 | 323 |
| Rattle input/output token signatures equal | 369 | 323 |
| Rattle preserves independent PostgreSQL tokens | 361 | 323 |
| pg_format preserves independent PostgreSQL tokens | 126 | 236 |
| Rattle output accepted by the strict parser | 208 | 323 |
| pg_format output accepted by the strict parser | 200 | 323 |
| Rattle byte-identical second pass | 369 | 323 |
| pg_format byte-identical second pass | 317 | 323 |
| Rattle stable, pg_format changes on successful rerun | 43 | 0 |
| Rattle output unchanged from input | 2 | 0 |
| Outputs byte-identical to each other | 11 | 62 |
| Outputs differ | 349 | 261 |
| Rattle invocation failures | 0 | 0 |
| pg_format invocation failures | 9 | 0 |

All 531 strictly parseable inputs remained parseable. The previous layout
had 137 actual guard fallbacks on the 361 scanner-accepted fixtures
(136 passthroughs and one token mismatch). Two inputs still fall back, both
among the eight inputs rejected by PostgreSQL's scanner.

- `t/test-files/ex114.sql` — native input/output token mismatch on a mixed
  psql/COPY script with payload bytes that the standalone SQL scanner interprets
  as quotes and comments, plus a COPY FROM STDOUT section.
- `t/test-files/ex59.sql` — native input/output token mismatch on a MySQL
  script with client-side `DELIMITER` directives.

## Readability trial

One reviewer rated anonymized A/B excerpts before opening the reveal key.
The reviewer implemented the Rattle layout and could recognize some style
choices. Longer outputs were sampled at several positions. The rubric was
statement and clause boundaries, grouping, indentation, and coherent script
and routine layout. Ties counted toward the target. Seed `20261220` sampled
40 of 361 scanner-accepted fixtures. **Rattle was at least as readable on
17 of 40** (4 preferred, 13 ties, 22 pg_format preferred, 1 unavailable).
The target is 36 of 40.

Regenerate the full side-by-side output and unified diff for each pair with
the same pinned upstream checkout and checked formatter. The output
directory must be new. Read `pairs.md` before opening `reveal.json`.

```sh
scratch=$(mktemp -d)
python3 tools/blind_compare.py --formatter bazel-bin/pgfmt --pg-format pg_format \
  --upstream /path/to/pgFormatter --seed 20261220 --count 40 --out "$scratch/pairs"
```

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `ex50.sql` | pg_format | Body clauses and control flow separate |
| 2 | `create_role.sql` | tie | Role and grant statements similarly scannable |
| 3 | `ex17.sql` | pg_format | Routine bodies and sequence attributes are structured |
| 4 | `create_table_like.sql` | pg_format | Table definitions and following statements have clearer boundaries |
| 5 | `plancache.sql` | tie | Clearer DDL in A, better body layout in B |
| 6 | `sysviews.sql` | tie | Similar SELECT and clause structure |
| 7 | `ex26.sql` | pg_format | Prepared INSERT and UPDATE clauses stand apart |
| 8 | `plpgsql.sql` | pg_format | Declaration and control flow layout easier to scan |
| 9 | `macaddr.sql` | tie | Comparable type and SELECT layout |
| 10 | `ex3.sql` | pg_format | Separates OPEN FOR from its query |
| 11 | `select_distinct_on.sql` | pg_format | DISTINCT ON stays with the SELECT header |
| 12 | `ex5.sql` | pg_format | Coherent routine header and indented body |
| 13 | `async.sql` | tie | Same notification call and SELECT structure |
| 14 | `ex48.sql` | pg_format | Clearer operator and rule definitions |
| 15 | `hash_index.sql` | Rattle | psql commands retain their own lines and syntax |
| 16 | `ex2.sql` | pg_format | Keeps CREATE OR REPLACE together |
| 17 | `brin.sql` | pg_format | Structured routine control flow |
| 18 | `prepare.sql` | pg_format | Consistent clause and value list indentation |
| 19 | `memoize.sql` | tie | Both nested queries readable with different wrapping |
| 20 | `indirect_toast.sql` | Rattle | Restores scannable psql lines; A has clearer UPDATE clauses |
| 21 | `ex101.sql` | pg_format | More readable operator and subquery spacing |
| 22 | `ex22.sql` | tie | Same visible layout |
| 23 | `nls.sql` | Rattle | Preserves psql command lines; B indents the routine more clearly |
| 24 | `maintain_every.sql` | tie | Similar statement structure and SELECT clauses |
| 25 | `identity.sql` | Rattle | Separates adjacent INSERT statements |
| 26 | `ex107.sql` | pg_format | Keeps the inline comment beside its selected item |
| 27 | `create_cast.sql` | pg_format | SQL body and CAST definitions are easier to read |
| 28 | `multirangetypes.sql` | tie | Similar clause structure and readable function calls |
| 29 | `errors.sql` | pg_format | Aggregate arguments stand on separate lines |
| 30 | `md5.sql` | tie | Same visible layout |
| 31 | `macaddr8.sql` | tie | Similar network-address query layout |
| 32 | `event_trigger_login.sql` | pg_format | Consistent routine body indentation |
| 33 | `brin_bloom.sql` | tie | Similar table definition and multirow VALUES layout |
| 34 | `collate.linux.utf8.sql` | tie | Similar SELECT and collation structure |
| 35 | `name.sql` | pg_format | Easier to follow procedural blocks |
| 36 | `ex113.sql` | unavailable | No two outputs |
| 37 | `copyselect.sql` | pg_format | COPY destination easier to distinguish from the query |
| 38 | `interval.sql` | pg_format | Consistent direction keyword case |
| 39 | `compression.sql` | pg_format | Clearer grouped storage options |
| 40 | `ex78.sql` | pg_format | Keeps CREATE OR REPLACE together |

## Representative diffs

Both formatters produce the following output for a two-action ALTER TABLE.

```sql
ALTER TABLE t
    ADD COLUMN a integer,
    ADD COLUMN b text;
```

For a psql command followed by a query, the Rattle output retains the
backslash required by psql and keeps the query on its own lines.

```diff
--- pg_format
+++ Rattle
-getenv var PGDATABASE
+\getenv var PGDATABASE
 SELECT
     1;
```

For a compact PL/pgSQL function, pg_format formats the body and keeps
`CREATE OR REPLACE` together. The Rattle proof currently preserves the exact
bytes of the dollar-quoted token.

```diff
--- pg_format
+++ Rattle
-CREATE OR REPLACE FUNCTION f ()
+CREATE
+OR REPLACE FUNCTION f ()
     RETURNS integer
-    AS $$
-BEGIN
-    RETURN 1;
-END;
-$$
-LANGUAGE plpgsql;
+    AS $$begin return 1; end;$$
+    LANGUAGE plpgsql;
```

On the public `ex110.sql` fixture, Rattle produces the same bytes on the
second pass while pg_format changes them. The larger readability gaps are
procedural and SQL function bodies, clause recognition for statements
embedded in PREPARE and rule definitions, and grouping of DDL options.
