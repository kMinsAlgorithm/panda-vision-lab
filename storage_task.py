"""Sliding cabinet and ordered completion checks for the storage exercise."""
import numpy as np

TRAVEL = .148
OPEN = .140
CLOSED = .004
BAY = np.array([.076, .061])
FLOOR = .008
LID = .078
HANDLE_Y = -.042


def objects(seed):
    from scene import BLUE, GOLD, METAL, RED, WHITE, block, box, layout_offsets, vec

    offsets = layout_offsets('store', seed)
    x, y = np.array([-.106, .130]) + np.array([.45, 1.]) * offsets.get('item', 0)
    origin = np.array([.100, -.060]) + offsets.get('target', 0)
    s = block('item', x, y, RED)
    s += f'<body name="target" pos="{vec((*origin, 0))}">'
    w, h = BAY
    s += box((0, 0, FLOOR/2), (w, h, FLOOR/2), WHITE, contact=True)
    for side in (-1, 1):
        s += box((0, side*(h+.005), .038), (w, .005, .038), BLUE, contact=True)
        s += box((side*(w+.005), 0, .038), (.005, h+.010, .038), BLUE, contact=True)
        # Rails extend behind the compartment to support the open door.
        s += box((side*(w+.011), TRAVEL/2, .070),
                 (.005, h+.010+TRAVEL/2, .007), METAL, contact=True)
        s += box((side*(w+.011), TRAVEL+h, .0315), (.005, .010, .0315), BLUE, contact=True)
    s += '<body name="door">'
    s += (f'<joint name="slide" type="slide" axis="0 1 0" range="0 {TRAVEL}" '
          'damping="1" frictionloss=".55" solreflimit=".004 1"/>')
    s += box((0, 0, LID+.005), (w+.013, h+.010, .005), BLUE, 'mass=".145"', True)
    for side in (-1, 1):
        s += box((side*w, 0, LID+.0101), (.002, h+.004, .0001), WHITE)
    s += box((0, HANDLE_Y, .110), (.020, .014, .022), GOLD, 'name="handle" mass=".035"', True)
    return s + '</body></body>'


class Judge:
    """Record placement only after a released cube has settled with the door open."""

    def __init__(self, lab):
        self.opened = self.can_place = self.placed = False
        self.since = None
        self.center = lab.d.body('target').xpos[:2].copy()
        self.half_size = lab.m.geom_size[lab.m.body('item').geomadr[0]].copy()

    def _in_bay(self, lab):
        item = lab.d.body('item')
        # Project all three local half-axes, including yaw, onto the bay axes.
        extent = np.abs(item.xmat.reshape(3, 3)) @ self.half_size
        return (np.all(np.abs(item.xpos[:2]-self.center) + extent[:2] <= BAY + .001)
                and abs(item.xpos[2] - extent[2] - FLOOR) < .002
                and item.xpos[2] + extent[2] < LID)

    @staticmethod
    def _still(lab):
        return np.linalg.norm(lab.d.body('item').cvel) < .06

    @staticmethod
    def _released(lab):
        return lab.d.ctrl[7] > 0 and sum(lab.d.qpos[7:9]) >= .062

    def update(self, lab):
        if self.placed:
            # A later removal must require a fresh placement with the lid open.
            if self._in_bay(lab):
                return
            self.placed = False
            self.since = None
        if lab.d.joint('slide').qpos[0] >= OPEN:
            self.opened = True
            if not self._in_bay(lab):
                self.can_place = True
            elif self.can_place and self._released(lab) and self._still(lab):
                if self.since is None:
                    self.since = lab.d.time
                if lab.d.time - self.since >= .100:
                    self.placed = True
                return
        else:
            self.can_place = False
        self.since = None

    def result(self, lab):
        if not self.opened:
            return False, 'open'
        if not (self.placed and self._in_bay(lab) and self._still(lab)):
            return False, 'place'
        slide = lab.d.joint('slide')
        if abs(slide.qpos[0]) > CLOSED or abs(slide.qvel[0]) >= .010:
            return False, 'close'
        if not self._released(lab):
            return False, 'release'
        return True, 'done'
