# Signal Forge

Original OMNI X turn-based mini game, built 2026-12-16 after studying public
make.fun winner summaries (no code, art, or assets copied).

## Lessons applied
- One central mechanic: step on tiles to expose hidden anomalies. It drives
  movement, bot AI pressure, forecasts, and scoring.
- Quantified depth: seeded sectors, 8 anomaly types, 6 anomalies per sector,
  endless sector counter.
- Damage forecast on hover before committing a move.
- Transparent score: `found*200 + max(0,30-turn)*10 + hp*25`.

## Play
Open `index.html` in a browser. Move with adjacent tiles, 3 energy per turn,
bots chase on end turn. Find all 6 anomalies before HP runs out.

## Test
`node test.js`
