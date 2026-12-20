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
| Outputs byte-identical to each other | 19 | 114 |
| Outputs differ | 341 | 209 |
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

## Performance

The sequential benchmark on x86-64 Linux ran both executables once per
scanner-accepted public fixture, with their invocation order alternating.
It includes process startup and stdin/stdout. The 352 successful pairs
contribute to latency and throughput. The other nine all failed on the
pg_format side. The large case repeats an original SELECT and JOIN statement
to make 1,048,524 bytes of SQL.

| Formatter | Median fixture | P95 fixture | Public throughput | Large file | Large throughput |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rattle (`5ec8379`) | 2.49 ms | 13.71 ms | 3.00 MiB/s | 0.296 s | 3.37 MiB/s |
| pg_format 5.11 | 115.38 ms | 1165.72 ms | 0.04 MiB/s | 17.790 s | 0.06 MiB/s |

In the baseline profile, diagnostic timings on the same large input were about 42 ms each for lexer
reassembly and token projection. The full formatter took 470 ms in that
profile, concentrating most wall time in the guarded renderer. Timing
varies with other workloads on the host.

The optimized renderer skips the routine-body scan for candidate SQL with
no dollar delimiter. Seven alternating 1 MiB runs measured a median of
580 ms before the change and 522 ms after it (10% lower elapsed time). All
692 corpus outputs were byte-identical to the preceding formatter.

For the embedded-statement revision, an alternating comparison against
`b2da041` ran three passes over all 361 scanner-accepted public fixtures
and seven passes on the same 1 MiB input. It measured the two checked
binaries on the same host, including process startup and captured stdout.

| Build | Median fixture | P95 fixture | Public throughput | Median 1 MiB | Large throughput |
| --- | ---: | ---: | ---: | ---: | ---: |
| `b2da041` | 1.346 ms | 15.184 ms | 3.883 MiB/s | 0.406 s | 2.468 MiB/s |
| Embedded statements | 1.474 ms | 16.089 ms | 3.562 MiB/s | 0.391 s | 2.520 MiB/s |

The same alternating benchmark on the routine-declaration revision measured
1.449 ms median, 16.786 ms p95, 3.468 MiB/s and 0.451 s median on the 1 MiB
case. The paired baseline run measured 1.417 ms, 15.426 ms, 3.695 MiB/s and
0.395 s respectively.

On the DDL and command-clause revision, those measures were 2.293 ms,
20.946 ms, 2.604 MiB/s and 0.512 s. The paired baseline measured 1.995 ms,
18.516 ms, 2.897 MiB/s and 0.420 s. The largest same-host slowdown among
these measures was 1.22× on the 1 MiB input.

On the cursor and schema revision, a rerun measured 3.350 ms median,
23.992 ms p95, 2.054 MiB/s and 0.643 s median on the 1 MiB input. The
alternating baseline measured 3.121 ms, 21.617 ms, 2.252 MiB/s and 0.474 s.
The 1 MiB slowdown was 1.36× in that run and 1.39× in the first paired run.
The absolute large-file latency exceeded twice the historical 0.296 s in
both runs. Concurrent host workloads also raised the paired baseline.

The policy and enum revision avoids keyword scans when the current token
cannot start a header break or a parenthesized group. In the same
alternating benchmark it measured 1.176 ms median, 14.186 ms p95,
3.975 MiB/s, and 0.347 s on 1 MiB. The paired baseline measured 1.237 ms,
14.682 ms, 4.047 MiB/s and 0.364 s. The 1 MiB result is also within 2× of
the historical 0.296 s.

The cursor, rule, and multi-target command revision measured 1.543 ms
median, 16.101 ms p95, 3.437 MiB/s, and 0.405 s median on 1 MiB. The
alternating baseline measured 1.522 ms, 15.312 ms, 3.525 MiB/s and 0.391 s.
The large input took 1.04× the paired baseline time and 1.37× the historical
0.296 s.

During the SELECT projection revision's first paired run, the baseline
also slowed to 0.996 s on 1 MiB and the candidate took 0.811 s. The rerun
measured 1.812 ms median, 20.774 ms p95, 2.733 MiB/s and 0.380 s median on
1 MiB. Its alternating baseline measured 1.816 ms, 18.846 ms,
2.899 MiB/s and 0.397 s. The rerun was within 2× of the historical large
input timing.

A cold checked Bazel build with Bazel and external repositories already
provisioned took 391.4 seconds and ran 59 actions. The following warm
invocation took 15.6 seconds and ran one action. These timings exclude
external downloads and compiler bootstrapping. The pinned Nix build ran all 59 Bazel actions
in 398.0 seconds after fetching its fixed dependencies.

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

## JOIN predicate review

The fresh sample seed was `20261221` and the A/B order seed was `931173`.
Rattle was at least as readable on **21 of 40** (8 preferred, 13 ties,
18 pg_format preferred, 1 unavailable). The reviewer applied the same
excerpt-based rubric. On the preceding seed `20261220`, the reviewer
re-rated the four changed pairs using order seed `950642` and carried forward
the other judgments. The result remained **20 of 40**.

Regenerate the side-by-side output and full diffs with the command above
and the relevant sample and A/B order seeds.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `collate.windows.win1252.sql` | unavailable | One formatter did not produce output |
| 2 | `ex86.sql` | tie | Comparable INSERT and subquery indentation |
| 3 | `create_aggregate.sql` | pg_format | Separates aggregate options into readable lists |
| 4 | `ex88.sql` | pg_format | More structured nested VALUES |
| 5 | `vacuum_parallel.sql` | tie | Comparable index and SELECT layout |
| 6 | `ex29.sql` | pg_format | Exposes deeply nested boolean expressions |
| 7 | `copyencoding.sql` | Rattle | Retains separate psql command lines |
| 8 | `md5.sql` | tie | Same visible layout |
| 9 | `memoize.sql` | tie | Comparable nested joins and query clauses |
| 10 | `explain.sql` | pg_format | Keeps partition bounds together |
| 11 | `compression.sql` | pg_format | Groups storage parameters separately |
| 12 | `int4.sql` | pg_format | Separates INSERT targets from VALUES |
| 13 | `oid.sql` | tie | Comparable table and query layout |
| 14 | `ex69.sql` | tie | Comparable SQL layout |
| 15 | `ex75.sql` | Rattle | Shows the second CTE closing delimiter |
| 16 | `ex116.sql` | Rattle | Keeps multi-character operators visually intact |
| 17 | `ex125.sql` | pg_format | Separates nested CTE and query boundaries |
| 18 | `limit.sql` | pg_format | Groups EXPLAIN options and cursor statements |
| 19 | `ex55.sql` | pg_format | More clearly separates clauses inside the routine |
| 20 | `delete.sql` | pg_format | Keeps DELETE FROM and the target together |
| 21 | `generated_virtual.sql` | tie | Similar DDL and ALTER action grouping |
| 22 | `ex12.sql` | tie | Comparable UPDATE and psql layout |
| 23 | `unicode.sql` | Rattle | Keeps Unicode escapes and psql commands easy to identify |
| 24 | `bitmapops.sql` | tie | Comparable index and query organization |
| 25 | `ex60.sql` | tie | Comparable expression and range-query layout |
| 26 | `tablespace.sql` | pg_format | Groups tablespace options separately |
| 27 | `ex119.sql` | Rattle | Keeps consecutive routine definitions aligned |
| 28 | `partition_info.sql` | tie | Comparable partition-tree query layout |
| 29 | `init_privs.sql` | pg_format | Keeps GRANT SELECT privileges on a single line |
| 30 | `ex80.sql` | pg_format | Structures the DDL inside the DO block |
| 31 | `create_cast.sql` | pg_format | Separates CAST clauses and quoted body statements |
| 32 | `indexing.sql` | pg_format | Keeps partition bounds and partition strategies grouped |
| 33 | `type_sanity.sql` | Rattle | Keeps the psql preamble and following SQL separate |
| 34 | `ex81.sql` | tie | Same comment and column alignment |
| 35 | `ex38.sql` | pg_format | Separates trigger timing, events and action |
| 36 | `timestamp.sql` | tie | Comparable timestamp statements and INSERT layout |
| 37 | `ex126.sql` | Rattle | Gives consecutive INSERTs separate lines |
| 38 | `generated_stored.sql` | pg_format | Groups partition bounds apart from the next command |
| 39 | `ex13.sql` | pg_format | More clearly separates recursive column lists and nested statements |
| 40 | `ex94.sql` | Rattle | Keeps quoted identifiers and query structure readable |


## Procedural branch review

Fresh sample seed `20261222`, A/B order seed `812967`. Rattle was at least
as readable on **24 of 40** (8 preferred, 16 ties, 15 pg_format preferred,
1 unavailable). The eight changed pairs from seed `20261220` were re-rated
with order seed `812960`, bringing that sample to 22 of 40. The three changed
pairs from seed `20261221` were re-rated with order seed `812961`, leaving it
at 21 of 40. The same reviewer and excerpt rubric were used throughout.
The command in the first trial regenerates the paired diffs with these seeds.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `ex110.sql` | tie | Similar CTE and query clause layout |
| 2 | `insert_conflict.sql` | pg_format | Separates partition bounds from table definitions |
| 3 | `create_schema.sql` | pg_format | Separates schema authorization and nested definitions |
| 4 | `ex122.sql` | Rattle | Keeps the encoded literal prefix adjacent |
| 5 | `largeobject.sql` | Rattle | Keeps psql commands on separate lines |
| 6 | `ex103.sql` | pg_format | Clearer boundaries around nested array subqueries |
| 7 | `ex124.sql` | pg_format | Gives the DO block visible indentation |
| 8 | `ex21.sql` | pg_format | Keeps psql command boundaries |
| 9 | `geometry.sql` | tie | Similar spatial query clause layout |
| 10 | `ex69.sql` | tie | Comparable COPY and query layout |
| 11 | `subscription.sql` | Rattle | Retains separate psql preamble lines |
| 12 | `create_table_like.sql` | pg_format | Separates introductory comments and definitions |
| 13 | `ex78.sql` | tie | Similar outer JOIN and procedural CASE alignment |
| 14 | `hash_part.sql` | tie | Comparable hash expression and SELECT layout |
| 15 | `rowsecurity.sql` | tie | Comparable predicate and policy layout |
| 16 | `ex5.sql` | pg_format | Splits the long INSERT before VALUES |
| 17 | `hash_index.sql` | Rattle | Keeps psql preamble on its own line |
| 18 | `ex75.sql` | Rattle | Shows CTE closing delimiters clearly |
| 19 | `ex104.sql` | tie | Same visible command and comment layout |
| 20 | `matview.sql` | tie | Comparable SELECT and materialized view statements |
| 21 | `ex96.sql` | tie | Comparable nested query structure |
| 22 | `create_table.sql` | pg_format | Keeps partition clauses and bounds grouped |
| 23 | `collate.utf8.sql` | tie | Comparable collation queries |
| 24 | `txid.sql` | tie | Comparable transaction and SELECT layout |
| 25 | `create_view.sql` | unavailable | One formatter did not produce output |
| 26 | `maintain_every.sql` | tie | Comparable table definitions and queries |
| 27 | `ex53.sql` | pg_format | Separates conflict actions and their assignments |
| 28 | `index_including_gist.sql` | tie | Comparable index and query layout |
| 29 | `encoding.sql` | Rattle | Avoids runaway indentation in the script |
| 30 | `groupingsets.sql` | pg_format | Breaks up long VALUES lists |
| 31 | `ex74.sql` | Rattle | Gives the CTE closing delimiter a clear boundary |
| 32 | `ex70.sql` | pg_format | Formats the long TRUNCATE target list |
| 33 | `ex102.sql` | tie | Clearer subqueries in A, clearer WITHIN GROUP in B |
| 34 | `publication.sql` | tie | Comparable publication and permission statements |
| 35 | `oidjoins.sql` | pg_format | Clearly nests the loops and conditionals |
| 36 | `dbsize.sql` | pg_format | Separates VALUES rows |
| 37 | `create_cast.sql` | pg_format | Groups CAST options and routine clauses |
| 38 | `ex62.sql` | tie | Same visible layout |
| 39 | `btree_index.sql` | Rattle | Retains distinct psql command lines |
| 40 | `ex30.sql` | pg_format | More structured procedural bodies |


