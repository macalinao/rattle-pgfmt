# Comparison scorecard

The harness uses pgFormatter 5.11 with `-X` to disable local configuration and
pglast 7.13 with the PostgreSQL 17.7 scanner and parser. It scans the two input
directories selected by pgFormatter's regression driver at
[c12828d](https://github.com/darold/pgFormatter/tree/c12828d5aa6baa67fd2f12e388040403fa75184f)
and a separate migrations directory. The independent scanner checks byte
spelling and token kind, folds keyword case, and compares comments and
dollar-quoted tokens verbatim. A single-byte decoding fallback lets it
inspect legacy-encoded fixtures while comparing the original token bytes.
The strict parser uses UTF-8 and reports grammar acceptance separately.

| Measure | pgFormatter fixtures | Migrations |
| --- | ---: | ---: |
| Inputs | 369 | 323 |
| Inputs accepted by PostgreSQL's scanner | 361 | 323 |
| Inputs accepted by PostgreSQL's strict parser | 208 | 323 |
| Rattle byte round trips through the lexer | 369 | 323 |
| Rattle input/output token signatures equal | 369 | 323 |
| Rattle preserves independent PostgreSQL tokens | 361 | 323 |
| pg_format preserves independent PostgreSQL tokens | 126 | 236 |
| Rattle output accepted by the strict parser | 208 | 323 |
| pg_format output accepted by the strict parser | 200 | 323 |
| Rattle byte-identical second pass | 369 | 323 |
| pg_format byte-identical second pass | 317 | 323 |
| Rattle stable, pg_format changes on successful rerun | 43 | 0 |
| Rattle output unchanged from input | 142 | 0 |
| Outputs byte-identical to each other | 11 | 7 |
| Outputs differ | 349 | 316 |
| Rattle invocation failures | 0 | 0 |
| pg_format invocation failures | 9 | 0 |

All 692 inputs passed Rattle's round-trip, token-signature, and second-pass
checks. All 684 inputs accepted by PostgreSQL's scanner kept their independent
token sequence. All 531 inputs accepted by PostgreSQL's parser remained
parseable.

The reference may reflow comments or reformat function bodies. Those edits
can fail the byte-sensitive token comparison even when the SQL is equivalent.
Several upstream fixtures include psql commands, inline COPY data, other
dialects, historical string settings, or partial statements. The Rattle
lexer and diagnostics check these fixtures too. Inputs that PostgreSQL's
independent scanner rejected have no independent token comparison.

## Examples

- **Better stability.** In the public `ex110.sql` fixture, running Rattle on its
  output produces identical bytes. A second pg_format pass changes its output.
- **Equal.** Both produce identical output for
  `select a,b from t where a>0 and b<2;`,
  `with a as(select 1) select * from a;`,
  `insert into t(a,b) values(1,2),(3,4);`,
  `update t set a=1,b=2 where id=3 returning id;`, and
  `select * from (select a from t)x;`.
- **Worse layout.** For
  `alter table t add column a integer, add column b text;`,
  pg_format puts each action on its own indented line and uppercases
  `ADD`. Rattle leaves the actions inline. For a PL/pgSQL function, pg_format
  arranges the header and body over multiple lines. Rattle leaves the body
  bytes intact and leaves most of the header inline.

The sampled SELECT, CTE, subquery, INSERT, and UPDATE cases match. The
corpus shows substantial gaps in broader layout parity, including ALTER TABLE,
GROUPING SETS, richer keyword coverage, and formatting inside SQL and PL/pgSQL
bodies. Runtime checks cover the observed inputs. The remaining renderer idempotence proof is
described in the [README](README.md#verification-status).
