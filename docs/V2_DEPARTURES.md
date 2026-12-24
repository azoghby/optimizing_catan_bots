# Award wins after an OpenHex seat leaves

[DepartureSeat](../evaluations/v2departures.py) is an opt-in OpenHex adapter around Sites. Construct `DepartureSeat(board)` with the standard coordinate-format board and pass the same filtered snapshot, seat color and event history used by the normal adapter. No finalist, ladder or offline wiring changed.

## Why an award can disappear from the bot's plans

The [privacy audit](V2_PRIVACY.md) identified a conservative Army check. When public Knight counts are 2, 1, 2 and 4 and the holder of four leaves, the reference engine leaves Army vacant. The first seat can play an old Knight to reach three and take the award. Counting the departed four as an active opponent suppresses that finish.

The pinned engine's `_exec_leave_game` also recomputes Longest Road among active seats. A departed seven-road holder can retain a public length of seven. The bridge's historical maximum can therefore obscure a legal fifth-road win. Departed buildings still interrupt a trail and departed edges still occupy space. Erasing their pieces, played cards or scores would corrupt the game history.

## Scope

* The extra check runs on the current player's standard four-seat, ten-point, normal-robber snapshot after a departure. It counts our settlements, cities, current awards and private victory cards once. At eight or nine points it can certify a single action worth two new points. It never modifies the projected state, score, hand, deck or public counts.
* A Knight needs an eligible copy, an open development-card window and a strict lead over every active competitor after play, with a minimum of three. The pinned engine checks victory immediately after the action even if it creates a pending theft. Any different land hex is legal under normal robber rules.
* A road needs either a paid post-roll build with wood and brick or a pending free placement. Enumerate empty edges attached to our buildings or unobstructed road endpoints. Search trails that use an edge at most once and allow an opponent's building only as a start or end. The search is bounded by 15 owned edges and the standard board's 72 physical edges. Require at least five and strictly more than every other active player's public length.
* The adapter reads departures from `leftPlayers`, independent of event replay completeness. It reads only public rival information. A departed actor is never asked to play. If no certificate applies, the usual Sites policy handles the prompt. Its forecasts can still overestimate departed production or future turns. Multi-action finishes, settlement cuts, trade valuation and friendly robber rules are outside the correction.

## Validation

The [fixtures and generated checks](../tests/test_v2departures.py) use the pinned local engine, synthetic positions, the official seat filter and the actual wire action decoder. They execute departures through `leaveGame`. Both paid and free placements, before- and after-roll Knights, a second departure, an old Knight beside a new one, incumbent and vacant ties, blocked junctions and insufficient points are covered. Swapping two rivals' hidden hands and development cards left their filtered view and the decision unchanged.

| Local reference check | Positions | Immediate wins | Mismatches |
| --- | ---: | ---: | ---: |
| Generated road networks with and without cuts | 512 | 151 | 0 |
| Knight distributions with a departing holder | 229 | 53 | 0 |

For roads, compare with all one-edge extensions using the reference trail calculation and execute every claimed winning edge. For Army, sweep active counts from zero to four and departing counts from three to five, excluding impossible Knight totals, invalid holders and games already won. Compare against playing a legal Knight in the engine and execute every positive wire response. These are targeted rule checks. They do not measure how frequently departures affect ranked outcomes.

A single-worker microbenchmark timed 3,000 calls per fixed filtered snapshot with `perf_counter_ns`. The p95 for the extra check alone was 0.46 µs without a departure, 3.0 µs for a winning Knight, 113 µs for a winning road and 503 µs for a cut road with no finish. The largest observation was 20.3 ms under concurrent machine load. Timings exclude networking, snapshot creation and Sites fallback.

Run with the pinned OpenHex environment on the Python path.

```sh
python -m unittest tests.test_v2departures tests.test_v2win_review tests.test_v2privacy tests.test_v2integration tests.test_hexbridge
python -c 'from tests.test_v2departures import check_armies, check_trails; print(check_armies(), check_trails(512))'
```