## Grouped DDL review

Fresh sample seed `20261223`, A/B order seed `812983`. Rattle was at least
as readable on **24 of 40** (8 preferred, 16 ties, 15 pg_format preferred,
1 unavailable). The prior sample packets were regenerated with their
original sample seeds `20261220`, `20261221`, and `20261222` and new
A/B order seeds `812980`, `812981`, and `812982` respectively. Re-rating the
17, 13, and 12 changed pairs gave **22 of 40**, **25 of 40**, and **24 of
40**. The preceding scores had been 22, 21, and 24.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `ex80.sql` | pg_format | Makes nested DO definitions easy to scan |
| 2 | `ex23.sql` | tie | Same visible layout |
| 3 | `ex118.sql` | pg_format | Splits trigger timing, target and action |
| 4 | `ex79.sql` | pg_format | Separates MERGE branches and actions |
| 5 | `copyselect.sql` | pg_format | Places the COPY destination on its own line |
| 6 | `ex26.sql` | pg_format | Separates embedded PREPARE commands |
| 7 | `date.sql` | Rattle | Keeps inline explanations attached |
| 8 | `database.sql` | tie | Comparable ALTER DATABASE statements |
| 9 | `encoding.sql` | Rattle | Avoids runaway indentation after psql commands |
| 10 | `horology.sql` | tie | Comparable date and time query layout |
| 11 | `ex25.sql` | tie | Both group storage options |
| 12 | `ex72.sql` | pg_format | Keeps the routine SET attribute together |
| 13 | `partition_info.sql` | tie | Comparable partition-tree queries |
| 14 | `ex120.sql` | pg_format | Separates grouped query expressions |
| 15 | `brin_multi.sql` | tie | Comparable table and query layout |
| 16 | `rowsecurity.sql` | tie | Comparable policy and query indentation |
| 17 | `collate.utf8.sql` | tie | Comparable collation query layout |
| 18 | `ex7.sql` | pg_format | Keeps array expressions together |
| 19 | `polymorphism.sql` | tie | Both structure aggregate options and function clauses |
| 20 | `ex119.sql` | Rattle | Keeps successive routine declarations aligned |
| 21 | `collate.icu.utf8.sql` | unavailable | One formatter did not produce output |
| 22 | `create_function_c.sql` | Rattle | Keeps psql commands distinct from SQL |
| 23 | `ex11.sql` | pg_format | Gives more structure to the DO body |
| 24 | `ex123.sql` | Rattle | Makes literal and expression boundaries clearer |
| 25 | `ex121.sql` | Rattle | Keeps escaped psql separators in their statements |
| 26 | `ex16.sql` | tie | Comparable table constraints and index layout |
| 27 | `case.sql` | tie | Comparable CASE and query layout |
| 28 | `ex64.sql` | pg_format | Indents the declaration list |
| 29 | `plancache.sql` | tie | Both keep partition bounds visible |
| 30 | `rowtypes.sql` | pg_format | Groups composite types and EXPLAIN options |
| 31 | `indirect_toast.sql` | Rattle | Keeps psql and SQL lines distinct |
| 32 | `namespace.sql` | pg_format | Separates nested schema definitions |
| 33 | `ex88.sql` | pg_format | More clearly separates VALUES and subqueries |
| 34 | `tsrf.sql` | tie | Comparable SELECT lists and aggregates |
| 35 | `prepare.sql` | pg_format | Separates prepared command arguments and clauses |
| 36 | `box.sql` | tie | Comparable spatial query layout |
| 37 | `create_type.sql` | Rattle | Avoids growing indentation across routine definitions |
| 38 | `ex110.sql` | tie | Comparable CTE and query indentation |
| 39 | `ex60.sql` | tie | Comparable column and range-query layout |
| 40 | `ex1.sql` | pg_format | More clearly nests the CASE expressions |


### Losses in the grouped DDL sample

The table assigns each loss to its dominant cause. The unavailable reference
run is tracked separately.

| Cause | Fixture | Observed layout difference |
| --- | --- | --- |
| Embedded statements (7) | `copyselect.sql` | The destination follows the closing query parenthesis on the same line. |
| | `ex26.sql` | PREPARE leaves embedded INSERT and UPDATE headers and their actions on the declaration line. |
| | `ex120.sql` | The innermost GROUPING SETS and aggregate groups stay on dense lines. |
| | `ex7.sql` | Nested array subqueries and adjacent array expressions lack clear boundaries. |
| | `ex88.sql` | Nested VALUES rows and subquery lists run together. |
| | `prepare.sql` | Prepared statements and multiline EXECUTE arguments lack distinct boundaries. |
| | `ex1.sql` | Deep CASE expressions inside nested queries have weaker visual scope. |
| Routine bodies (4) | `ex80.sql` | The unqualified DO body retains dense CREATE TABLE statements. |
| | `ex72.sql` | The routine SET attribute breaks before FROM CURRENT. |
| | `ex11.sql` | The unqualified DO body retains compact nested statements. |
| | `ex64.sql` | PL/pgSQL DECLARE entries do not indent under their header. |
| DDL and command clauses (4) | `ex118.sql` | CREATE TRIGGER keeps timing, event, target, and action together. |
| | `ex79.sql` | MERGE does not consistently break before WHEN and its actions. |
| | `rowtypes.sql` | Composite type members and EXPLAIN options remain inline. |
| | `namespace.sql` | CREATE SCHEMA leaves nested DDL on the authorization line. |
| Reference unavailable (1) | `collate.icu.utf8.sql` | pg_format exceeded the trial's 20-second timeout. |

## Embedded statements

The renderer now keeps nested query state within its own group. This puts
nested CTEs and their consuming INSERT on separate lines, keeps array
elements in their brackets, separates rows in a derived VALUES table, and
gives the embedded PREPARE statement and COPY destination separate lines.
A block comment followed by a newline keeps that boundary.

Bazel checked the theorem and verdict in a normal build. The comparison
reported zero publish-guard fallbacks on 361 scanner-accepted public
fixtures and 323 migration inputs. All 692 native round trips, native token
checks and second passes succeeded. The two scanner-rejected fallbacks
above still account for all guard fallbacks.

The same reviewer generated a fresh 40-fixture sample and re-rated changed
pairs from all four earlier samples after shuffling the A/B order. The earlier
judgments carried forward for byte-identical pairs. For the fresh seed, seven
changed pairs were re-rated after a final indentation adjustment. Rattle was
**at least as readable on 26 of 40** fresh pairs (19 preferred and seven ties).
The target is 36 of 40.

| Sample seed | Final A/B order seed | Previous at least as readable | Rattle | Tie | pg_format | Unavailable | At least as readable |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261220 | 821100 | 22 | 12 | 15 | 12 | 1 | 27 |
| 20261221 | 821101 | 25 | 13 | 13 | 13 | 1 | 26 |
| 20261222 | 821102 | 24 | 10 | 16 | 13 | 1 | 26 |
| 20261223 | 821103 | 24 | 14 | 14 | 11 | 1 | 28 |
| 20261224 | 821104 | — | 19 | 7 | 14 | 0 | 26 |

The fresh pairs are below. Use the trial command above with each sample and
order seed to regenerate all outputs and unified diffs.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `drop_operator.sql` | pg_format | Operator definitions remain recognizable across the script |
| 2 | `temp.sql` | pg_format | Nested DO statements and cleanup are easier to follow |
| 3 | `ex110.sql` | tie | Both separate the nested query and routine header clearly |
| 4 | `ex48.sql` | pg_format | Rule actions have visible boundaries |
| 5 | `ex122.sql` | Rattle | Keeps the bit literal and function call together |
| 6 | `partition_join.sql` | tie | Both separate join clauses and EXPLAIN options clearly |
| 7 | `btree_index.sql` | Rattle | psql commands and the following statements have clear boundaries |
| 8 | `psql.sql` | Rattle | Keeps extended-protocol commands and SQL on recognizable lines |
| 9 | `ex87.sql` | Rattle | Aligns join targets with the surrounding nested query body |
| 10 | `ex123.sql` | Rattle | String literal columns and adjacent comments remain legible |
| 11 | `identity.sql` | pg_format | Separates the ALTER TABLE and sequence actions |
| 12 | `aggregates.sql` | Rattle | psql prelude stays distinct from SQL |
| 13 | `ex29.sql` | pg_format | Separates a deeply parenthesized predicate into readable conditions |
| 14 | `advisory_lock.sql` | tie | The advisory-lock queries have comparable layout |
| 15 | `json_encoding.sql` | Rattle | Keeps short NOT IN and trailing comments together |
| 16 | `create_misc.sql` | Rattle | Keeps INHERITS readable in a compact statement |
| 17 | `matview.sql` | tie | Both make the main query easy to find |
| 18 | `ex96.sql` | pg_format | Nested joins and set operands have clearer scope |
| 19 | `predicate.sql` | Rattle | Simple EXPLAIN statements stay compact ahead of each query |
| 20 | `portals_p2.sql` | pg_format | Indentation distinguishes cursor declarations from their queries |
| 21 | `ex116.sql` | Rattle | Groups custom operator names and operands coherently |
| 22 | `json.sql` | Rattle | Preserves inline comments and compact JSON operations |
| 23 | `ex67.sql` | tie | The sampled layouts are equivalent |
| 24 | `ex47.sql` | pg_format | Trigger and rule actions remain easier to scan |
| 25 | `ex23.sql` | tie | The sampled layouts are equivalent |
| 26 | `expressions.sql` | Rattle | Keeps short expressions together and aligns routine attributes |
| 27 | `union.sql` | Rattle | Indents derived VALUES rows and keeps the nested set operation under its JOIN |
| 28 | `random.sql` | pg_format | Indents the procedural declaration list clearly |
| 29 | `euc_kr.sql` | Rattle | The conditional psql directives each have their own line |
| 30 | `ex76.sql` | pg_format | UPDATE assignments have clear boundaries in ON CONFLICT |
| 31 | `event_trigger_login.sql` | pg_format | Keeps GRANT and trigger actions easy to find |
| 32 | `xml.sql` | Rattle | Keeps psql directives and XML test sections distinct |
| 33 | `ex6.sql` | pg_format | Consistently spaces table constraints and references |
| 34 | `ex124.sql` | Rattle | Keeps complex dollar-quoted expressions recognizable |
| 35 | `ex50.sql` | pg_format | The declarations stand out as a block |
| 36 | `circle.sql` | tie | Comparison predicates and the short inserts are comparably readable |
| 37 | `fast_default.sql` | Rattle | Keeps compact calls and separates ALTER TABLE actions |
| 38 | `psql_pipeline.sql` | Rattle | Keeps protocol commands distinct from SQL |
| 39 | `ex17.sql` | pg_format | Indents the declaration list in the routine |
| 40 | `collate.sql` | Rattle | Comments and short EXPLAIN statements remain near their subject |

