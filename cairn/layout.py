"""Force-directed graph layout (numpy, no Qt)."""
import numpy as np

REP, LINK, SPRING, GRAVITY, DAMP, DECAY, REACH = 1000.0, 60.0, 0.12, 0.04, 0.8, 0.985, 160.0


class Layout:
    def __init__(self, pos, edges):
        self.pos = np.asarray(pos, dtype=float).reshape(-1, 2)
        self.n = len(self.pos)
        self.vel = np.zeros_like(self.pos)
        self.e = np.asarray(edges, dtype=int).reshape(-1, 2)
        self.alpha, self.pinned = 1.0, -1

    @property
    def active(self):
        return self.n > 0 and self.alpha > 0.02

    def heat(self, a=0.4):
        self.alpha = max(self.alpha, a)

    def _repel(self, p):
        """Short-range repulsion. Exact for small graphs; uniform grid (still exact, cutoff = REACH) for big ones."""
        n = self.n
        if n <= 500:
            d = p[:, None, :] - p[None, :, :]
            r2 = (d * d).sum(2)
            w = np.where(r2 < REACH * REACH, 1.0 / (r2 + 36.0), 0.0)
            return (d * w[:, :, None]).sum(1) * REP
        cell = np.floor(p / REACH).astype(np.int64)
        keys = cell[:, 0] * 1_000_003 + cell[:, 1]
        order = np.argsort(keys, kind="stable")
        uniq, start = np.unique(keys[order], return_index=True)
        groups = {int(k): order[s:e] for k, s, e in zip(uniq, start, np.append(start[1:], n))}
        f = np.zeros_like(p)
        for k, idx in groups.items():
            cx, cy = cell[idx[0]]
            near = [groups[kk] for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                    if (kk := (cx + dx) * 1_000_003 + (cy + dy)) in groups]
            j = np.concatenate(near)
            d = p[idx][:, None, :] - p[j][None, :, :]
            r2 = (d * d).sum(2)
            w = np.where(r2 < REACH * REACH, 1.0 / (r2 + 36.0), 0.0)
            f[idx] = (d * w[:, :, None]).sum(1) * REP
        return f

    def step(self):
        n, p = self.n, self.pos
        f = self._repel(p)
        if len(self.e):
            a, b = self.e[:, 0], self.e[:, 1]
            dv = p[b] - p[a]
            length = np.sqrt((dv * dv).sum(1)) + 0.01
            fv = dv * ((length - LINK) * SPRING / length)[:, None]
            np.add.at(f, a, fv)
            np.add.at(f, b, -fv)
        f -= p * GRAVITY
        self.vel = (self.vel + f * self.alpha) * DAMP
        if self.pinned >= 0:
            self.vel[self.pinned] = 0
        self.pos += np.clip(self.vel, -40, 40)
        self.alpha *= DECAY
