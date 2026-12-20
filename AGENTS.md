# Working on rattle-pgfmt

Read the pinned Rattle checkout's `skills/rattle/SKILL.md` and
`skills/antt/SKILL.md`. The README gives the pinned bootstrap commands.

- Build and check proofs with `nice -n 19 ionice -c3 bazelisk build //:pgfmt`.
- Iterate on proof goals with `nice -n 19 ionice -c3 bazelisk run //:pgfmt.dev`.
  The normal build is required for a verdict.
- Compare with `python3 tools/compare.py --formatter bazel-bin/pgfmt --upstream PATH --migrations PATH`.
  Keep private fixture content and diffs out of the repository.
