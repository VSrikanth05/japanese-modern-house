"""Proves every room can be walked to, using the same collision data as the browser tour.

python scripts/check_walkable.py
Flood-fills a 5 cm grid from the genkan with a body of the given radius, allowing steps up to 0.36 m.
"""
import json, math, os
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = json.load(open(os.path.join(ROOT, "exports", "collision.json")))
boxes = [b for k in data.values() for b in k["boxes"]]; floors = [f for k in data.values() for f in k["floors"]]
X0, Y0, X1, Y1, C = -5, -12, 29.5, 21.5, .05
NX, NY = int((X1 - X0) / C), int((Y1 - Y0) / C)
START = (1.6, 1.5)
ROOMS = {"Genkan": (2.6, 1.8), "Living": (6.3, 3.4), "Kitchen aisle": (8.1, 1.1), "Dining": (6.5, 5.9), "Tatami (tea room)": (11.4, 4.2), "Bedroom": (4.4, 8.3), "Bed alcove": (2.4, 5.2),
         "Hinoki bath": (12.2, 7.0), "Engawa": (8.0, 7.6), "Zen garden": (6.0, 12.6), "Stone bench": (1.5, 13.4), "Forecourt": (4.0, -3.0), "Entrance gate": (1.4, -9.8), "Pool deck": (19.4, 5.2), "Loungers": (22.9, 5.2), "Campfire circle": (20.6, 10.6), "East lawn": (26.5, 8.0), "Behind the courtyard": (6.0, 18.5)}
STEP = .36


def floor_at(x, y):
    zs = [f[4] for f in floors if f[0] <= x <= f[2] and f[1] <= y <= f[3]]
    return max(zs) if zs else None


def run(radius):
    fl = [[floor_at(X0 + (i + .5) * C, Y0 + (j + .5) * C) for i in range(NX)] for j in range(NY)]
    blocked = [[False] * NX for _ in range(NY)]
    for b in boxes:
        for j in range(max(0, int((b[1] - radius - Y0) / C)), min(NY, int((b[3] + radius - Y0) / C) + 1)):
            for i in range(max(0, int((b[0] - radius - X0) / C)), min(NX, int((b[2] + radius - X0) / C) + 1)):
                x, y = X0 + (i + .5) * C, Y0 + (j + .5) * C; f = fl[j][i]
                if f is None or b[4] >= f + 1.75 or b[5] <= f + STEP: continue
                dx, dy = max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3])
                if dx * dx + dy * dy < radius * radius - 1e-9: blocked[j][i] = True
    cell = lambda p: (int((p[0] - X0) / C), int((p[1] - Y0) / C))
    s = cell(START); seen = {s}; q = deque([s])
    while q:
        i, j = q.popleft()
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (i + a, j + b)
            if n in seen or not (0 <= n[0] < NX and 0 <= n[1] < NY): continue
            f0, f1 = fl[j][i], fl[n[1]][n[0]]
            if f1 is None or blocked[n[1]][n[0]] or f1 - f0 > STEP: continue
            seen.add(n); q.append(n)
    return {r: any((c[0] + a, c[1] + b) in seen for a in range(-3, 4) for b in range(-3, 4)) for r, c in ((r, cell(p)) for r, p in ROOMS.items())}


if __name__ == "__main__":
    ok = True
    for r, label in ((.25, "body radius used by the browser tour"), (.45, "0.90 m wide clear path")):
        res = run(r); bad = [k for k, v in res.items() if not v]
        print(f"radius {r:.2f} m ({label}): {sum(res.values())}/{len(res)} reachable" + (f"  BLOCKED: {bad}" if bad else "")); ok &= not bad
    raise SystemExit(0 if ok else 1)
