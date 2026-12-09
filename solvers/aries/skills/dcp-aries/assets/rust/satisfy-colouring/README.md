# Graph colouring from a JSON file (satisfy)

**Problem:** colour the Petersen graph with 3 colours, neighbours differing; the instance is `data.json`.
**Shows:** reading an instance with `serde_json` (sizes taken from the data), `neq`, `solve`.
**Run:** `cargo run --release --quiet -- data.json`
**Expected:** `coloured:`