The remaining fresh losses include unindented routine declarations, dense
trigger and rule actions, and embedded cursor queries and ON CONFLICT
assignments. Unqualified DO bodies stay opaque under the language-binding
rule. Recognized routine bodies retain the same inner token stream.

This synthetic diff shows how the renderer now keeps arrays compact and
indents rows inside a derived VALUES relation.

```diff
 SELECT
     q.k,
-    array[1,
-    2,
-    3]
-FROM (VALUES (1), (2), (3)) AS q(k);
+    array[1, 2, 3]
+FROM (
+    VALUES (1),
+        (2),
+        (3)) AS q(k);
```

## Routine declarations

Recognized SQL and PL/pgSQL bodies now indent declaration lists, including
lists inside a nested block. Procedural branch boundaries start a new SQL
statement for layout purposes. Routine attributes keep `SET … FROM CURRENT`
together. Dollar-quoted routines retain the same inner token stream, and
unqualified DO bodies remain opaque.

The checked Bazel build and corpus rerun retained zero guard fallbacks on
361 public fixtures and 323 migration inputs that PostgreSQL's scanner
accepted. All 692 native round trips, token checks and second passes
succeeded. The two scanner-rejected fallbacks and the main comparison
counts stayed the same.

The reviewer shuffled A/B ordering and re-rated changed pairs on every old
seed. The fresh sample scored **26 of 40**, with 12 Rattle preferences and 14
ties. All prior sample scores held or improved.

| Sample seed | A/B order seed | Previous at least as readable | Rattle | Tie | pg_format | Unavailable | At least as readable |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261220 | 821200 | 27 | 13 | 17 | 9 | 1 | 30 |
| 20261221 | 821201 | 26 | 14 | 12 | 13 | 1 | 26 |
| 20261222 | 821202 | 26 | 11 | 16 | 12 | 1 | 27 |
| 20261223 | 821203 | 28 | 15 | 15 | 9 | 1 | 30 |
| 20261224 | 821204 | 26 | 20 | 9 | 11 | 0 | 29 |
| 20261225 | 821205 | — | 12 | 14 | 14 | 0 | 26 |

Use the trial command above with these seeds to regenerate the complete
side-by-side output and diffs.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `temp.sql` | pg_format | Nested DO statements and cleanup are easier to follow |
| 2 | `create_role.sql` | pg_format | Keeps permissions and connection-limit commands together |
| 3 | `numeric.sql` | pg_format | Keeps DELETE FROM and signed arguments together |
| 4 | `incremental_sort.sql` | tie | Both have coherent EXPLAIN and SELECT boundaries |
| 5 | `prepare.sql` | Rattle | Type and argument lists stay compact |
| 6 | `identity.sql` | pg_format | Separates nested ALTER TABLE and ALTER SEQUENCE actions |
| 7 | `ex66.sql` | pg_format | USING conversion is easy to locate |
| 8 | `create_index.sql` | Rattle | Keeps the psql setup directives separate from SQL |
| 9 | `security_label.sql` | Rattle | Keeps inline failure annotations near the commands |
| 10 | `ex4.sql` | tie | Equivalent predicate layout |
| 11 | `nls.sql` | Rattle | Keeps psql commands and SQL separated |
| 12 | `ex61.sql` | tie | Values and strings are readable with different line breaks |
| 13 | `advisory_lock.sql` | tie | Equivalent advisory-lock query layout |
| 14 | `tsearch.sql` | Rattle | Keeps the psql prelude distinct |
| 15 | `window.sql` | tie | Window clauses and their queries are clear in both |
| 16 | `timestamp.sql` | pg_format | Keeps signed timestamp arguments together |
| 17 | `create_schema.sql` | pg_format | Nested schema DDL is visibly scoped |
| 18 | `misc_sanity.sql` | tie | Equivalent statement structure |
| 19 | `ex41.sql` | tie | The inline comments and statements read similarly |
| 20 | `ex99.sql` | tie | Both separate the view query, with different choices for CTE boundaries |
| 21 | `int8.sql` | pg_format | Signed values keep their usual spelling and INSERT clauses are distinct |
| 22 | `ex50.sql` | tie | Both indent declarations and make the loop logic visible |
| 23 | `join_hash.sql` | Rattle | Compact EXPLAIN separates observations from test queries |
| 24 | `partition_info.sql` | tie | Partition queries and conflict actions are comparably clear |
| 25 | `test_setup.sql` | Rattle | psql directives remain distinct and shell parameters are easy to find |
| 26 | `ex98.sql` | Rattle | Nested WITH and procedural query boundaries are clearer |
| 27 | `rules.sql` | pg_format | Rule actions have visible boundaries |
| 28 | `updatable_views.sql` | pg_format | View modifications and column changes have clearer clause boundaries |
| 29 | `int4.sql` | pg_format | Signed input and INSERT boundaries are clearer |
| 30 | `without_overlaps.sql` | tie | The nested range expressions and conflict actions read similarly |
| 31 | `arrays.sql` | Rattle | Preserves the psql prelude and compact arrays |
| 32 | `ex42.sql` | pg_format | The materialization attribute is separate from the query |
| 33 | `inherit.sql` | tie | Both make the query boundaries clear |
| 34 | `with.sql` | Rattle | CTE alias lists stay compact |
| 35 | `ex36.sql` | pg_format | The enclosing procedural block is indented |
| 36 | `pg_lsn.sql` | Rattle | Keeps short EXPLAIN calls and trailing comments near their SQL |
| 37 | `ex95.sql` | pg_format | Breaks long nested JSON aggregates into visible expressions |
| 38 | `ex110.sql` | tie | Both separate the nested query and routine header clearly |
| 39 | `ex20.sql` | tie | Comparable join and predicate layout |
| 40 | `ex121.sql` | Rattle | The escaped statement boundaries remain recognizable in the psql script |

A synthetic excerpt shows the declaration indentation and routine attribute.

```diff
     RETURNS int
-    SET search_path
-FROM
-    CURRENT
+    SET search_path FROM CURRENT
     LANGUAGE plpgsql
     AS $body$
 DECLARE
-value int;
-extra int := 1;
+    value int;
+    extra int := 1;
 BEGIN
```

## DDL and command clauses

Trigger timing, conditions and actions now have separate lines. MERGE
separates USING, ON and each WHEN action. CREATE TYPE places composite
members in a list. GRANT and REVOKE stay together, and ON CONFLICT
assignments appear under DO UPDATE SET.

The checked Bazel build and both corpus runs passed. The 361 public and 323
migration inputs that PostgreSQL's scanner accepted all passed the guard.
All 692 native round trips, token checks and second passes succeeded. The
two scanner-rejected inputs remain the only guard fallbacks.

The reviewer re-rated pairs with a layout change and carried forward earlier
ratings where both outputs stayed identical apart from keyword case. The
fresh sample scored **29 of 40**, with 16 Rattle preferences, 13 ties, and
one reference timeout. Re-running the fresh sample serially produced the
same pairs and the same timeout on `create_view.sql`. Five old samples improved and one fell from 30 to
29. In that sample, event-trigger layout rose from a loss to a tie, while
`create_role.sql` and `identity.sql` favored pg_format's connection limits
and nested ALTER actions.

| Sample seed | A/B order seed | Previous at least as readable | Rattle | Tie | pg_format | Unavailable | At least as readable |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261220 | 821300 | 30 | 12 | 17 | 10 | 1 | 29 |
| 20261221 | 821301 | 26 | 15 | 13 | 11 | 1 | 28 |
| 20261222 | 821302 | 27 | 12 | 16 | 11 | 1 | 28 |
| 20261223 | 821303 | 30 | 16 | 17 | 6 | 1 | 33 |
| 20261224 | 821304 | 29 | 20 | 12 | 8 | 0 | 32 |
| 20261225 | 821305 | 26 | 12 | 16 | 12 | 0 | 28 |
| 20261226 | 821306 | — | 16 | 13 | 10 | 1 | 29 |

Use the trial command above with these seeds to regenerate the complete
side-by-side output and diffs.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `guc.sql` | Rattle | Keeps short calls and inline comments with their statements |
| 2 | `ex72.sql` | tie | Both keep SET search_path FROM CURRENT together |
| 3 | `domain.sql` | pg_format | Separates domain constraint actions from the command header |
| 4 | `type_sanity.sql` | Rattle | Keeps the prelude and nested conditions readable |
| 5 | `polymorphism.sql` | Rattle | Keeps nested calls compact and routines structured |
| 6 | `ex124.sql` | Rattle | Keeps complex dollar-quoted expressions recognizable |
| 7 | `ex70.sql` | pg_format | Separates the long TRUNCATE targets |
| 8 | `time.sql` | Rattle | Keeps inline error annotations with their expressions |
| 9 | `create_function_sql.sql` | Rattle | Retains readable quoted SQL and routine attributes |
| 10 | `json.sql` | Rattle | Keeps inline annotations and compact JSON operations |
| 11 | `create_view.sql` | unavailable | A reference invocation failed |
| 12 | `stats_ext.sql` | tie | One has a clearer statistics command and the other compact routine parameters |
| 13 | `ex48.sql` | pg_format | Rule actions stay distinct from their headers |
| 14 | `collate.sql` | Rattle | Comments and short EXPLAIN statements remain near their subject |
| 15 | `ex47.sql` | tie | One has clearer CTE scope and the other clearer rule actions |
| 16 | `xmlmap.sql` | pg_format | The cursor query is visibly nested |
| 17 | `timetz.sql` | Rattle | Keeps inline annotations beside time expressions |
| 18 | `ex99.sql` | tie | Both structure the query body and differ on view and CTE boundaries |
| 19 | `uuid.sql` | tie | Both separate column definitions and insert statements |
| 20 | `alter_table.sql` | tie | Both separate ALTER actions and make command boundaries clear |
| 21 | `tsdicts.sql` | pg_format | Groups text-search options and separates mapping actions |
| 22 | `ex67.sql` | tie | Equivalent statement structure |
| 23 | `ex32.sql` | pg_format | Foreign key references have clearer separation |
| 24 | `dbsize.sql` | tie | Function and signed-argument spacing differ without obscuring either layout |
| 25 | `ex27.sql` | tie | Equivalent nested LATERAL layout |
| 26 | `incremental_sort.sql` | tie | Both have coherent EXPLAIN and SELECT boundaries |
| 27 | `create_procedure.sql` | Rattle | Keeps procedural attributes and error annotations together |
| 28 | `ex108.sql` | Rattle | Routine attributes and separate CREATE and ALTER language commands stay clear |
| 29 | `ex22.sql` | tie | Equivalent statement structure |
| 30 | `inet.sql` | pg_format | Signed arguments and INSERT boundaries read clearly |
| 31 | `ex15.sql` | pg_format | Separates the long LATERAL queries and join conditions |
| 32 | `ex13.sql` | Rattle | Keeps the CTE alias list compact and action boundaries visible |
| 33 | `ex16.sql` | pg_format | Clearly separates the reference and continues the string at a consistent indent |
| 34 | `ex127.sql` | Rattle | Keeps opaque text and line boundaries recognizable |
| 35 | `expressions.sql` | Rattle | Keeps short expressions together and aligns routine attributes |
| 36 | `ex42.sql` | tie | Both organize CTE expressions, with different function and closing-parenthesis spacing |
| 37 | `drop_operator.sql` | pg_format | Operator definitions remain recognizable across the script |
| 38 | `lock.sql` | Rattle | Keeps psql setup commands distinct from SQL |
| 39 | `gin.sql` | tie | Storage and array clauses are comparably clear |
| 40 | `create_function_c.sql` | Rattle | psql setup and routine attributes stay coherent |

