"""Rigyd MuJoCo SDK — convert 3D / text / images into MuJoCo (MJCF) assets.

    import rigyd
    rigyd.configure(api_key="rgyd_live_...")          # or set RIGYD_API_KEY

    model = rigyd.load_model(prompt="a wooden chair") # -> mujoco.MjModel
    model = rigyd.load_model(file="chair.glb", target_triangle_count=50_000)
    model = rigyd.load_model(images=["front.png", "right.png", "back.png", "left.png"])

    # lower level
    job = rigyd.convert(prompt="a wooden chair")
    job.wait(on_progress=lambda j: print(j.status, j.progress))
    xml = job.download(fmt="mjcf")                     # path to the .xml
"""

import os
from typing import Callable, List, Optional

from .client import RigydClient
from .errors import RigydError
from .job import Job

__all__ = ["configure", "convert", "generate", "load_model", "account",
           "Job", "RigydError", "RigydClient"]
__version__ = "1.0.0"

_DEFAULT = {"client": None}


def configure(api_key: Optional[str] = None, base_url: Optional[str] = None) -> RigydClient:
    """Set the default client. Falls back to RIGYD_API_KEY / RIGYD_BASE_URL."""
    api_key = api_key or os.environ.get("RIGYD_API_KEY", "")
    base_url = base_url or os.environ.get("RIGYD_BASE_URL", "https://api.rigyd.com/api")
    _DEFAULT["client"] = RigydClient(base_url, api_key)
    return _DEFAULT["client"]


def _client() -> RigydClient:
    if _DEFAULT["client"] is None:
        configure()
    client = _DEFAULT["client"]
    if not client.api_key:
        raise RigydError("No API key. Call rigyd.configure(api_key=...) or set RIGYD_API_KEY.")
    return client


def convert(*, file: Optional[str] = None, prompt: Optional[str] = None,
            images: Optional[List[str]] = None,
            target_triangle_count: Optional[int] = None) -> Job:
    """Start a conversion and return a Job. Provide exactly one input."""
    client = _client()
    given = [name for name, val in
             (("file", file), ("prompt", prompt), ("images", images)) if val]
    if len(given) != 1:
        raise RigydError("Provide exactly one of file=, prompt=, or images=.")
    if file:
        data = client.create_from_file(file, target_triangle_count)
    elif prompt:
        data = client.generate_from_prompt(prompt)
    else:
        if len(images) not in (1, 4):
            raise RigydError("Provide exactly 1 image, or 4 (front, right, back, left).")
        data = client.generate_from_images(images)
    return Job(client, data)


# `generate` reads more naturally for text/image inputs; same call.
generate = convert


def load_model(*, file: Optional[str] = None, prompt: Optional[str] = None,
               images: Optional[List[str]] = None,
               target_triangle_count: Optional[int] = None,
               on_progress: Optional[Callable[[Job], None]] = None,
               dest: Optional[str] = None):
    """Convert, wait, and return a ready ``mujoco.MjModel``."""
    job = convert(file=file, prompt=prompt, images=images,
                  target_triangle_count=target_triangle_count)
    job.wait(on_progress=on_progress)
    return job.load(dest=dest)


def account() -> dict:
    """Signed-in user + credit balance: {user, subscription}."""
    return _client().me()
