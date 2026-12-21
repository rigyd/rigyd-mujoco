"""A conversion job — poll to completion, download the MJCF, load into MuJoCo."""

import os
import tempfile
import time
from typing import Callable, Optional

from .cache import job_dir, unzip_and_find
from .client import RigydClient
from .errors import RigydError

_TERMINAL = ("completed", "failed")

# A text or image input is first built as a composition, then converted. Its
# progress runs to this share, the conversion's from there to 100.
_GENERATION_SHARE = 45


class Job:
    def __init__(self, client: RigydClient, data: dict, composition: Optional[dict] = None):
        self._client = client
        self._data = data or {}
        self.composition_id: Optional[str] = None
        if composition is not None:
            self.composition_id = composition.get("id")
            self._follow(composition)

    def _follow(self, composition: dict) -> None:
        """Show the composition's state until its conversion exists, then that."""
        job_id = composition.get("conversion_job_id")
        if job_id:
            self._data = {"id": job_id, "status": "queued"}
            return
        workflow = composition.get("workflow") or {}
        status, error = workflow.get("status"), workflow.get("error")
        if status == "cancelled":
            status, error = "failed", error or "Generation cancelled"
        elif status in ("ready", "completed"):
            status, error = "failed", "Generation finished without a conversion"
        self._data = {"status": status, "stage": workflow.get("stage"),
                      "progress": workflow.get("progress"), "error": error}

    # -- state -------------------------------------------------------------
    @property
    def id(self) -> Optional[str]:
        """The conversion's id. ``None`` while a text or image input is still
        being generated; ``composition_id`` identifies it until then."""
        return self._data.get("id")

    @property
    def status(self) -> Optional[str]:
        return self._data.get("status")

    @property
    def progress(self) -> int:
        progress = self._data.get("progress") or 0
        if not self.composition_id:
            return progress
        if not self.id:
            return round(progress * _GENERATION_SHARE / 100)
        return _GENERATION_SHARE + round(progress * (100 - _GENERATION_SHARE) / 100)

    @property
    def stage(self) -> Optional[str]:
        return self._data.get("stage")

    @property
    def error(self) -> Optional[str]:
        return self._data.get("error")

    @property
    def done(self) -> bool:
        return self.status in _TERMINAL

    @property
    def succeeded(self) -> bool:
        return self.status == "completed"

    def __repr__(self) -> str:
        return f"<rigyd.Job {self.id} status={self.status} progress={self.progress}%>"

    # -- lifecycle ---------------------------------------------------------
    def refresh(self) -> "Job":
        if self.id:
            self._data = self._client.get_job(self.id)
        elif self.composition_id:
            self._follow(self._client.get_composition(self.composition_id))
        else:
            raise RigydError(f"Job has no id (response: {self._data})")
        return self

    def wait(self, on_progress: Optional[Callable[["Job"], None]] = None,
             interval: float = 3.0, timeout: Optional[float] = None) -> "Job":
        """Poll until completed/failed. Raises RigydError on failure/timeout.

        ``timeout`` defaults to 20 minutes, and to 50 for a text or image input,
        which is generated first."""
        if timeout is None:
            timeout = 3000.0 if self.composition_id else 1200.0
        elapsed = 0.0
        while elapsed < timeout:
            self.refresh()
            if on_progress:
                on_progress(self)
            if self.done:
                break
            time.sleep(interval)
            elapsed += interval
        if self.status == "failed":
            raise RigydError(self.error or "Conversion failed")
        if not self.succeeded:
            raise RigydError("Timed out waiting for conversion")
        return self

    def download(self, fmt: str = "mjcf", dest: Optional[str] = None) -> str:
        """Download + unzip the result; return the main asset file path
        (the MJCF ``.xml`` for ``fmt='mjcf'``)."""
        if not self.succeeded:
            self.wait()
        dest = dest or job_dir(self.id)
        zip_path = os.path.join(tempfile.gettempdir(), f"rigyd_{self.id}_{fmt}.zip")
        self._client.download_result(self.id, zip_path, fmt)
        return unzip_and_find(zip_path, dest, fmt)

    def load(self, dest: Optional[str] = None):
        """Download the MJCF and return a ``mujoco.MjModel``."""
        import mujoco

        xml_path = self.download("mjcf", dest)
        return mujoco.MjModel.from_xml_path(xml_path)
