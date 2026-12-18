"""Seeded tabletop scenes with irreversible, per-physics-step safety checks."""
from math import cos, radians
import xml.etree.ElementTree as ET

import numpy as np

POSTS = tuple(f"post{i}" for i in range(4))
MAX_SHIFT = .003
MAX_ANGLE = 5
MIN_UP = cos(radians(MAX_ANGLE))
MIN_QUAT_DOT = cos(radians(MAX_ANGLE / 2))


def objects(task, seed):
    """Reuse the original physical cube and tray, with independent placements."""
    from scene import RED, block, box, cyl, objects as legacy_objects, vec

    if seed is not None and (type(seed) is not int or seed < 0):
        raise ValueError("seed must be a nonnegative integer or None")
    rng = np.random.default_rng(0 if seed is None else seed)
    # Leave room for the wrist beside the divider without forcing the elbow
    # against its joint limit on the side nearest the robot base.
    x = rng.uniform(-.146, -.132) if task == "barrier" else rng.uniform(-.148, -.123)
    side = rng.choice((-1, 1))
    y = side * rng.uniform(.065, .115)
    tray = (rng.uniform(.120, .132), -side * rng.uniform(.035, .095), 0)
    root = ET.fromstring(f"<root>{legacy_objects('pick')}</root>")
    root.find("body[@name='item']").set("pos", vec((x, y, .025)))
    root.find("body[@name='target']").set("pos", vec(tray))
    s = "".join(ET.tostring(b, encoding="unicode") for b in root)

    if task == "select":
        s += block("other", rng.uniform(-.148, -.123), -side * rng.uniform(.065, .115), RED)
        s += cyl((x + .060, y, .0005), .018, .0004, "1 .83 .02", 'name="marker"')
    elif task == "barrier":
        height = rng.uniform(.145, .185)
        wx = rng.uniform(-.007, -.003)
        s += box((wx, 0, height / 2), (.008, .255, height / 2),
                 ".75 .32 .12", 'name="wall"', True)
        s += box((wx, 0, height), (.008, .255, .0004), "1 .76 .08")
    elif task == "fragile":
        across_x = rng.integers(2)
        for name, (i, j) in zip(POSTS, ((-1, -1), (-1, 1), (1, -1), (1, 1))):
            a, b = i * .052, j * .016
            dx, dy = (a, b) if across_x else (b, a)
            s += f'<body name="{name}" pos="{vec((x + dx, y + dy, .05))}"><freejoint/>'
            s += box((0, 0, 0), (.010, .010, .05), ".08 .67 .61", 'mass=".035"', True)
            s += box((0, 0, .045), (.0101, .0101, .003), "1 .87 .54")
            s += "</body>"
    else:
        raise ValueError("unknown precision task")
    return s


class Judge:
    """Latch the first violation since the settled initial state."""

    def __init__(self, lab):
        self.reason = ""
        if lab.task == "barrier":
            self.wall = lab.m.geom("wall").id
        elif lab.task == "select":
            other = lab.d.body("other")
            self.tracked = [(other, other.xpos.copy())]
            self.orientation = other.xquat.copy()
        elif lab.task == "fragile":
            self.tracked = [(b, b.xpos.copy()) for b in map(lab.d.body, POSTS)]
        else:
            raise ValueError("unknown precision task")

    def update(self, lab):
        if self.reason:
            return
        if lab.task == "barrier":
            # Everything except the robot and item is static in this scene.
            if np.any(lab.d.contact.geom == self.wall):
                self.reason = "wall_contact"
            return
        for body, origin in self.tracked:
            delta = body.xpos - origin
            moved = delta @ delta > MAX_SHIFT**2
            if lab.task == "select":
                if moved or abs(body.xquat @ self.orientation) < MIN_QUAT_DOT:
                    self.reason = "wrong_item"
                    return
            elif moved or body.xmat[8] < MIN_UP:
                self.reason = "post_disturbed"
                return

    def result(self, lab):
        return not self.reason, self.reason