The remaining losses include query groups introduced by comments, cursor
queries, foreign key references, and some rule actions.

```diff
-CREATE trigger audit_change before UPDATE ON items FOR each ROW WHEN (new.qty <> old.qty) execute FUNCTION audit_qty();
+CREATE TRIGGER audit_change
+    BEFORE UPDATE ON items FOR EACH ROW
+    WHEN (new.qty <> old.qty)
+    EXECUTE FUNCTION audit_qty();
```

## Comment-led queries, cursors and schema commands

Leading comments now stay with their parenthesized query without hiding its
first SQL clause from layout detection. The queries behind DECLARE CURSOR
FOR and the child commands inside CREATE SCHEMA get their own indentation.
ALTER SEQUENCE actions get separate lines, and CONNECTION LIMIT stays on
one line.

The checked Bazel build and corpus rerun again reported zero guard
fallbacks on the 361 public and 323 migration inputs accepted by
PostgreSQL's scanner. The two scanner-rejected inputs remain the only
guard fallbacks. All 692 native token, round-trip, and second-pass checks
succeeded. The two additional reference failures occurred during this
corpus run.

The reviewer re-rated structurally changed pairs and carried forward the
scores where outputs stayed identical apart from keyword case. The fresh
sample scored **32 of 40** (21 Rattle preferences, 11 ties, seven pg_format
preferences, one reference timeout). Six old samples improved and one
held its previous score.

| Sample seed | A/B order seed | Previous at least as readable | Rattle | Tie | pg_format | Unavailable | At least as readable |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261220 | 821400 | 29 | 12 | 20 | 7 | 1 | 32 |
| 20261221 | 821401 | 28 | 15 | 13 | 11 | 1 | 28 |
| 20261222 | 821402 | 28 | 13 | 16 | 10 | 1 | 29 |
| 20261223 | 821403 | 33 | 17 | 17 | 5 | 1 | 34 |
| 20261224 | 821404 | 32 | 20 | 14 | 6 | 0 | 34 |
| 20261225 | 821405 | 28 | 13 | 18 | 9 | 0 | 31 |
| 20261226 | 821406 | 29 | 16 | 15 | 8 | 1 | 31 |
| 20261227 | 821407 | — | 21 | 11 | 7 | 1 | 32 |

Use the trial command above with these seeds to produce the complete
pairwise outputs and diffs.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `errors.sql` | tie | Comparable layouts for command errors and table columns |
| 2 | `copyselect.sql` | Rattle | COPY destination and psql script boundaries are distinct |
| 3 | `ex37.sql` | pg_format | Policy actions and clauses are visibly scoped |
| 4 | `spgist.sql` | tie | Both group index options, using different levels of compactness |
| 5 | `enum.sql` | pg_format | Separates enum members and ALTER TYPE actions |
| 6 | `lseg.sql` | Rattle | Keeps error annotations with the geometry literals |
| 7 | `password.sql` | Rattle | Keeps each configuration example and its inline annotation together |
| 8 | `timetz.sql` | Rattle | Keeps time expressions compact and comments inline |
| 9 | `name.sql` | tie | One indents the DO body and the other keeps inline annotations |
| 10 | `create_table_like.sql` | Rattle | Keeps the parent list and LATERAL relation coherent |
| 11 | `ex77.sql` | pg_format | Groups policy clauses and function result columns |
| 12 | `memoize.sql` | tie | Both distinguish queries from EXPLAIN commands |
| 13 | `ex74.sql` | Rattle | Sets the end of the CTE apart from INSERT |
| 14 | `prepared_xacts.sql` | Rattle | Keeps psql directives and locking statements distinct |
| 15 | `tid.sql` | Rattle | Compact calls retain their inline error annotations |
| 16 | `macaddr8.sql` | Rattle | Keeps the test annotations next to network expressions |
| 17 | `ex55.sql` | Rattle | Groups SELECT INTO clearly inside the routine |
| 18 | `ex19.sql` | pg_format | More consistent procedural branch indentation |
| 19 | `subselect.sql` | tie | Both make the main query easy to find |
| 20 | `drop_if_exists.sql` | Rattle | Keeps short administrative options grouped with the command |
| 21 | `numeric_big.sql` | pg_format | Keeps signed VALUES arguments and DELETE FROM together |
| 22 | `ex78.sql` | tie | Comparable nested CASE scope |
| 23 | `interval.sql` | Rattle | Keeps temporal calls concise |
| 24 | `transactions.sql` | Rattle | Keeps psql transaction statements and their comments coherent |
| 25 | `reloptions.sql` | tie | Storage options are readable with different closing-parenthesis placement |
| 26 | `with.sql` | Rattle | CTE alias lists stay compact |
| 27 | `xid.sql` | Rattle | Short nested calls and psql variables stay compact |
| 28 | `identity.sql` | tie | Both make the sequence actions clear |
| 29 | `copydml.sql` | pg_format | Breaks up embedded COPY commands more clearly |
| 30 | `ex107.sql` | Rattle | Keeps the trailing annotation with its query |
| 31 | `ex119.sql` | Rattle | psql variables and statement boundaries remain readable |
| 32 | `create_type.sql` | Rattle | Preserves psql directives and aligns routine attributes |
| 33 | `ex106.sql` | Rattle | Scalar subqueries stay distinct from adjacent list items |
| 34 | `select.sql` | tie | Both structure the partition and EXPLAIN statements clearly |
| 35 | `ex126.sql` | Rattle | Separates default inserts and the CTE query |
| 36 | `bitmapops.sql` | tie | Storage options use different line breaks with equivalent scope |
| 37 | `misc.sql` | unavailable | The reference invocation failed |
| 38 | `opr_sanity.sql` | pg_format | Keeps IS DISTINCT FROM together in an ordinary predicate |
| 39 | `ex28.sql` | Rattle | Routine attributes and the WHERE condition have visible boundaries |
| 40 | `truncate.sql` | tie | The relative clarity of list grouping and references varies between statements |

The remaining fresh losses concentrate around policy clauses, enum and
ALTER TYPE layout, procedural branch nesting, signed VALUES arguments,
COPY with embedded DML, and IS DISTINCT FROM. pg_format timed out on
`misc.sql`.

```diff
 FROM (-- Start from the users
-    SELECT id FROM users) u
+    SELECT
+        id
+    FROM
+        users) u
     LEFT JOIN LATERAL (-- Look up the latest event
-    SELECT at FROM events WHERE events.user_id = u.id ORDER BY at
-LIMIT 1) event ON TRUE;
+        SELECT
+            at
+        FROM
+            events
+        WHERE
+            events.user_id = u.id
+        ORDER BY
+            at
+        LIMIT 1) event ON TRUE;
```

## Policies, type declarations and embedded COPY commands

CREATE and ALTER POLICY now separate the operation, USING expression and
WITH CHECK, and nested queries remain inside the policy argument. Enum
members and ALTER TYPE or DOMAIN actions get their own lines. COPY
formats embedded INSERT, UPDATE and DELETE and indents the destination.
IS DISTINCT FROM remains part of its predicate.

The checked Bazel build and corpus rerun retained zero publish-guard
fallbacks on 361 public and 323 migration scanner-accepted inputs. All
692 native round-trip, token, and byte-idempotence checks passed. The two
scanner-rejected fallbacks remain the only fallbacks.

The fresh sample reached **32 of 40**, with 23 Rattle preferences and nine
ties. A saved random sample reached **37 of 40**. The two reference timeouts
in the fresh sample were `triggers.sql` and `misc_functions.sql`.

| Sample seed | Final A/B order seed | Previous at least as readable | Rattle | Tie | pg_format | Unavailable | At least as readable |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261220 | 821600 | 32 | 12 | 20 | 7 | 1 | 32 |
| 20261221 | 821601 | 28 | 16 | 12 | 11 | 1 | 28 |
| 20261222 | 821602 | 29 | 14 | 16 | 9 | 1 | 30 |
| 20261223 | 821603 | 34 | 17 | 19 | 3 | 1 | 36 |
| 20261224 | 821604 | 34 | 20 | 14 | 6 | 0 | 34 |
| 20261225 | 821605 | 31 | 13 | 18 | 9 | 0 | 31 |
| 20261226 | 821606 | 31 | 16 | 16 | 7 | 1 | 32 |
| 20261227 | 821607 | 32 | 23 | 14 | 2 | 1 | 37 |
| 20261228 | 821608 | — | 23 | 9 | 6 | 2 | 32 |

