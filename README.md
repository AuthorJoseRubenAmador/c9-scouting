# C9 Scout — VALORANT Tactical Scouting for Cloud9

**Cloud9 × JetBrains Hackathon 2026 — Category 1 (VAL / Game Changers)**

An automated tactical scouting tool that turns raw GRID telemetry into
coach-friendly, visual insights: **utility-placement heatmaps**, an
**Operator/Odin tendency profiler**, and **always-visible sample sizes** so a
coach can judge how strong each pattern is — no VOD scrubbing required.

## What it answers

- "Where does Opponent A place their Sentinel utility on Map B?"
  → heatmap of cast positions per team, per ability, with `N events / S series`.
- "Who holds the Operator, and when?"
  → rounds-with-weapon per team/player from round-start inventory snapshots,
  plus where the shooter stood (angle positions from the damage feed).
- "How much evidence backs this?"
  → every output embeds `series_scanned`, `rounds_indexed` and event counts.

## Repo layout

```
src/scout.py          engine: heatmap · operator · evidence (stdlib only)
data/derivado/        derived JSON outputs (gitignored: data license)
tests/                offline unit tests
docs/                 methodology & submission texts
```

The GRID dataset itself (**stl-hackathon-2026-grid-starter**) lives outside this
repository — its license forbids redistribution. Derived aggregates written to
`data/derivado/` are gitignored.

## Run

```sh
# 857 official GRID series (VALORANT, VCT) as CSV+JSONL.zst
export STL_DATA_DIR=../stl-hackathon-2026-grid-starter

python3 src/scout.py evidence                       # dataset coverage
python3 src/scout.py heatmap --out data/derivado/heatmap.json
python3 src/scout.py operator --out data/derivado/operator.json
```

Requires Python 3.14+ (stdlib `compression.zstd`). No third-party packages.

## Methodology (real data paths)

| Insight | Source events in the GRID feed |
|---|---|
| Utility placement heatmap | `player-used-ability` + `frame_before.position (x, y)` from each series' ability supplement |
| Operator/Odin possession | round-start snapshots (`game-started-round`, `round-started-freezetime` with `includesFullState`) → `players[*].inventory.items[*].name ∈ {Operator, Odin}` |
| Operator damage/angle | `player-damaged-player` → `state.round.damageDealtSources[*].source.name == operator` + `state.game.position` |
| Evidence | `series.csv` row count (857 series), rounds indexed, events scanned |

## JetBrains tooling

Built with **PyCharm** (JetBrains IDE): refactoring of the telemetry walker,
Run Configurations per command, and the Data Viewer for spot-checking JSONL
before the extractor was written. See `docs/`.

## License

Code MIT. Data © GRID / Riot Games — not included.