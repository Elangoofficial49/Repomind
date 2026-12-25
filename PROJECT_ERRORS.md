# Project error report

## Chunk count mismatch

The report showed 651 chunks in the project, but only 516 saved in the search database. This happened because the project skips some small or non-code files when saving chunks. The report was counting those skipped chunks too, so the numbers did not line up.

I fixed the report so it counts chunks the same way the project saves them. If the numbers still do not match, the saved search database may need to be rebuilt.

## Other results

The embedding results shown in the output did not report errors. The search found all 20 sample function names. That is a good sign for simple name searches, though it does not tell us how well it answers every kind of question.