The reviewer first rated changed layouts with order seeds `821500` through
`821508`. The final adjustment re-rated the changed layouts in the order
above. The trial command regenerates the complete pairwise diffs.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `timetz.sql` | Rattle | Keeps time expressions compact and annotations inline |
| 2 | `stats_ext.sql` | tie | One has a clearer statistics command and the other compact routine parameters |
| 3 | `ex122.sql` | Rattle | Keeps bit-literal spelling and its call together |
| 4 | `ex56.sql` | Rattle | Keeps qualified view names and default INSERT clauses together |
| 5 | `create_schema.sql` | Rattle | Indents schema children with consistent column and index grouping |
| 6 | `ex70.sql` | pg_format | Separates the long TRUNCATE targets |
| 7 | `ex109.sql` | pg_format | Keeps fetch direction and cursor name in one command |
| 8 | `ex115.sql` | Rattle | Nested comments and adjacent SQL remain recognizable |
| 9 | `ex106.sql` | Rattle | Scalar subqueries stay distinct from adjacent list items |
| 10 | `triggers.sql` | unavailable | The reference invocation failed |
| 11 | `float8.sql` | tie | INSERT and function calls are comparably legible |
| 12 | `functional_deps.sql` | Rattle | Keeps test annotations beside the commands |
| 13 | `mvcc.sql` | pg_format | Nested procedural query boundaries are easier to follow |
| 14 | `ex9.sql` | pg_format | Breaks CREATE TABLE from the CTE query and retains coherent assignment identifiers |
| 15 | `lseg.sql` | Rattle | Keeps geometry annotations with their input |
| 16 | `tstypes.sql` | Rattle | Retains annotations beside the text-search calls |
| 17 | `largeobject.sql` | Rattle | Keeps psql directives on distinct lines |
| 18 | `collate.utf8.sql` | Rattle | Separates psql conditionals from SQL |
| 19 | `ex60.sql` | Rattle | Operator names and operands retain recognizable boundaries |
| 20 | `btree_index.sql` | Rattle | Keeps psql setup directives and SQL distinct |
| 21 | `oid8.sql` | Rattle | Keeps short calls and error annotations coherent |
| 22 | `ex85.sql` | tie | One keeps linked names together and the other has clearer JOIN and CTE indentation |
| 23 | `sqljson.sql` | Rattle | Does not split JSON aggregate syntax into separate SQL clauses |
| 24 | `misc_functions.sql` | unavailable | The reference invocation failed |
| 25 | `ex20.sql` | tie | Comparable clause layout |
| 26 | `event_trigger.sql` | tie | Both visibly separate event actions and make routine clauses legible |
| 27 | `ex43.sql` | Rattle | Keeps nested CASE selectors and results together |
| 28 | `jsonpath_encoding.sql` | Rattle | Keeps short predicates and trailing annotations together |
| 29 | `merge.sql` | Rattle | Separates the MERGE match and action clauses clearly |
| 30 | `horology.sql` | Rattle | Keeps date literals recognizable and comments attached |
| 31 | `replica_identity.sql` | pg_format | Gives DELETE FROM and the predicate clear boundaries |
| 32 | `brin_bloom.sql` | Rattle | Compact EXPLAIN and nested calls keep query tests easy to scan |
| 33 | `updatable_views.sql` | tie | One separates the MERGE source and the other gives ALTER VIEW actions clear scope |
| 34 | `ex76.sql` | tie | Both separate ON CONFLICT assignments, with different subquery and predicate indentation |
| 35 | `ex7.sql` | tie | Comparable statement layout |
| 36 | `gist.sql` | Rattle | Breaks out index storage options |
| 37 | `create_function_sql.sql` | Rattle | Retains readable quoted SQL and routine attributes |
| 38 | `cluster.sql` | pg_format | Separates foreign partition bounds and keeps each range intact |
| 39 | `ex55.sql` | Rattle | Groups SELECT INTO clearly inside the routine |
| 40 | `event_trigger_login.sql` | tie | Both separate event-trigger actions and keep GRANT together |

The remaining fresh losses included long TRUNCATE target lists, cursor
FETCH layout, CREATE TABLE AS WITH boundaries, DELETE after a comment, and
foreign partition bounds. Nested statements in unqualified DO remain
opaque.

```diff
-CREATE TYPE color AS enum('red', 'green', 'blue');
+CREATE TYPE color AS ENUM (
+    'red',
+    'green',
+    'blue'
+);
```

## Cursor, rule and multi-target commands

FETCH and MOVE keep their cursor source together. Long TRUNCATE target
lists wrap. CREATE TABLE AS WITH gives the query a separate line, and
the first DELETE after a leading comment keeps DELETE FROM together.
Foreign table partition bounds use the regular partition layout. An
embedded rule action is indented separately from DO ALSO or DO INSTEAD.

The checked build and corpus rerun recorded zero fallback on all 684
scanner-accepted inputs and preserved all 531 strict PostgreSQL parses.
All 692 native token, reassembly and idempotence checks passed.

The fresh sample reached **35 of 40**, with 19 Rattle preferences, 16 ties
and five pg_format preferences. No pair was unavailable. Two saved
samples exceeded 36, while one fell from 36 to 35.

| Sample seed | A/B order seed | Previous at least as readable | Rattle | Tie | pg_format | Unavailable | At least as readable |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261220 | 821700 | 32 | 12 | 22 | 5 | 1 | 34 |
| 20261221 | 821701 | 28 | 17 | 14 | 8 | 1 | 31 |
| 20261222 | 821702 | 30 | 17 | 14 | 8 | 1 | 31 |
| 20261223 | 821703 | 36 | 20 | 15 | 4 | 1 | 35 |
| 20261224 | 821704 | 34 | 20 | 15 | 5 | 0 | 35 |
| 20261225 | 821705 | 31 | 20 | 13 | 7 | 0 | 33 |
| 20261226 | 821706 | 32 | 16 | 19 | 4 | 1 | 35 |
| 20261227 | 821707 | 37 | 23 | 15 | 1 | 1 | 38 |
| 20261228 | 821708 | 32 | 24 | 13 | 1 | 2 | 37 |
| 20261229 | 821709 | — | 19 | 16 | 5 | 0 | 35 |

The reviewer re-rated changed layouts and carried forward unchanged
layouts. The trial command reproduces all side-by-side outputs and
unified diffs.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `ex87.sql` | Rattle | Keeps join targets aligned with their nested query |
| 2 | `ex77.sql` | tie | Both indent policy subqueries and separate operations |
| 3 | `macaddr.sql` | Rattle | Keeps network test annotations alongside their expressions |
| 4 | `select_implicit.sql` | pg_format | Keeps simple COUNT expressions compact |
| 5 | `init_privs.sql` | pg_format | Visibly separates grant options from the privilege keyword |
| 6 | `ex101.sql` | Rattle | Keeps nested aggregate clauses at a consistent depth |
| 7 | `insert_conflict.sql` | tie | Both separate the conflict assignments and table definitions |
| 8 | `ex65.sql` | tie | Equivalent statement structure |
| 9 | `ex30.sql` | tie | One has clearer nested predicates and the other clearer ALTER actions |
| 10 | `equivclass.sql` | Rattle | Keeps routine attributes and short EXPLAIN statements distinct |
| 11 | `btree_index.sql` | Rattle | Keeps psql setup directives distinct from SQL |
| 12 | `ex126.sql` | Rattle | Separates default-value inserts and the CTE query |
| 13 | `ex11.sql` | Rattle | Keeps Unicode literal syntax recognizable |
| 14 | `indirect_toast.sql` | Rattle | Keeps psql directives and the trigger event list coherent |
| 15 | `ex34.sql` | tie | Window and aggregate expressions have comparable scope |
| 16 | `compression.sql` | Rattle | Keeps inline test annotations and compact compression calls |
| 17 | `ex84.sql` | tie | Equivalent qualified-name layout |
| 18 | `create_function_c.sql` | Rattle | Keeps psql commands separate and routine attributes coherent |
| 19 | `ex52.sql` | tie | Both make the composite, function and trigger boundaries visible |
| 20 | `sqljson.sql` | Rattle | Does not split JSON aggregate syntax into separate SQL clauses |
| 21 | `xmlmap.sql` | tie | Cursor queries are visibly nested in both versions |
| 22 | `inet.sql` | tie | One keeps nested calls tight and the other keeps signed arguments together |
| 23 | `ex83.sql` | Rattle | The quoted query and nested calls keep recognizable boundaries |
| 24 | `stats_ext.sql` | tie | One has a clearer statistics command and the other compact routine parameters |
| 25 | `tsrf.sql` | pg_format | Keeps DISTINCT ON apart from the projection |
| 26 | `pg_dependencies.sql` | tie | Function-call spacing differs while both keep the argument list clear |
| 27 | `ex18.sql` | tie | Comparable join and predicate layout |
| 28 | `ex32.sql` | pg_format | Visibly separates the foreign key relation and columns |
| 29 | `create_role.sql` | tie | Both keep connection limits coherent, with different long-list breaks |
| 30 | `ex68.sql` | Rattle | Indents CREATE SCHEMA objects and keeps comments with their SQL |
| 31 | `security_label.sql` | Rattle | Keeps inline failure annotations near their commands |
| 32 | `ex50.sql` | tie | Both indent declarations and make the loop logic visible |
| 33 | `window.sql` | tie | Window clauses and their queries are clear in both |
| 34 | `temp.sql` | pg_format | Nested DO statements and cleanup are easier to follow |
| 35 | `ex124.sql` | Rattle | Keeps complex dollar-quoted expressions recognizable |
| 36 | `uuid.sql` | Rattle | Keeps short UUID calls and INSERT boundaries clear |
| 37 | `copyselect.sql` | Rattle | Indents the COPY destination and retains psql script boundaries |
| 38 | `ex26.sql` | tie | Prepared statements have comparably distinct SQL clauses |
| 39 | `vacuum_parallel.sql` | Rattle | Keeps storage options with the table and EXPLAIN-like options compact |
| 40 | `join_hash.sql` | Rattle | Compact EXPLAIN keeps observations next to the queries |

On the fresh sample, pg_format's advantages were compact COUNT arguments,
spacing of GRANT column lists and foreign key references, breaks after
DISTINCT ON keys, and layout in unqualified DO. The language-binding rule
keeps unqualified DO opaque.

```diff
-FETCH FIRST
-FROM
-    report_items;
+FETCH FIRST FROM report_items;
```

## SELECT projections and relation column lists

CREATE TABLE AS keeps expression parentheses inline, so compact calls such
as COUNT stay compact. Keys in DISTINCT ON are separated from the SELECT
projection, even when a key contains its own function call or subscript.
GRANT privilege column lists and foreign key reference lists have a
space before the opening parenthesis.

The checked build and all 692 runtime checks passed again. The guard
accepted all 361 public and 323 migration scanner-accepted inputs. The
same two scanner-rejected fixtures were the only fallbacks. All 531
strictly parseable inputs remained parseable.

The new revision reached **39 of 40** on the preceding sample after
re-rating four former losses. The fresh seed scored **33 of 40** (19
Rattle preferences and 14 ties). The saved samples all held or improved.

| Sample seed | A/B order seed | Previous at least as readable | Rattle | Tie | pg_format | Unavailable | At least as readable |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261220 | 821800 | 34 | 12 | 23 | 4 | 1 | 35 |
| 20261221 | 821801 | 31 | 17 | 16 | 6 | 1 | 33 |
| 20261222 | 821802 | 31 | 17 | 14 | 8 | 1 | 31 |
| 20261223 | 821803 | 35 | 20 | 16 | 3 | 1 | 36 |
| 20261224 | 821804 | 35 | 20 | 16 | 4 | 0 | 36 |
| 20261225 | 821805 | 33 | 13 | 20 | 7 | 0 | 33 |
| 20261226 | 821806 | 35 | 16 | 21 | 2 | 1 | 37 |
| 20261227 | 821807 | 38 | 23 | 15 | 1 | 1 | 38 |
| 20261228 | 821808 | 37 | 24 | 13 | 1 | 2 | 37 |
| 20261229 | 821809 | 35 | 20 | 19 | 1 | 0 | 39 |
| 20261230 | 821810 | — | 19 | 14 | 7 | 0 | 33 |

