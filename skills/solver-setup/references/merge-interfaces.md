# Adding an interface to a solver skill

A solver has one skill whatever the number of language bindings. Use this when the target
binding's solver already has a skill, `solvers/<solver>/skills/dcp-<name>/`. The layout is in
[the template](skill-template.md).

## 1. Add the card

1. Write `interfaces/<interface>.md` with `skills/solver-skill-card`, including its
   verification, run inside the new integration's image.
2. Add a row to the router's install table, linking the card.
3. Add the binding to `description`, `compatibility` and `metadata.interfaces` (native
   bindings first), its documentation to the router's `## Documentation`, and its tested version to
   `solvers/<solver>/sources.md`.

The other cards are not touched: a card holds what is true for its own binding only.

## 2. Verify

- `generation.skills validate --project`, `rosetta-mentions`, `skills-ref validate`.
- The toy-problem round passes for the new interface.
- One standalone review of the whole skill, recorded in the run's `report.md`.

Then put the integration beside the skill, `solvers/<solver>/<interface>/`, so tools find the
card from the integration's folder name. Each integration stays testable on its own:
`check_integration.py <id>` and `generation.readiness` take one id.
