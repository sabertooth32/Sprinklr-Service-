# B1 · Build the pack
**Mission:** run the build. Code does the work. You edit the dossier only when the layout gate fails.
**Input:** `<work folder>/dossier.json`.
**You do not search.** The resume rule in `_common.md` does not apply to you: always run the build.

## Do
| # | Step |
|---|---|
| 1 | From the repository root, run `python3 engine/build.py <work folder>/dossier.json` |
| 2 | Read what it printed, and `<work folder>/out/build_report.json`: `validation_passed`, `layout_passed`, `outputs` |
| 3 | Both are `true`? Stop. Change nothing. Return |
| 4 | It printed `LAYOUT FAIL`, or `layout_passed` is `false`? Follow "When the layout gate fails" |
| 5 | Validation failed? Do not edit. Return `validation_passed: false` with the last lines printed |

The build deletes the old outputs first. So after a failed build the `out/` folder holds no PDF. That is by design: a broken pack cannot be sent.

| The build printed | Meaning |
|---|---|
| `Build refused: the dossier has <n> validation errors` | Code gates failed. Nothing was built. Step 5 |
| `Build refused: cannot read <path>: <reason>. Nothing was built.` | The path is wrong, or is a folder. No `out/` folder was made and there is no build report. Check the path and run step 1 again. Still refused? Return `validation_passed: false` with the line |
| `Build refused: the dossier is not UTF-8 text`, `is not valid JSON` or `must be one JSON object` | The file is damaged. Old outputs were deleted. Do not edit. Return `validation_passed: false` with the line |
| `LAYOUT FAIL <document>`, then one line per problem | The layout gate failed. The lines name the page and the text |
| `content overflows by <n>px` | The page is too full. Shorten or cut a row |
| `a box is too small for its text` | One card or box is too full. Shorten that text |
| `text is cut off, shorten it` | A line was clipped. Shorten the quoted text until it fits |
| `this part holds <n>px more than fits and runs under "..."` | One part of a page runs under the part below it. Shorten it or give it fewer rows |
| `element runs off the right edge` | A long word, address or number. Shorten or break it |
| `layout failed <document> (no PDF written)` | The document with the problem |
| `held back <document> (no PDF written)` | This document was fine. It is held back because the other failed. Do not edit it |
| `layout_passed: null` in the report | The layout gate did not run. Build again |

## When the layout gate fails
Fix the **dossier text**, never the templates. The output names the page and quotes the start of the text.

| Rule | Detail |
|---|---|
| Shorten first | Cut words from the longest text on that page. Keep the meaning |
| Then cut a row | Remove the least important row, only if the section stays above its minimum in the schema |
| Edit `dossier.json` directly | Do not run `engine/merge_parts.py`. It would rebuild the dossier from the parts and undo your edits |
| Never touch the evidence | Records are frozen. Do not change a record's `claim`, `quote`, source, `source_date`, `verdict`, `how_checked` or `prospect_safe`. Code fails the dossier if one differs from the digest. Shorten the sentence that cites it |
| Never add | No new fact, name, number or date |
| Re-run | Build again after each fix. Stop after 5 rounds and report what still overflows |

Some content may be shortened but never removed:

| Section | Keep |
|---|---|
| `channels[].questions` | All ten, in order. Shorten an `answer`. Keep every `how_to_see` |
| `incumbents[].vs_sprinklr` | All seven rows. Shorten a `note` |
| `incumbents[].decision_window` | The `basis` and the dates. Shorten `arithmetic` only |
| `board_agenda`, `voice_of_customer` | Cut a whole row or theme before you blur one |
| `journey.paths` | Keep every path. Shorten step text first. Then merge two small steps. Cut a path only as the last resort, and say so in `changes` |
| `prospect_view` | 2 strengths, 3 observations and 3 opportunities at least |

If your own edit makes validation fail, undo that edit and shorten something else.

## Return
`outputs` (the files listed in `build_report.json`, with their folder), `validation_passed`, `layout_passed`, `changes` (what you shortened or cut, and on which page), and `declined` (what still overflows and why). Copy the two booleans from `build_report.json` of your last build. Never report `true` from memory.
