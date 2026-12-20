# Comparison scorecard

The comparison uses the two fixture directories selected by pgFormatter's
regression driver and the user-supplied migration directory. Measurements
compare both formatters at their defaults with pgFormatter's rc file disabled.
The strict PostgreSQL parser reports grammar coverage separately from the
scanner, because the regression corpus includes input for other dialects,
psql scripts, and deliberately incomplete SQL.

Formatter comparison is pending a successful proof-checking Bazel build.
