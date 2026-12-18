"""One-way instructor display. The student tools never read these files."""
import json
import time
from pathlib import Path
from uuid import uuid4
from cameras import VIEWS


def atomic(path: Path, data: bytes):
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def publish(folder, cameras, event=None, refresh=True):
    if not folder:
        return
    if event:
        with (folder / "events").open("a", encoding="utf-8") as file:
            file.write(event + "\n")
    if refresh:
        lab = cameras.lab
        for view in VIEWS:
            atomic(folder / (view + ".png"), cameras.image(view))
        status = lab.status()
        summary = {k: status[k] for k in ("pose", "gap", "success", "reason")}
        summary.update(revision=uuid4().hex, captured=time.time())
        atomic(folder / "state.json", json.dumps(summary).encode())


def preview(folder, task, seed):
    from cameras import Cameras
    from physics import Lab
    cam = Cameras(Lab(task, seed))
    try:
        publish(folder, cam)
    finally:
        cam.close()
