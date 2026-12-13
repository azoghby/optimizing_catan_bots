# What would count as stronger play?

The current evidence supports a local improvement in one decision class. It leaves both overall strength and performance against people open. This review uses the published repository results. No new matches or human responses are included.

## Reading the existing studies

| Evidence | What it supports | Limit on interpretation |
| --- | --- | --- |
| [v_17 city switches](V17_RESULTS.md#city-and-development-census) | On 80 boards where the decision changed, the estimated win gain was 5.78 percentage points (95% interval 2.58 to 9.06). | Only 670 of 13,599 eligible decisions switched. Each of 16 futures per board reused that starting position. All seats followed v_16 after the first move. |
| [v_17 whole games](V17_RESULTS.md#full-games-and-practice-availability) | On 360 matched boards the difference against v_16 was −0.28 points (−3.33 to +2.50). | Both modest harm and modest benefit remain plausible. The 1,080 games cover three versions on the same boards. |
| [Learning round four](REPLAY_LEARNING.md#first-four-rounds) | Four previous losses became wins and one win became a loss. | Only five boards changed the win indicator. Inspect the frequency of changed decisions separately from the frequency of changed outcomes. |
| [Expert exam](EXPERT_EXAM.md#frozen-policy-results) | Two recordings give concrete examples of human disagreement with v_11. | Decisions within each board depend on earlier moves. Exact agreement cannot rank the strength of v_17 against humans. |
| [Self-review](SELF_REVIEW.md) | On board 823010 the ordering of two actions reversed in fresh simulations. | Selecting the largest observed gains exaggerates them. Keep discovery, independent verification and whole-game testing separate. |

For future simulation reports, show the number of distinct boards, how many reached an eligible decision, how many changed a move, wins gained and lost, and the paired interval across **all** boards. Report completion and latency alongside strength. Freeze the comparison and seed range before evaluating. Keep the existing promotion criteria. A volunteer survey answers a different question.

## Volunteer pilot analysis

Use the [offline playtest](OFFLINE_PLAYTEST.md) for a baseline. Freeze this analysis plan before inviting volunteers. Store responses privately, with a random tester code stable across sessions. Each tester and game combination should appear once. Resolve duplicate or contradictory records before summarizing. Keep observations from different versions separate.

1. **Feasibility first.** Count volunteers invited, responders, attempted sessions, offline sessions and completed sessions. Include setup failures as incomplete attempts and report their count separately. For the offline result, report completed offline sessions divided by offline attempts. A session without verified offline use cannot establish offline reliability. Describe why attempts ended where known. Missing responses cannot be counted as successful sessions.
2. **Primary player judgment.** Use credibility on the 1–5 scale. Average the available ratings for each tester within each version, then average those tester means. Show the number of raters, missing responses and distribution of scores. A tester giving 5 and 3 and another giving 2 yield a mean of 3.0. Report negotiation and adaptation separately using the same method. Leave unobserved behaviors blank.
3. **Strength.** For each tester, divide human wins by completed games with a known outcome. Average those fractions equally across testers who have an outcome. Show raw wins, completed games, missing outcomes and unique contributors. Three opponents share a table, so a human loss supplies one result. A 25% win rate assumes interchangeable seats and players, which this study does not establish.
4. **Check sensitivity.** Repeat on each person's first recorded attempt only, preserving intake order. Break out experience groups descriptively when privacy allows. Report if conclusions depend on repeat players or on including ratings from unfinished sessions. Retain all failures in feasibility counts.
5. **Review examples.** Count distinct testers reporting each issue type. Read examples from wins and losses. Flag a recurring concern when two independent testers describe the same behavior. Investigate a single severe failure immediately. A missing note is ambiguous. Do not infer that a player saw no issues.

Publish only aggregate results. A small, self-selected pilot can identify friction and recurring concerns. It cannot establish a population ranking. Report who participated in broad experience bands and avoid public quotes without separate permission.

## A later comparison

When two frozen versions are available, assign each participant one game with each version on different fresh boards. Randomize order in balanced blocks within experience groups. Keep settings and the person's seat fixed. Record order separately, conceal version labels if feasible and collect each rating before the next game. A visible version label should be disclosed as a potential bias.

Choose the smallest worthwhile credibility difference and a fixed recruitment target before the comparison, using pilot variability or a separate paired feasibility sample for planning. Use the mean within-person change in credibility as the primary estimate. Resample complete participant pairs with replacement 10,000 times and report the 2.5th and 97.5th percentiles as a descriptive 95% interval. For very small samples show the raw counts of higher, tied and lower ratings and avoid precision claims. Report withdrawals by assigned order and version. Show results by order to check for learning effects. Keep human wins and other ratings exploratory. Reserve new participants and unseen examples for a later confirmation if feedback informs revisions.
