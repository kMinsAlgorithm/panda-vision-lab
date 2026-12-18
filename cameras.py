"""Calibrated RGB-D cameras. No semantic masks, geometry queries or object poses."""
import io
import os
from math import radians, tan

# CPU-only offscreen rendering, configured before importing MuJoCo.
os.environ.update(MUJOCO_GL="osmesa", PYOPENGL_PLATFORM="osmesa",
                  LP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
import mujoco as mj
import numpy as np
from PIL import Image, ImageDraw

WIDTH, HEIGHT = 640, 480
VIEWS = ("main", "top", "front")
DEPTH_NEAR, DEPTH_FAR = 300, 2250


def png(pixels, scale=False):
    image = Image.fromarray(pixels)
    if scale:
        # An opt-in sensor ruler, expressed only in image pixels.
        pen = ImageDraw.Draw(image)
        for axis, extent in enumerate(image.size):
            for n in range(40, extent, 40):
                x, y = (n, 0) if axis == 0 else (0, n)
                pen.line((x, y, x + axis * 6, y + (1-axis) * 6), fill="black")
                pen.text((x+1, y+1), str(n), fill="black", stroke_fill="white", stroke_width=1)
    b = io.BytesIO()
    image.save(b, format="PNG", compress_level=2)
    return b.getvalue()


class Cameras:
    def __init__(self, lab):
        self.lab = lab
        self.render = mj.Renderer(lab.m, width=WIDTH, height=HEIGHT)
        self.render.scene.flags[mj.mjtRndFlag.mjRND_SHADOW] = 0
        self.cache = {}

    def close(self):
        self.render.close()

    def calibration(self, view):
        cam = self.lab.d.cam(view)
        model = self.lab.m.cam(view)
        f = HEIGHT / (2 * tan(radians(float(model.fovy[0])) / 2))
        # MuJoCo camera looks along local -Z, +Y up. Optical convention is +Z, +Y down.
        rotation = cam.xmat.reshape(3, 3) @ np.diag([1., -1., -1.])
        return dict(camera=view, size_px=[WIDTH, HEIGHT], fx=round(f, 5), fy=round(f, 5),
                    cx=(WIDTH-1)/2, cy=(HEIGHT-1)/2, origin_mm=(cam.xpos*1000).round(4).tolist(),
                    R_world_from_optical=rotation.round(8).tolist(),
                    convention="Pinhole, top-left pixel center (0,0), u right,v down. "
                    "Optical Z depth d in mm. World mm = origin_mm + R_world_from_optical @ "
                    "[(u-cx)*d/fx,(v-cy)*d/fy,d]. No lens distortion.")

    def pixels(self, view, depth=False):
        if view not in VIEWS:
            raise ValueError("Unknown camera")
        key = (view, depth)
        if key not in self.cache:
            if depth:
                self.render.enable_depth_rendering()
            else:
                self.render.disable_depth_rendering()
            self.render.update_scene(self.lab.d, camera=view)
            values = self.render.render()
            self.cache[key] = values * 1000 if depth else values
        return self.cache[key]

    def image(self, view, depth=False, ruler=False):
        pix = self.pixels(view, depth)
        if depth:
            pix = np.clip(255 * (DEPTH_FAR - pix) / (DEPTH_FAR - DEPTH_NEAR), 0, 255).astype("uint8")
        return png(pix, ruler)
