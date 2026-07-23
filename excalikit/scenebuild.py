"""Deterministic Excalidraw scene construction.

Layout is code, not prompts: a fixture must be seedable, cheap to regenerate,
and byte-identical run to run. Everything nondeterministic (ids, seeds, nonces)
derives from one random.Random(seed).
"""

from __future__ import annotations

import random


def _base(el_id, el_type, x, y, w, h, rng, **over):
    el = {
        "id": el_id,
        "type": el_type,
        "x": x,
        "y": y,
        "width": w,
        "height": h,
        "angle": 0,
        "strokeColor": "#1e1e1e",
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": 2,
        "strokeStyle": "solid",
        "roughness": 1,
        "opacity": 100,
        "groupIds": [],
        "frameId": None,
        "roundness": None,
        "seed": rng.randrange(1, 2**31),
        "version": 1,
        "versionNonce": rng.randrange(1, 2**31),
        "isDeleted": False,
        "boundElements": None,
        "updated": 0,
        "link": None,
        "locked": False,
    }
    el.update(over)
    return el


class SceneBuilder:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.elements = []
        self._n = 0

    def _next_id(self, prefix):
        self._n += 1
        return f"{prefix}{self._n:03d}"

    def _add(self, el):
        self.elements.append(el)
        return el

    def rect(self, x, y, w=160, h=60, text=None, bg="transparent", stroke="#1e1e1e",
             stroke_style="solid"):
        """A rectangle, optionally with a bound text label (containerId)."""
        r = self._add(_base(self._next_id("rect"), "rectangle", x, y, w, h, self.rng,
                            backgroundColor=bg, strokeColor=stroke,
                            strokeStyle=stroke_style,
                            roundness={"type": 3}))
        if text is not None:
            t = self.text(x + 10, y + h / 2 - 10, text, container=r["id"])
            r["boundElements"] = [{"id": t["id"], "type": "text"}]
        return r

    def text(self, x, y, content, size=16, container=None):
        lines = content.split("\n")
        t = self._add(_base(self._next_id("text"), "text", x, y,
                            max(len(l) for l in lines) * size * 0.6,
                            len(lines) * size * 1.25, self.rng,
                            text=content, fontSize=size, fontFamily=1,
                            textAlign="left", verticalAlign="top",
                            containerId=container, originalText=content,
                            lineHeight=1.25, baseline=size))
        return t

    def arrow(self, src, dst, bound=True):
        """An arrow between two elements. bound=True writes real start/endBinding
        and registers on both endpoints' boundElements — the machine-readable
        form. bound=False draws the same arrow positioned by geometry alone."""
        x1 = src["x"] + src["width"]
        y1 = src["y"] + src["height"] / 2
        x2, y2 = dst["x"], dst["y"] + dst["height"] / 2
        a = self._add(_base(self._next_id("arrw"), "arrow", x1, y1, x2 - x1, y2 - y1,
                            self.rng,
                            points=[[0, 0], [x2 - x1, y2 - y1]],
                            lastCommittedPoint=None,
                            startArrowhead=None, endArrowhead="arrow",
                            startBinding=None, endBinding=None))
        if bound:
            a["startBinding"] = {"elementId": src["id"], "focus": 0, "gap": 1}
            a["endBinding"] = {"elementId": dst["id"], "focus": 0, "gap": 1}
            for endpoint in (src, dst):
                endpoint.setdefault("boundElements", None)
                endpoint["boundElements"] = (endpoint["boundElements"] or []) + [
                    {"id": a["id"], "type": "arrow"}
                ]
        return a

    def frame(self, name, members, pad=24):
        xs = [m["x"] for m in members] + [m["x"] + m["width"] for m in members]
        ys = [m["y"] for m in members] + [m["y"] + m["height"] for m in members]
        f = self._add(_base(self._next_id("fram"), "frame",
                            min(xs) - pad, min(ys) - pad,
                            max(xs) - min(xs) + 2 * pad, max(ys) - min(ys) + 2 * pad,
                            self.rng, name=name))
        for m in members:
            m["frameId"] = f["id"]
        return f

    def group(self, members):
        gid = self._next_id("grp")
        for m in members:
            m["groupIds"] = m.get("groupIds", []) + [gid]
        return gid

    def freedraw(self, x, y, n_points=12, spread=40):
        pts = [[0, 0]]
        for _ in range(n_points - 1):
            pts.append([pts[-1][0] + self.rng.uniform(-spread, spread),
                        pts[-1][1] + self.rng.uniform(-spread, spread)])
        return self._add(_base(self._next_id("draw"), "freedraw", x, y,
                               spread * 2, spread * 2, self.rng,
                               points=pts, pressures=[], simulatePressure=True,
                               lastCommittedPoint=None))

    def scene(self, files=None):
        return {
            "type": "excalidraw",
            "version": 2,
            "source": "excalikit-fixgen",
            "elements": self.elements,
            "appState": {"gridSize": None, "viewBackgroundColor": "#ffffff"},
            "files": files or {},
        }