Run the trial command above with these seeds for the complete side-by-side
output and diffs. The reviewer carried forward unchanged layouts.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `int2.sql` | Rattle | Compact calls and aligned predicates keep numeric checks easy to read |
| 2 | `ex31.sql` | tie | One aligns routine attributes and the other keeps the ALTER ROUTINE attribute together |
| 3 | `ex28.sql` | Rattle | Routine attributes and the WHERE condition have visible boundaries |
| 4 | `ex94.sql` | pg_format | Quoted names and spaces in literal examples stay recognizable |
| 5 | `mvcc.sql` | pg_format | Nested procedural test and SQL boundaries are clearer |
| 6 | `ex87.sql` | Rattle | Keeps join targets aligned with their nested query |
| 7 | `hash_part.sql` | Rattle | Short partition expressions keep their function calls together |
| 8 | `xid.sql` | Rattle | Keeps nested snapshot calls compact |
| 9 | `ex23.sql` | tie | Equivalent statement structure |
| 10 | `int4.sql` | pg_format | Keeps negative signs beside their type-conversion arguments |
| 11 | `ex20.sql` | tie | Comparable join and predicate layout |
| 12 | `delete.sql` | tie | Equivalent DELETE and column structure |
| 13 | `macaddr.sql` | Rattle | Keeps network test annotations next to their expressions |
| 14 | `reloptions.sql` | tie | Both group storage options, with different choices about the closing parenthesis |
| 15 | `ex26.sql` | tie | Prepared statements have comparably distinct SQL clauses |
| 16 | `ex46.sql` | tie | Both separate window clauses and CTE queries coherently |
| 17 | `select_distinct.sql` | Rattle | Keeps EXPLAIN short while marking DISTINCT query boundaries |
| 18 | `ex72.sql` | tie | Both keep SET search_path FROM CURRENT together |
| 19 | `object_address.sql` | Rattle | Keeps psql output controls distinct from the SQL script |
| 20 | `regproc.sql` | Rattle | Keeps compact calls with quoted type names readable |
| 21 | `type_sanity.sql` | Rattle | Keeps the prelude and nested conditions readable |
| 22 | `ex74.sql` | Rattle | Sets the end of the CTE apart from INSERT |
| 23 | `pg_lsn.sql` | Rattle | Keeps short EXPLAIN and inline annotations near their SQL |
| 24 | `ex82.sql` | tie | Both make the nested query and Boolean conditions readable |
| 25 | `ex1.sql` | pg_format | Multiline comments have coherent internal indentation |
| 26 | `txid.sql` | Rattle | Keeps short calls and their inline annotations together |
| 27 | `sanity_check.sql` | tie | Comparable statement structure |
| 28 | `select_implicit.sql` | tie | Comparable statement structure |
| 29 | `jsonpath_encoding.sql` | Rattle | Keeps short predicates and trailing annotations together |
| 30 | `brin_bloom.sql` | Rattle | Compact EXPLAIN leaves the index test and queries easy to find |
| 31 | `cluster.sql` | Rattle | Keeps USING with CLUSTER and separates the foreign partition commands |
| 32 | `date.sql` | pg_format | Keeps BETWEEN ranges and signs in their expressions |
| 33 | `timestamp.sql` | pg_format | Keeps signed timestamp arguments together |
| 34 | `polymorphism.sql` | Rattle | Keeps nested calls compact and routines structured |
| 35 | `subselect.sql` | tie | Both separate the DISTINCT projection inside its query |
| 36 | `dbsize.sql` | tie | Different choices about signed arguments and compact calls |
| 37 | `ex120.sql` | pg_format | Separates grouped SETS and ROLLUP expressions |
| 38 | `path.sql` | Rattle | Keeps geometry annotations beside their input |
| 39 | `ex44.sql` | tie | Both give nested conditions recognizable boundaries |
| 40 | `create_index_spgist.sql` | Rattle | Keeps operator names and their operands coherent |

Signed numeric arguments, BETWEEN, and nested grouping sets account for
four fresh losses. Other losses concern raw quoted content, multiline
comment indentation, and nested statements in an unqualified DO body.

```diff
-SELECT DISTINCT ON (coalesce(t.k, t.j), t.options[1]) t.k,
+SELECT DISTINCT ON (coalesce(t.k, t.j), t.options[1])
+    t.k,
     max(x.n)
```

## Signed arguments, ranges and grouping sets

Unary numeric signs stay next to their operands, including inside function
calls. BETWEEN keeps its range separator on the same line while subsequent
Boolean conditions still break. GROUPING SETS gives each nested set a
separate line.

The checked build and the 692 native lexer, token and idempotence checks
passed. All 361 scanner-accepted public fixtures and 323 scanner-accepted
migration inputs passed the guard. All 531 strict input parses were
preserved. The two scanner-rejected guard fallbacks above still apply.

The fresh sample scored **35 of 40** (23 Rattle preferences and 12 ties).
All older seeds were regenerated with the order seeds below. The reviewer
revisited structurally changed former losses and carried forward other
votes, so only the fresh sample was rated in full. The previous fresh
sample rose from 33 to 37 in that targeted re-review.

| Sample seed | A/B order seed | Previous at least as readable | Rattle | Tie | pg_format | Unavailable | At least as readable |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261220 | 821900 | 35 | 12 | 24 | 3 | 1 | 36 |
| 20261221 | 821901 | 33 | 18 | 16 | 5 | 1 | 34 |
| 20261222 | 821902 | 31 | 14 | 18 | 7 | 1 | 32 |
| 20261223 | 821903 | 36 | 21 | 16 | 2 | 1 | 37 |
| 20261224 | 821904 | 36 | 20 | 16 | 4 | 0 | 36 |
| 20261225 | 821905 | 33 | 15 | 21 | 4 | 0 | 36 |
| 20261226 | 821906 | 37 | 16 | 21 | 2 | 1 | 37 |
| 20261227 | 821907 | 38 | 23 | 15 | 1 | 1 | 38 |
| 20261228 | 821908 | 37 | 24 | 13 | 1 | 2 | 37 |
| 20261229 | 821909 | 39 | 20 | 19 | 1 | 0 | 39 |
| 20261230 | 821910 | 33 | 23 | 14 | 3 | 0 | 37 |
| 20261231 | 821911 | — | 23 | 12 | 5 | 0 | 35 |

The paired speed check measured 1.550 ms fixture median and 3.495 MiB/s
throughput, against 1.447 ms and 3.925 MiB/s for the saved speed baseline.
The 1 MiB input took 0.396 s against 0.390 s in the same session.

Run the trial command above with these seeds for the masked pairs and
unified diffs. The fresh sample decisions follow.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `oidjoins.sql` | pg_format | Makes the nested operations inside the DO block easier to follow |
| 2 | `opr_sanity.sql` | tie | Both keep the predicate coherent with different breaks in parenthesized terms |
| 3 | `ex79.sql` | Rattle | MERGE conditions, policy clauses and CTE scopes are clearly marked |
| 4 | `amutils.sql` | Rattle | Separates rows in the derived VALUES relation |
| 5 | `varchar.sql` | Rattle | Compact calls keep the type examples easy to read |
| 6 | `numeric_big.sql` | Rattle | CTE aliases stay together and the VALUES boundary is visible |
| 7 | `constraints.sql` | Rattle | Keeps psql commands distinct and table changes easy to find |
| 8 | `ex38.sql` | tie | Both separate trigger timing, conditions and actions |
| 9 | `predicate.sql` | Rattle | Compact EXPLAIN stays with each test query |
| 10 | `insert_conflict.sql` | tie | Both separate conflict assignments and table columns |
| 11 | `explain.sql` | Rattle | Keeps function calls and routine declarations together |
| 12 | `errors.sql` | tie | Comparable command-error fixtures |
| 13 | `async.sql` | tie | Equivalent call layout apart from a space |
| 14 | `select_parallel.sql` | Rattle | Keeps short calls and test comments together |
| 15 | `ex123.sql` | Rattle | Keeps literal columns and comments recognizable |
| 16 | `ex117.sql` | Rattle | Preserves readable operators and quoted expressions |
| 17 | `ex4.sql` | tie | Equivalent predicate layout |
| 18 | `misc_sanity.sql` | tie | Equivalent statement structure |
| 19 | `psql_pipeline.sql` | Rattle | Keeps psql protocol directives distinct from SQL |
| 20 | `ex125.sql` | Rattle | Indents the nested projections under their query |
| 21 | `enum.sql` | Rattle | Groups enum members and separates ALTER actions |
| 22 | `ex13.sql` | Rattle | Keeps the CTE alias list compact and action boundaries visible |
| 23 | `foreign_key.sql` | pg_format | Keeps MATCH FULL and its reference coherent |
| 24 | `compression_pglz.sql` | Rattle | Preserves psql setup and SQL statement boundaries |
| 25 | `ex110.sql` | tie | Both keep the nested queries and routine header clear |
| 26 | `geometry.sql` | Rattle | Keeps the custom operator together in the predicate |
| 27 | `ex17.sql` | tie | Both make declarations and table actions distinct |
| 28 | `alter_table.sql` | tie | Both make ALTER actions and boundaries clear |
| 29 | `transactions.sql` | Rattle | Keeps escaped psql commands and SQL annotations coherent |
| 30 | `init_privs.sql` | tie | Equivalent privilege statement layout |
| 31 | `jsonpath.sql` | Rattle | Keeps JSONPath literals and calls visually compact |
| 32 | `sqljson_queryfuncs.sql` | Rattle | Does not split JSON RETURNING from its call |
| 33 | `psql_crosstab.sql` | pg_format | Breaks up the long VALUES data source |
| 34 | `boolean.sql` | Rattle | Keeps test annotations next to their expressions |
| 35 | `ex3.sql` | pg_format | The cursor query is distinct from the procedural header |
| 36 | `planner_est.sql` | Rattle | Keeps routine attributes separate and SQL calls compact |
| 37 | `int8.sql` | Rattle | Keeps inline numeric test annotations and compact calls |
| 38 | `combocid.sql` | pg_format | Separates locking clauses from the predicate |
| 39 | `ex60.sql` | Rattle | Operator names and operands retain recognizable boundaries |
| 40 | `sequence.sql` | tie | Both make sequence actions readable with different line-break choices |

The five fresh losses concern an unqualified DO body (`oidjoins.sql`),
MATCH FULL broken like a join (`foreign_key.sql`), a long VALUES source
(`psql_crosstab.sql`), an OPEN cursor query inside PL/pgSQL (`ex3.sql`), and
a trailing row-lock clause (`combocid.sql`).

```diff
-    abs(- 1),
+    abs(-1),
     a - 2
 WHERE
-    a BETWEEN - 3
-    AND + 5
+    a BETWEEN -3 AND +5
     AND enabled;
```

## Cursor queries, row locks and VALUES sources

PL/pgSQL OPEN starts a nested statement after FOR, including when the query
begins with a CTE. Query locks get a line of their own. A multirow VALUES
source in a view gets one line per row. MATCH FULL stays with the foreign key.

The Bazel theorem check and verdict passed. The full comparison found zero
guard fallbacks on 361 scanner-accepted public inputs and 323 scanner-accepted
migration inputs. All 692 native lexical round trips, significant-token
comparisons and second passes passed. Both previously documented guard
fallbacks remain scanner-rejected.

The fresh sample scored **34 of 40** (27 Rattle preferences and 7 ties).
The preceding sample reached 39 of 40 after the reviewer re-rated its four
targeted losses. All saved seeds were regenerated. For their published
scores, the reviewer revisited changed pairs previously rated as losses or
unavailable and carried forward other decisions.

