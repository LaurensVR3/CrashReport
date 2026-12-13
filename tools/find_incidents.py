"""Find the player's car-to-car incidents in an M0 race log.

Online the collision callback never names the other car (spike S2), so incidents come from
`sample` lines: the player's damage jumps while another car is within NEAR_M metres in the same
sample. Hits within MERGE_S seconds of each other are one incident (docs/SPEC.md, Ranking).
Solo hits (no car near) are left out: they are not reportable.

    python tools/find_incidents.py <log.jsonl> [-o incidents.json]
"""
import argparse
import json
import math
import sys

DAMAGE_JUMP = 2.0  # summed damage increase between two samples that counts as a hit
NEAR_M = 4.0       # other car within this distance at the hit
MERGE_S = 3.0      # hits closer together than this are one incident


def read_log(path):
    header, samples = None, []
    with open(path, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if d.get("type") == "session" and header is None:
                header = d
            elif d.get("type") == "sample":
                samples.append(d)
    if header is None:
        raise ValueError(f"{path}: no session line")
    return header, samples


def find_incidents(header, samples):
    ix = {k: i for i, k in enumerate(header["sample_fields"])}
    d0, d4 = ix["damage_0"], ix["damage_4"]
    player = header.get("player_car_index", 0)
    names = {c["car_index"]: c.get("driver", "") for c in header.get("cars", [])}

    def pos(row):
        return (row[ix["x"]], row[ix["y"]], row[ix["z"]])

    hits, last_damage = [], None
    for s in samples:
        rows = {r[0]: r for r in s["cars"]}
        me = rows.get(player)
        if me is None:
            continue
        damage = sum(v or 0 for v in me[d0:d4 + 1])
        jumped = last_damage is not None and damage - last_damage > DAMAGE_JUMP
        last_damage = damage
        if not jumped or me[ix["in_pitlane"]]:
            continue
        near = min(((math.dist(pos(me), pos(r)), i) for i, r in rows.items() if i != player), default=None)
        if near is None or near[0] > NEAR_M:
            continue
        hits.append({
            "session_time_s": s["session_time_s"], "replay_frame": s["replay_frame"],
            "car_index": near[1], "distance_m": round(near[0], 2), "damage": round(damage, 1),
            "speed_kmh": me[ix["speed_kmh"]], "lap": me[ix["lap_count"]],
        })

    incidents = []
    for h in hits:
        if incidents and h["session_time_s"] - incidents[-1]["hits"][-1]["session_time_s"] < MERGE_S:
            incidents[-1]["hits"].append(h)
        else:
            incidents.append({"hits": [h]})
    out = []
    for inc in incidents:
        first, others = inc["hits"][0], []
        for h in inc["hits"]:
            if h["car_index"] not in others:
                others.append(h["car_index"])
        out.append({
            "session_time_s": first["session_time_s"],
            "replay_frame": first["replay_frame"],
            "lap": first["lap"],
            "other_cars": [{"car_index": i, "driver": names.get(i, "")} for i in others],
            "hits": inc["hits"],
        })
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log")
    ap.add_argument("-o", "--out", help="write incidents as JSON here (default: print)")
    a = ap.parse_args(argv)
    header, samples = read_log(a.log)
    result = {"log": a.log, "track_id": header.get("track_id"), "session_index": header.get("session_index"),
              "player_car_index": header.get("player_car_index", 0), "incidents": find_incidents(header, samples)}
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    else:
        sys.stdout.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
