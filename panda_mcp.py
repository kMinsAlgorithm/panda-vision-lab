"""One private simulation per stdio connection. No filesystem or scene API."""
import atexit
import json
import os
import secrets
from pathlib import Path
from typing import Literal
from cameras import Cameras, DEPTH_FAR, DEPTH_NEAR, HEIGHT, WIDTH
from physics import Lab, LIMITS
from lab_io import publish
from mcp.server.fastmcp import FastMCP, Image
from pydantic import BaseModel, ConfigDict, Field
import numpy as np

View = Literal["main", "top", "front"]
server = FastMCP("panda", log_level="ERROR")
folder = Path(os.environ["PANDA_DISPLAY"]) if os.getenv("PANDA_DISPLAY") else None
sensor = None


def rig():
    global sensor
    if folder and os.getenv("PANDA_CHECK_TOOLS") and not (folder / "enabled").exists():
        raise ValueError("The instrument is not connected yet.")
    if sensor is None:
        seed = int(os.getenv("PANDA_SEED", str(secrets.randbits(31))))
        lab = Lab(os.getenv("PANDA_TASK", "pick"), seed)
        sensor = Cameras(lab)
        atexit.register(sensor.close)
        publish(folder, sensor)
    return sensor


def proprioception(lab):
    state = lab.status()
    # Build a fixed allow-list. Do not serialize status(), scene bodies or task metadata.
    return dict(tcp_mm_yaw_deg=state["pose"], finger_gap_mm=state["gap"],
                gripper_command="close" if state["closed"] else "open",
                joint_deg=np.degrees(lab.d.qpos[:7]).round(2).tolist(),
                sim_seconds=state["seconds"])


@server.tool(structured_output=False)
def get_robot_state() -> dict:
    """Measured joints, fingertip center (TCP) and jaw opening. XYZ mm: right, away, up.
    The table frame has z=0 at the work surface. At yaw 0 the fingers close along X.
    The tool points down. Yaw is positive CCW seen from above. No object state."""
    cam = rig()
    publish(folder, cam, "get_robot_state", False)
    return {**proprioception(cam.lab), "limits_xyz_mm_yaw_deg": LIMITS,
            "max_opening_mm": 80, "motion": "absolute linear TCP interpolation; physics pauses between commands"}


@server.tool(structured_output=False)
def observe(camera: View = "main", channel: Literal["rgb", "depth", "rgbd"] = "rgb",
            ruler: bool = True) -> list:
    """Get the current calibrated pinhole camera image(s) and intrinsics/extrinsics.
    main is oblique, top looks down, front looks along +Y. Optional pixel rulers on margins.
    RGB-D returns RGB then linear grayscale optical depth. read_depth gives precise samples."""
    cam = rig()
    publish(folder, cam, f"observe · {camera} · {channel}", False)
    info = cam.calibration(camera)
    if channel != "rgb":
        info["depth_mm"] = {"white": DEPTH_NEAR, "black": DEPTH_FAR, "clipped": True}
    result = [json.dumps(info)]
    if channel != "depth":
        result.append(Image(data=cam.image(camera, ruler=ruler), format="png"))
    if channel != "rgb":
        result.append(Image(data=cam.image(camera, depth=True, ruler=ruler), format="png"))
    return result


class Pixel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    u: int = Field(ge=0, lt=WIDTH)
    v: int = Field(ge=0, lt=HEIGHT)


@server.tool(structured_output=False)
def read_depth(camera: View, pixels: list[Pixel]) -> dict:
    """Read optical Z in mm at 1–32 chosen RGB pixels {u,v}. Null = out of sensor range.
    Pixel centers start at (0,0) in the upper left. Sampled in the current image."""
    if not 1 <= len(pixels) <= 32:
        raise ValueError("Supply 1–32 pixels.")
    cam = rig()
    publish(folder, cam, f"read_depth · {camera} · {len(pixels)} px", False)
    z = cam.pixels(camera, depth=True)
    def valid(x):
        return round(float(x), 2) if DEPTH_NEAR <= x <= DEPTH_FAR else None
    return {"camera": camera, "depth_mm": [valid(z[p.v, p.u]) for p in pixels]}


def execute(step, event):
    cam = rig()
    try:
        # Sample true intermediate physics frames for the operator only.
        # The MCP result still contains just the final proprioception.
        live = bool(folder and (folder / "live").is_file())
        next_frame = cam.lab.d.time + .16
        for _ in cam.lab.action(step):
            if live and cam.lab.d.time >= next_frame:
                cam.cache.clear()
                publish(folder, cam)
                next_frame = cam.lab.d.time + .16
    except ValueError:
        publish(folder, cam, event + " ×", False)
        return {"rejected": "Out of workspace or joint limits. Motion not applied.",
                **proprioception(cam.lab)}
    cam.cache.clear()
    publish(folder, cam, event)
    return proprioception(cam.lab)


@server.tool(structured_output=False)
def move_to(x_mm: float, y_mm: float, z_mm: float, yaw_deg: float = 0) -> dict:
    """Move the downward-facing fingertip center in a straight line to absolute XYZ and yaw.
    +X right, +Y away, +Z up. At yaw 0 jaws close along X. See get_robot_state for limits.
    Contacts are physical. This does not plan for obstacles or detect task completion."""
    step = [x_mm, y_mm, z_mm, yaw_deg]
    return execute(step, f"move_to · {x_mm:g}, {y_mm:g}, {z_mm:g} mm · {yaw_deg:g}°")


@server.tool(structured_output=False)
def open_gripper() -> dict:
    """Command the fingers to open and return measured robot state."""
    return execute("open", "open_gripper")


@server.tool(structured_output=False)
def close_gripper() -> dict:
    """Command the fingers to close and return measured robot state."""
    return execute("close", "close_gripper")


@server.tool(structured_output=False)
def wait() -> dict:
    """Hold the current command for 0.38 simulation seconds. Return measured state."""
    return execute("wait", "wait")


if __name__ == "__main__":
    server.run(transport="stdio")
