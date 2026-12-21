# V22 victory planning

`bots.v22_paths.Planner().update(game, color)` ranks alternative ways for
the acting player to reach the target. It returns the preferred style,
estimated additional turns, sorted paths and a bounded preference for each
action in victory-point units. Opening placement uses a separate policy.
The planner returns empty paths during setup, after winning or if its
bounded search finds no route.

## How it chooses

* Start with actual points for the acting seat, including held victory points.
  Combine new settlements, upgrades, additional hidden points and unclaimed
  awards. Enforce remaining pieces, upgrade prerequisites and award ties.
* Use engine board copies to verify a road capture up to five edges away.
  Search reachable sites within four new edges of the network, remove
  adjacent sites and pay once for shared roads. Check expansion again after
  the proposed award line so its roads can serve both goals.
* Estimate time from the current hand and production per round. Discount
  production under the robber. Surplus can cover missing inputs at owned
  port rates. Check current bank stock for immediate payment. Compare paying
  for roads with spending Road Building, respecting the one-card-per-turn
  restriction and delayed eligibility of newly bought Knights.
* Count joint draws of Knights and victory points without replacement.
  The projected purchase count is the median number of draws needed, capped
  at the remaining deck size. A path's probability measures only whether
  those draws supply both requirements. It does not predict game wins.
* Prefer quick paths with less exposure to contested sites and uncertain
  draws. Recent investments in roads, development, expansion and port trades
  contribute a small preference that decays over the player's own turns.
  Reconstructing this commitment from public actions makes it independent
  of repeated queries and browser reloads.

## Limits and checks

The planner uses the acting hand, public actions, visible rival scores and
public card counts. It treats unknown cards as exchangeable and never
examines the order of the deck. Estimates assume fixed production, future
bank supply and no help from trades. Opponent interference, seven discards,
new production and future ports can change the schedule. Greedy geometry
can miss alternate road joins or combinations of sites. Replanning updates
the forecast as these conditions change.

Run `python -m unittest tests.test_v22_paths` in the project environment.
The six-point regression checks an affordable three-road capture plus
Largest Army. It reserves the development play for a Knight even when the
seat also holds Road Building. Removing the port's bank stock, buying that
Knight this turn or extending the incumbent's road delays the finish.
