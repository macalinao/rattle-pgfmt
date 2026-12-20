# Comparison scorecard

pgFormatter 5.11 ran with `-X` to disable local configuration. The public
inputs are the two fixture directories used by its regression driver at
[c12828d](https://github.com/darold/pgFormatter/tree/c12828d5aa6baa67fd2f12e388040403fa75184f).
The harness uses pglast 7.13 (PostgreSQL 17.7). The scanner compares token
kinds and byte spellings, folding PostgreSQL keywords in the outer
statement. For a recognized SQL or PL/pgSQL routine body it compares the
same inner token stream, including exact comments and literal spellings.
It compares the opening and closing dollar tags byte-for-byte and leaves
other dollar-quoted tokens opaque. It uses Latin-1 to recover byte positions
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
| pg_format preserves independent PostgreSQL tokens | 148 | 254 |
| Rattle output accepted by the strict parser | 208 | 323 |
| pg_format output accepted by the strict parser | 200 | 323 |
| Rattle byte-identical second pass | 369 | 323 |
| pg_format byte-identical second pass | 317 | 323 |
| Rattle stable, pg_format changes on successful rerun | 43 | 0 |
| Rattle output unchanged from input | 2 | 0 |
| Outputs byte-identical to each other | 11 | 66 |
| Outputs differ | 349 | 257 |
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
choices. Longer outputs were sampled at several positions. The reviewer
re-rated the 26 changed pairs after the first revision and the 12 changed
pairs after the second revision, and the 16 changed pairs after adding routine
body formatting, then re-rated those 16 pairs again after changing the
procedural layout. Each revision used a fresh A/B ordering.
The reviewer carried forward judgments for unchanged pairs. The rubric was
statement and clause boundaries, grouping, indentation, and coherent script
and routine layout. Ties counted toward the target. Seed `20261220` sampled
40 of 361 scanner-accepted fixtures. The final A/B ordering used seed
`711058`. **Rattle was at least as readable on 20 of 40** (5 preferred,
15 ties, 19 pg_format preferred, 1 unavailable). The first routine-body
revision scored 18 of 40. The target is 36 of 40.

Regenerate the full side-by-side output and unified diff for each pair with
the same pinned upstream checkout and checked formatter. The output
directory must be new. Read `pairs.md` before opening `reveal.json`.

```sh
scratch=$(mktemp -d)
python3 tools/blind_compare.py --formatter bazel-bin/pgfmt --pg-format pg_format \
  --upstream /path/to/pgFormatter --seed 20261220 --order-seed 711058 --count 40 --out "$scratch/pairs"
```

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `ex50.sql` | pg_format | Better nested loop and predicate indentation |
| 2 | `create_role.sql` | tie | Role and grant statements comparably scannable |
| 3 | `ex17.sql` | pg_format | Clearer routine blocks and sequence options |
| 4 | `create_table_like.sql` | pg_format | Separates introductory comments and table definitions |
| 5 | `plancache.sql` | pg_format | Clearer partition clauses and prepared statements |
| 6 | `sysviews.sql` | tie | Similar SELECT and clause structure |
| 7 | `ex26.sql` | pg_format | Prepared INSERT and UPDATE clauses stand apart |
| 8 | `plpgsql.sql` | pg_format | More consistent procedural nesting |
| 9 | `macaddr.sql` | tie | Similar SELECT layout, with different comment placement |
| 10 | `ex3.sql` | tie | Both split BEGIN and OPEN FOR into readable lines |
| 11 | `select_distinct_on.sql` | pg_format | Keeps the DISTINCT ON keys and projected expressions separate |
| 12 | `ex5.sql` | pg_format | Breaks up the long INSERT and aligns VALUES |
| 13 | `async.sql` | tie | Same notification call and SELECT structure |
| 14 | `ex48.sql` | pg_format | Rule actions and operator arguments easier to find |
| 15 | `hash_index.sql` | Rattle | psql commands retain their own lines and syntax |
| 16 | `ex2.sql` | pg_format | Separates ELSE from its statement |
| 17 | `brin.sql` | pg_format | More structured procedural control flow |
| 18 | `prepare.sql` | pg_format | Consistent clause and value list indentation |
| 19 | `memoize.sql` | tie | Comparable joins and outer SQL clauses |
| 20 | `indirect_toast.sql` | Rattle | Retains separate psql command lines |
| 21 | `ex101.sql` | tie | Both group arithmetic subqueries clearly; A gives the inline block comment more space |
| 22 | `ex22.sql` | tie | Same visible layout |
| 23 | `nls.sql` | Rattle | Preserves psql command lines; B indents the routine more clearly |
| 24 | `maintain_every.sql` | tie | Similar statement and clause layout |
| 25 | `identity.sql` | Rattle | Separates adjacent INSERT statements |
| 26 | `ex107.sql` | Rattle | Preserves the end-of-line comment beside its query and indents the body |
| 27 | `create_cast.sql` | pg_format | Separates optional CAST clauses more clearly |
| 28 | `multirangetypes.sql` | tie | Comparable function calls and SELECT lists |
| 29 | `errors.sql` | pg_format | Separates aggregate arguments |
| 30 | `md5.sql` | tie | Same visible layout |
| 31 | `macaddr8.sql` | tie | Similar network-address queries and clause layout |
| 32 | `event_trigger_login.sql` | pg_format | Groups GRANT and event-trigger clauses |
| 33 | `brin_bloom.sql` | tie | Similar table definitions and multirow lists |
| 34 | `collate.linux.utf8.sql` | tie | Comparable collation and SELECT layout |
| 35 | `name.sql` | pg_format | Easier to follow procedural blocks |
| 36 | `ex113.sql` | unavailable | No two outputs |
| 37 | `copyselect.sql` | pg_format | Separates the COPY destination from its query |
| 38 | `interval.sql` | tie | Comparable interval query layout |
| 39 | `compression.sql` | pg_format | Groups storage options over separate lines |
| 40 | `ex78.sql` | pg_format | Aligns CASE actions and JOIN conditions |

## Representative diffs

Both formatters produce the following output for a two-action ALTER TABLE.

```sql
ALTER TABLE t
    ADD COLUMN a integer,
    ADD COLUMN b text;
```

DELETE filters now indent continuations under the predicate. INSERT starts
`ON CONFLICT` on a new line, while pg_format also breaks out the conflict
action and its assignments. Named window frames now capitalize their frame
keywords.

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

For a compact PL/pgSQL function, both formatters change whitespace inside the
body and indent the statement under BEGIN. The Rattle proof checks the same
inner token stream, so the lowercase body keywords stay unchanged.

```diff
--- pg_format
+++ Rattle
 CREATE OR REPLACE FUNCTION f ()
     RETURNS integer
     AS $$
-BEGIN
-    RETURN 1;
-END;
+begin
+    return 1;
+end;
 $$
-LANGUAGE plpgsql;
+    LANGUAGE plpgsql;
```

On the public `ex110.sql` fixture, Rattle produces the same bytes on the
second pass while pg_format changes them. The larger readability gaps are
procedural and SQL function bodies, clause recognition for statements
embedded in PREPARE and rule definitions, and grouping of DDL options.

In blind pair 26 (`ex107.sql`), Rattle's end-of-line comment stays attached
to the preceding SELECT.

```diff
--- Rattle
+++ pg_format
 SELECT
-    1; -- trailing
+    1;
+
+-- trailing
 SELECT
     2;
```

<details>
<summary>pgFormatter notice for the public fixture excerpt</summary>

Copyright (c) 2012-2026, Gilles Darold

Permission to use, copy, modify, and distribute this software and its
documentation for any purpose, without fee, and without a written agreement
is hereby granted, provided that the above copyright notice and this
paragraph and the following two paragraphs appear in all copies.

IN NO EVENT SHALL Gilles Darold BE LIABLE TO ANY PARTY FOR DIRECT, INDIRECT,
SPECIAL, INCIDENTAL, OR CONSEQUENTIAL DAMAGES, INCLUDING LOST PROFITS,
ARISING OUT OF THE USE OF THIS SOFTWARE AND ITS DOCUMENTATION, EVEN IF
Gilles Darold HAS BEEN ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

Gilles Darold SPECIFICALLY DISCLAIMS ANY WARRANTIES, INCLUDING, BUT NOT LIMITED
TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
PURPOSE. THE SOFTWARE PROVIDED HEREUNDER IS ON AN "AS IS" BASIS, AND Gilles Darold
HAS NO OBLIGATIONS TO PROVIDE MAINTENANCE, SUPPORT, UPDATES, ENHANCEMENTS,
OR MODIFICATIONS.

</details>