| Sample seed | A/B order seed | Previous at least as readable | Rattle | Tie | pg_format | Unavailable | At least as readable |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261220 | 822000 | 36 | 12 | 24 | 3 | 1 | 36 |
| 20261221 | 822001 | 34 | 18 | 17 | 4 | 1 | 35 |
| 20261222 | 822002 | 32 | 14 | 18 | 7 | 1 | 32 |
| 20261223 | 822003 | 37 | 21 | 16 | 2 | 1 | 37 |
| 20261224 | 822004 | 36 | 20 | 16 | 4 | 0 | 36 |
| 20261225 | 822005 | 36 | 15 | 21 | 4 | 0 | 36 |
| 20261226 | 822006 | 37 | 16 | 21 | 2 | 1 | 37 |
| 20261227 | 822007 | 38 | 23 | 15 | 1 | 1 | 38 |
| 20261228 | 822008 | 37 | 24 | 13 | 1 | 2 | 37 |
| 20261229 | 822009 | 39 | 20 | 19 | 1 | 0 | 39 |
| 20261230 | 822010 | 37 | 23 | 14 | 3 | 0 | 37 |
| 20261231 | 822011 | 35 | 26 | 13 | 1 | 0 | 39 |
| 20270101 | 830881 | — | 27 | 7 | 6 | 0 | 34 |

Paired benchmark median was 1.320 ms per fixture and 0.416 s for the 1 MiB
file. The speed baseline on the same host was 1.190 ms and 0.364 s.
Fixture throughput was 3.868 MiB/s against the baseline's 4.399 MiB/s.
The incremental checked build took 195 s on this run.

The trial command above regenerates the masked SQL and unified diffs with
these seeds. The fresh decisions follow.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `ex17.sql` | tie | Both keep the routine operations coherent, with different choices about breaking short sequence clauses |
| 2 | `multirangetypes.sql` | Rattle | Keeps the range functions and their arguments together |
| 3 | `ex74.sql` | Rattle | The separate closing parenthesis marks the end of the CTE before INSERT |
| 4 | `ex107.sql` | Rattle | Keeps routine attributes and the trailing SQL annotation aligned |
| 5 | `ex82.sql` | Rattle | Closes the nested CTE clearly and keeps parenthesized Boolean expressions together |
| 6 | `alter_operator.sql` | pg_format | Body indentation makes the short dollar-quoted routines easier to identify within their declarations |
| 7 | `matview.sql` | Rattle | Compact calls and nested query blocks are easy to scan |
| 8 | `select_distinct_on.sql` | Rattle | Compact EXPLAIN keeps attention on the DISTINCT query |
| 9 | `ex56.sql` | Rattle | Qualified view names remain whole and DEFAULT VALUES stays together |
| 10 | `drop_if_exists.sql` | pg_format | CREATE GROUP and other short administrative commands are easier to locate |
| 11 | `numeric.sql` | Rattle | Keeps CTE column aliases and numeric input-check calls compact |
| 12 | `ex109.sql` | Rattle | Keeps FETCH and MOVE together with their cursor and INTO target |
| 13 | `ex104.sql` | tie | Both keep the condition and its trailing comment recognizable |
| 14 | `md5.sql` | tie | Equivalent layout in the displayed statements |
| 15 | `with.sql` | Rattle | Compact CTE aliases make consecutive recursive examples easier to scan |
| 16 | `ex47.sql` | Rattle | Closing the CTE on its own line distinguishes it from the following INSERT |
| 17 | `xmlmap.sql` | tie | Equivalent layout in the displayed statements |
| 18 | `mvcc.sql` | pg_format | The test inside the DO block has clearer nested indentation |
| 19 | `index_including.sql` | Rattle | Keeps ADD UNIQUE USING INDEX intact and separates the query predicate |
| 20 | `gist.sql` | Rattle | Storage options group visibly, and short EXPLAIN clauses stay on one line |
| 21 | `errors.sql` | tie | Table definition and statement boundaries are comparably clear |
| 22 | `predicate.sql` | Rattle | Compact EXPLAIN options keep the regression queries visible |
| 23 | `ex16.sql` | Rattle | Compact DEFAULT calls keep column declarations together |
| 24 | `compression_lz4.sql` | Rattle | Keeps psql branch indentation and short compression calls together |
| 25 | `write_parallel.sql` | Rattle | Keeps EXPLAIN and SELECT INTO compact |
| 26 | `join_hash.sql` | Rattle | The short EXPLAIN stays together and compact calls make the surrounding test queries easier to follow |
| 27 | `subscription.sql` | Rattle | Preserves distinct psql setup commands and readable subscription alterations |
| 28 | `ex116.sql` | Rattle | Custom operator names remain recognizable as units |
| 29 | `ex84.sql` | tie | The SELECT projection and qualified identifiers have equivalent layout |
| 30 | `compression.sql` | Rattle | Compact calls and ALTER actions make the test assertions easy to find |
| 31 | `alter_generic.sql` | Rattle | Keeps psql commands and ALTER FUNCTION annotations with their own statements |
| 32 | `ex44.sql` | Rattle | Clearly distinguishes outer Boolean branches while leaving short parenthesized predicates intact |
| 33 | `ex22.sql` | tie | Equivalent layout in the displayed statements |
| 34 | `random.sql` | Rattle | Keeps aggregate filter predicates and inline annotations together |
| 35 | `json_encoding.sql` | Rattle | Keeps inline test annotations and separate psql branch directives |
| 36 | `create_schema.sql` | Rattle | Aligns schema children and the closing boundaries of their table definitions |
| 37 | `ex110.sql` | Rattle | Compact nested calls and inline comments keep query clauses easy to scan |
| 38 | `ex94.sql` | pg_format | Distinguishes the tested quoted names and literals and keeps the short examples compact |
| 39 | `ex80.sql` | pg_format | Makes the two table declarations inside the procedural block easier to distinguish |
| 40 | `ex72.sql` | pg_format | Keeps procedural indentation and the routine option easy to scan |

The fresh losses include routine indentation (`alter_operator.sql` and
`ex72.sql`), short utility commands (`drop_if_exists.sql`), indentation
inside unqualified DO blocks (`mvcc.sql` and `ex80.sql`), and compact
queries testing quoted names and literals (`ex94.sql`).

```diff
-    id integer REFERENCES refkey (id) MATCH
-    FULL NOT DEFERRABLE
+    id integer REFERENCES refkey (id) MATCH FULL NOT DEFERRABLE
@@
-    id BETWEEN(1 + 2) AND 10 FOR NO KEY UPDATE;
+    id BETWEEN (1 + 2) AND 10
+FOR NO KEY UPDATE;
```

## Routine-body indentation and GROUP commands

Recognized SQL and PL/pgSQL bodies have an additional base indent beneath
their dollar tags. Literal bytes, comment bytes, and opaque dollar quotes
stay exact. CREATE, ALTER, and DROP GROUP keep the object type with the verb.

The 52 s checked build passed both the theorem and verdict. The independent
scanner and guard passed all 361 public and 323 migration inputs they could
scan. All 692 native round trips, token comparisons and second passes
passed. The two scanner-rejected guard fallbacks remain listed above.

The preceding sample rose from 34 to 36 after the targeted re-review.
The new sample scored **32 of 40** (23 Rattle preferences, 9 ties, 6
pg_format preferences, and 2 unavailable). All saved pairs were
regenerated. Their updated scores revisit changed earlier losses, with
other decisions carried forward.

| Sample seed | A/B order seed | Previous at least as readable | Rattle | Tie | pg_format | Unavailable | At least as readable |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261220 | 822100 | 36 | 13 | 24 | 2 | 1 | 37 |
| 20261221 | 822101 | 35 | 19 | 17 | 3 | 1 | 36 |
| 20261222 | 822102 | 32 | 16 | 19 | 4 | 1 | 35 |
| 20261223 | 822103 | 37 | 21 | 16 | 2 | 1 | 37 |
| 20261224 | 822104 | 36 | 20 | 16 | 4 | 0 | 36 |
| 20261225 | 822105 | 36 | 16 | 21 | 3 | 0 | 37 |
| 20261226 | 822106 | 37 | 16 | 21 | 2 | 1 | 37 |
| 20261227 | 822107 | 38 | 24 | 15 | 0 | 1 | 39 |
| 20261228 | 822108 | 37 | 24 | 13 | 1 | 2 | 37 |
| 20261229 | 822109 | 39 | 20 | 19 | 1 | 0 | 39 |
| 20261230 | 822110 | 37 | 23 | 14 | 3 | 0 | 37 |
| 20261231 | 822111 | 39 | 26 | 13 | 1 | 0 | 39 |
| 20270101 | 830981 | 34 | 27 | 9 | 4 | 0 | 36 |
| 20270102 | 830982 | — | 23 | 9 | 6 | 2 | 32 |

Paired benchmark median per fixture was 1.540 ms against 1.372 ms, with
3.357 MiB/s throughput against 3.830 MiB/s. The 1 MiB input took 0.411 s
against 0.387 s. The comparator here is the saved Rattle speed baseline.

Run the readability trial command above with these seeds to regenerate the
full side-by-side SQL and diffs. The fresh decisions follow.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `matview.sql` | Rattle | Compact calls and clear nested projections |
| 2 | `comments.sql` | Rattle | Keeps single-line comments next to the SELECT they describe |
| 3 | `generated_stored.sql` | Rattle | Compact checks and short INSERT values keep generated-column examples readable |
| 4 | `create_view.sql` | unavailable | The pair packet contains no side-by-side output |
| 5 | `ex64.sql` | Rattle | An extra indentation level distinguishes the body and its declarations |
| 6 | `select.sql` | pg_format | Compact EXPLAIN leaves the index tests prominent |
| 7 | `ex20.sql` | tie | Equivalent statement layout |
| 8 | `ex51.sql` | tie | Both keep the comment beside its condition and preserve the COPY payload layout |
| 9 | `ex112.sql` | Rattle | Keeps the psql setup and its branch commands separate |
| 10 | `plancache.sql` | Rattle | Short prepared calls stay compact and close to their annotations |
| 11 | `psql_crosstab.sql` | Rattle | The VALUES source breaks by complete rows |
| 12 | `collate.windows.win1252.sql` | unavailable | The pair packet contains no side-by-side output |
| 13 | `ex88.sql` | Rattle | Operator spellings stay recognizable and each VALUES row is visible |
| 14 | `without_overlaps.sql` | Rattle | Nested type calls stay compact in the inserted values |
| 15 | `ex101.sql` | Rattle | Keeps FROM and WHERE aligned underneath the nested SELECT |
| 16 | `password.sql` | Rattle | Keeps the expected-error comment beside its command |
| 17 | `ex0.sql` | tie | Equivalent statement layout |
| 18 | `create_index.sql` | Rattle | Keeps separate psql commands and concise EXPLAIN options |
| 19 | `security_label.sql` | Rattle | Aligns routine attributes and keeps the expected-error annotations with their commands |
| 20 | `int2.sql` | Rattle | Compact calls while the outer WHERE gets a clear boundary |
| 21 | `euc_kr.sql` | Rattle | Preserves distinct psql conditional commands |
| 22 | `indexing.sql` | pg_format | Separates a constraint's access method and its option list |
| 23 | `xid.sql` | Rattle | Compact nested calls and inline snapshot annotations |
| 24 | `int8.sql` | Rattle | Compact numeric calls and row aliases |
| 25 | `ex45.sql` | Rattle | Aligns each embedded scalar query and its clauses |
| 26 | `sysviews.sql` | tie | Equivalent aggregate layout, with different spacing around FILTER |
| 27 | `oid8.sql` | Rattle | Compact calls and an inline annotation on the cast it describes |
| 28 | `ex38.sql` | tie | One indents the routine and the other gives the trigger row clause a separate line |
| 29 | `ex35.sql` | tie | Both keep each partition bound and operand list together |
| 30 | `ex1.sql` | pg_format | Keeps the interiors of multiline comments consistently aligned |
| 31 | `ex81.sql` | tie | Equivalent table column and inline comment structure |
| 32 | `ex6.sql` | tie | Equivalent columns and constraints |
| 33 | `tsdicts.sql` | pg_format | Separates dictionary options and the actions of ALTER TEXT SEARCH |
| 34 | `ex40.sql` | Rattle | Indents the body and aligns the routine attributes |
| 35 | `test_setup.sql` | Rattle | Keeps psql commands separate and INHERITS with its table |
| 36 | `ex127.sql` | Rattle | Keeps text and empty-dollar-quote examples intact |
| 37 | `inherit.sql` | Rattle | Compact EXPLAIN and setup commands keep the regression queries visible |
| 38 | `ex30.sql` | pg_format | Keeps the subquery distinct inside the IF and aligns the block comment |
| 39 | `ex52.sql` | pg_format | Sets each RETURNS TABLE column on its own line and separates FOR EACH ROW |
| 40 | `ex58.sql` | tie | Both visibly separate the CTEs and preserve their comment blocks |

