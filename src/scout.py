#!/usr/bin/env python3
"""C9 Scout — motor de scouting VALORANT para Cloud9 x JetBrains 2026.

Analiza la telemetría oficial GRID (repo hermano, nunca dentro de este repo)
y produce insights visuales para entrenadores:

  1) Utilidad colocada (placeable utility) — heatmap de posiciones de casteo
     del suplemento de habilidades VALORANT.
  2) Tendencia de Operador (Operator/Odin) — uso por equipo, jugador y fase
     de ronda, con posición de ángulos.
  3) Evidencia: tamaño de muestra (series, rondas, eventos) siempre visible.

Datos: STL_DATA_DIR (por defecto ../stl-hackathon-2026-grid-starter).
La licencia de los datos prohíbe commitearlos: todo lo derivado se escribe en
data/derivado/ (ignorado por git).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

DATA_DIR = Path(os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter"))
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "derivado"

# Utilidad "colocable" según las reglas de la categoría 1 (prioridad máxima)
PLACEABLE = {
    "cyber-cage", "trapwire", "alarmbot", "turret", "nanoswarm",
    "seize", "ghost", "wall", "embrace", "creep", "maw",  # variantes por agente
    "vision-drone", "watch-them-fall",  # placeholder tolerante: se filtra abajo
}

def open_zstd(path: Path):
    """Abre un .jsonl.zst como stream de líneas (zstd de stdlib en Py3.14+)."""
    from compression import zstd
    return zstd.open(path, "rt", encoding="utf-8")


def load_series_index() -> list[dict]:
    idx = DATA_DIR / "val" / "series.csv"
    with open(idx, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_meta(name: str) -> list[dict]:
    with open(DATA_DIR / "meta" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def iter_ability_casts(series_row: dict):
    """Casteos de habilidades con posición (suplemento VALORANT)."""
    supp = series_row.get("ability_supplement") or ""
    if not supp:
        return
    path = DATA_DIR / supp
    if not path.exists():
        return
    with open_zstd(path) as f:
        for line in f:
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            yield rec


def build_util_heatmap(team_filter: str | None = None, min_events: int = 5) -> dict:
    """Heatmap de utilidad colocada por equipo/adversario.

    Salida: {equipo: {ability: {bins_xy: [[...]], total, series, muestra}}}
    """
    players = {p["player_id"]: p for p in load_meta("players.csv")}
    series = load_series_index()
    casts = defaultdict(lambda: defaultdict(list))  # team -> ability -> [(x,y)]
    series_seen = defaultdict(set)

    for row in series:
        teams = row["teams"]  # "EG (1) vs LOUD"
        for rec in iter_ability_casts(row):
            pid = str(rec.get("player_id", ""))
            info = players.get(pid, {})
            team = info.get("latest_team_name") or info.get("name") or "unknown"
            if team_filter and team_filter.lower() not in team.lower():
                continue
            fa = rec.get("frame_before") or {}
            pos = fa.get("position") or {}
            if "x" not in pos or "y" not in pos:
                continue
            ability = rec.get("ability", "unknown")
            casts[team][ability].append((float(pos["x"]), float(pos["y"])))
            series_seen[team].add(row["series_id"])

    out = {}
    for team, ab_map in casts.items():
        out[team] = {}
        for ability, pts in ab_map.items():
            if len(pts) < min_events:
                continue
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            out[team][ability] = {
                "total": len(pts),
                "series": len(series_seen[team]),
                "x_min": min(xs), "x_max": max(xs),
                "y_min": min(ys), "y_max": max(ys),
                "centroid": [sum(xs) / len(xs), sum(ys) / len(ys)],
                "points_sample": pts[:50],
            }
    return out


def operator_tendencies(team_filter: str | None = None) -> dict:
    """Tendencia de Operator/Odin por equipo y jugador.

    La telemetría GRID no trae un evento 'compró Operator': el arma vive en el
    inventario del estado completo de ronda (seriesState / actor.state en
    game-started-round y round-started-freezetime). Contamos rondas donde cada
    jugador tenía Operator/Odin al inicio de ronda.
    """
    players = {p["player_id"]: p for p in load_meta("players.csv")}
    series = load_series_index()
    hold = defaultdict(lambda: defaultdict(Counter))  # team -> weapon -> player -> rondas
    rounds_seen = Counter()          # team -> rondas escaneadas
    series_seen = defaultdict(set)

    def walk_state(state):
        """(team_name, player_id, player_name, [weapons]) desde un snapshot."""
        games = state.get("games") or ([state] if state.get("teams") else [])
        for g in games:
            for t in g.get("teams") or []:
                tname = t.get("name") or "unknown"
                for pl in t.get("players") or []:
                    inv = (pl.get("inventory") or {})
                    items = inv.get("items") or []
                    ws = [i.get("name") for i in items
                          if i.get("name") in ("Operator", "Odin")]
                    yield tname, str(pl.get("id", "")), pl.get("name", ""), ws

    scanned = 0
    for row in series:
        if not row.get("file"):
            continue
        path = DATA_DIR / row["file"]
        if not path.exists():
            continue
        scanned += 1
        with open_zstd(path) as f:
            for line in f:
                try:
                    env = json.loads(line)
                except json.JSONDecodeError:
                    continue
                for ev in env.get("events", []):
                    if ev.get("type") not in ("game-started-round",
                                              "round-started-freezetime",
                                              "round-ended-freezetime",
                                              "game-ended-round"):
                        continue
                    for src in (ev.get("actor") or {}, ev.get("target") or {},
                                ev.get("seriesState") or {}):
                        state = src.get("state") or src
                        if not isinstance(state, dict) or not state.get("teams"):
                            continue
                        for tname, pid, pname, ws in walk_state(state):
                            if team_filter and team_filter.lower() not in tname.lower():
                                continue
                            rounds_seen[tname] += 1
                            series_seen[tname].add(row["series_id"])
                            if ws:
                                info = players.get(pid, {})
                                who = info.get("name") or pname or pid
                                for w in ws:
                                    hold[tname][w][who] += 1
                        break  # primer snapshot válido por evento

    return {
        "teams": {t: {w: dict(c) for w, c in wk.items()}
                  for t, wk in hold.items()},
        "rounds_indexed": sum(rounds_seen.values()),
        "rounds_per_team": dict(rounds_seen),
        "series_scanned": scanned,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="C9 Scout engine")
    ap.add_argument("command", choices=["heatmap", "operator", "evidence"])
    ap.add_argument("--team", help="filtra por nombre de equipo (ej. Cloud9)")
    ap.add_argument("--out", help="archivo JSON de salida")
    args = ap.parse_args(argv)

    if not DATA_DIR.exists():
        print(f"ERROR: datos GRID no encontrados en {DATA_DIR}", file=sys.stderr)
        return 2

    if args.command == "heatmap":
        res = build_util_heatmap(args.team)
    elif args.command == "operator":
        res = operator_tendencies(args.team)
    else:
        series = load_series_index()
        res = {
            "series_total": len(series),
            "ability_supplements": sum(1 for s in series if s.get("ability_supplement")),
            "data_dir": str(DATA_DIR),
        }

    text = json.dumps(res, indent=2, ensure_ascii=False)
    if args.out:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"OK → {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())