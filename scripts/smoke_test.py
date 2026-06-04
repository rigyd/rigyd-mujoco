#!/usr/bin/env python3
"""End-to-end smoke test for rigyd-mujoco — works without installing the package.

Exercises create -> poll -> download MJCF -> (optionally) load into MuJoCo.

    export RIGYD_API_KEY=rgyd_live_xxx
    python scripts/smoke_test.py --prompt "a wooden dining chair"
    python scripts/smoke_test.py --file model.glb --tris 50000
    python scripts/smoke_test.py --images front.png right.png back.png left.png
    # reuse an already-completed job (no credits spent):
    python scripts/smoke_test.py --job <job_id>
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import rigyd  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt")
    ap.add_argument("--file")
    ap.add_argument("--images", nargs="+")
    ap.add_argument("--tris", type=int, default=None)
    ap.add_argument("--job", help="reuse an existing completed job id")
    args = ap.parse_args()

    if not os.environ.get("RIGYD_API_KEY"):
        print("Set RIGYD_API_KEY first.")
        return 2
    rigyd.configure()

    try:
        if args.job:
            job = rigyd.Job(rigyd._client(), {"id": args.job})
        elif args.prompt:
            job = rigyd.convert(prompt=args.prompt)
        elif args.file:
            job = rigyd.convert(file=args.file, target_triangle_count=args.tris)
        elif args.images:
            job = rigyd.convert(images=args.images)
        else:
            print("Pass --prompt, --file, --images, or --job.")
            return 2

        job.wait(on_progress=lambda j: print(f"  {j.status} - {j.stage} - {j.progress}%"))
        xml = job.download(fmt="mjcf")
        print(f"MJCF ready: {xml}")

        try:
            import mujoco

            model = mujoco.MjModel.from_xml_path(xml)
            print(f"Loaded MjModel: {model.ngeom} geoms, {model.nbody} bodies, "
                  f"{model.nmesh} meshes")
        except ImportError:
            print("(install `mujoco` to load the model: pip install mujoco)")
        return 0
    except rigyd.RigydError as exc:
        print(f"API error (status={exc.status}): {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