The six fresh losses concern EXPLAIN options, GIST exclusion constraints,
preserved multiline comment indentation, text-search dictionary and
configuration DDL, a subquery inside a procedural condition, and RETURNS
TABLE column lists. pg_format timed out on `create_view.sql` and exited
with an error on `collate.windows.win1252.sql`.

```diff
     AS $routine$
-BEGIN
-    RETURN 1;
-END;
+    BEGIN
+        RETURN 1;
+    END;
 $routine$
```

## Routine result columns and text-search DDL

RETURNS TABLE aligns its result columns below the routine attribute.
Text-search dictionary options have one entry per line, and ALTER TEXT
SEARCH puts the action below the object name. EXPLAIN keeps its options
together and renders its keyword in the selected case.

The checked Bazel build took 57 s and passed both the theorem and verdict.
The guard continued to accept all 361 public and 323 migration inputs
accepted by the PostgreSQL scanner. All 692 native lexer, token preservation
and second-pass checks passed, along with all 531 strict input parses.
The same two scanner-rejected guard fallbacks remain.

The fresh seed scored **38 of 40** (31 Rattle preferences,
7 ties, 2 pg_format preferences, and 0 unavailable).
Every saved seed was regenerated. Its updated score revisits structurally
changed earlier losses, with the other decisions carried forward.

| Sample seed | A/B order seed | Previous at least as readable | Rattle | Tie | pg_format | Unavailable | At least as readable |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20261220 | 822200 | 37 | 13 | 24 | 2 | 1 | 37 |
| 20261221 | 822201 | 36 | 19 | 17 | 3 | 1 | 36 |
| 20261222 | 822202 | 35 | 16 | 19 | 4 | 1 | 35 |
| 20261223 | 822203 | 37 | 21 | 16 | 2 | 1 | 37 |
| 20261224 | 822204 | 36 | 20 | 16 | 4 | 0 | 36 |
| 20261225 | 822205 | 37 | 16 | 21 | 3 | 0 | 37 |
| 20261226 | 822206 | 37 | 16 | 22 | 1 | 1 | 38 |
| 20261227 | 822207 | 39 | 24 | 15 | 0 | 1 | 39 |
| 20261228 | 822208 | 37 | 24 | 13 | 1 | 2 | 37 |
| 20261229 | 822209 | 39 | 20 | 19 | 1 | 0 | 39 |
| 20261230 | 822210 | 37 | 23 | 14 | 3 | 0 | 37 |
| 20261231 | 822211 | 39 | 26 | 13 | 1 | 0 | 39 |
| 20270101 | 831081 | 36 | 27 | 9 | 4 | 0 | 36 |
| 20270102 | 831082 | 32 | 25 | 11 | 2 | 2 | 36 |
| 20270103 | 831083 | — | 31 | 7 | 2 | 0 | 38 |

The paired benchmark against the saved speed baseline measured 1.749 ms
median fixture latency and 2.792 MiB/s, against 1.588 ms and 3.363 MiB/s.
The 1 MiB case took 0.530 s against 0.440 s. Median latency rose by 10%
for the fixtures and 20% for the large case, within the 2× budget.

Run the trial command above with these seeds for the full side-by-side
output and unified diffs. The fresh decisions follow.

| Pair | Public fixture | Preferred | Layout observation |
| ---: | --- | --- | --- |
| 1 | `security_label.sql` | Rattle | Keeps the LANGUAGE attribute and the error annotations with their statements |
| 2 | `inherit.sql` | Rattle | Short EXPLAIN options keep the test queries prominent |
| 3 | `ex37.sql` | Rattle | Keeps nested policy calls compact and routine attributes aligned |
| 4 | `numeric.sql` | Rattle | The CTE aliases and compact calls read as units |
| 5 | `geometry.sql` | Rattle | Keeps custom operators and function calls together across the geometry checks |
| 6 | `ex24.sql` | pg_format | Indents CASE as a complete argument beneath the aggregate call |
| 7 | `sqljson.sql` | Rattle | Compact EXPLAIN and derived-table aliases leave the JSON cases easy to locate |
| 8 | `subselect.sql` | Rattle | Keeps the EXPLAIN unit and row constructor compact |
| 9 | `ex83.sql` | Rattle | Leaves the quoted literal intact and avoids separating quoted names from calls |
| 10 | `create_cast.sql` | Rattle | Routine attributes and compact calls are distinct, with inline cast annotations |
| 11 | `rowsecurity.sql` | Rattle | Keeps the single-quoted routine example intact and draws attention to the MERGE action and ALTER clause |
| 12 | `regex.sql` | Rattle | Keeps regex annotations beside their tests and EXPLAIN concise |
| 13 | `numeric_big.sql` | Rattle | Retains the visible CTE alias group and indents the data rows |
| 14 | `money.sql` | Rattle | Keeps the sign with the numeric cast and the input-check calls compact |
| 15 | `ex5.sql` | Rattle | Distinguishes the body with indentation and keeps attributes aligned |
| 16 | `brin_bloom.sql` | Rattle | Storage options and inline error annotations are easy to spot |
| 17 | `dbsize.sql` | Rattle | Separates the VALUES header and gives every row the same indentation |
| 18 | `xml.sql` | Rattle | Keeps psql branches distinct and gives its SQL clear boundaries |
| 19 | `char.sql` | Rattle | Compact numeric input checks |
| 20 | `ex58.sql` | tie | Comparable CTE and table layout with different comma placement near comments |
| 21 | `spgist.sql` | tie | Both make the index option clear, with different choices about breaking short option lists |
| 22 | `ex106.sql` | Rattle | Keeps the projection aligned after nested subqueries |
| 23 | `ex27.sql` | tie | Equivalent nested join layout |
| 24 | `ex89.sql` | Rattle | Keeps operator syntax and the comment intact |
| 25 | `returning.sql` | Rattle | Separates RETURNING and gives its projection items distinct boundaries |
| 26 | `ex23.sql` | tie | Equivalent statement layout |
| 27 | `ex40.sql` | Rattle | Body indentation and aligned routine attributes are easier to scan |
| 28 | `ex111.sql` | Rattle | Compact nested calls |
| 29 | `ex84.sql` | tie | Equivalent projection and identifier layout |
| 30 | `pg_ndistinct.sql` | Rattle | Compact calls carry attention to the tested JSON inputs |
| 31 | `mvcc.sql` | pg_format | Makes the SQL inside the DO block easier to follow |
| 32 | `merge.sql` | Rattle | Separates the MERGE target, source, and predicates |
| 33 | `select_distinct_on.sql` | Rattle | Keeps EXPLAIN compact while marking the DISTINCT queries |
| 34 | `select_having.sql` | tie | Equivalent fixture layout |
| 35 | `brin.sql` | Rattle | Keeps storage options connected to the table and preserves compact calls |
| 36 | `ex11.sql` | Rattle | Gives the routine body consistent indentation and aligns its language clause |
| 37 | `varchar.sql` | Rattle | Keeps input-check calls compact against the quoted arguments |
| 38 | `ex115.sql` | Rattle | Leaves nested comments recognizable and easy to relate to their expressions |
| 39 | `ex33.sql` | tie | Equivalent statement layout |
| 40 | `domain.sql` | Rattle | Keeps the COPY directive and its payload together |

The two fresh losses were `ex24.sql`, where pg_format better separates
CASE inside an aggregate, and `mvcc.sql`, where it formats statements
inside the unqualified DO body. Rattle preserves that body's exact bytes.
The preceding fresh sample rose to 36 of 40 on targeted re-review.

```diff
-    RETURNS TABLE (role_name name, id int, created_at timestamp(3))
+    RETURNS TABLE (
+        role_name name,
+        id int,
+        created_at timestamp(3)
+    )
@@
-ALTER TEXT SEARCH CONFIGURATION cfg ALTER MAPPING REPLACE english_stem WITH simple;
+ALTER TEXT SEARCH CONFIGURATION cfg
+    ALTER MAPPING REPLACE english_stem WITH simple;
```

## Representative diffs

Grouped DDL puts storage options on separate lines and keeps partition
bounds together.

```sql
CREATE TABLE sales (
    id integer NOT NULL,
    region integer,
    CONSTRAINT sales_pk PRIMARY KEY (id, region)
) WITH (
    fillfactor = 80,
    autovacuum_enabled = FALSE
);

CREATE TABLE sales_west PARTITION OF sales_part
FOR VALUES FROM (0) TO (100);
```

The procedural revision aligns branch headers, statements and handler actions
in a compact routine. Case and inner token spelling are preserved.

```sql
BEGIN
    IF n < 0 THEN
        RETURN - 1;
    ELSIF n = 0 THEN
        RETURN 0;
    ELSE
        FOR i IN 1 .. n LOOP
            CONTINUE WHEN i = 2;
        END LOOP;
        RETURN 1;
    END IF;
EXCEPTION
    WHEN division_by_zero THEN
        RETURN NULL;
END;
```

The JOIN iteration matches pg_format on this predicate layout. The
continuation under the parenthesized predicate is indented one additional
level, and the following WHERE returns to its own indentation.

```sql
FROM
    a
    LEFT JOIN b ON a.id = b.id
        AND b.x = 2
        OR b.x = 3
    JOIN c ON (c.id = b.id
            AND c.y > 1)
WHERE
    a.x = 0
    AND a.y = 1;
```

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
procedural declaration blocks, clause recognition for statements embedded
in rules, and grouping of DDL options.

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
