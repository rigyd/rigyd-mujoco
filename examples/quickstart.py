#!/usr/bin/env python3
"""Generate a SimReady MuJoCo asset from a prompt and open it in the viewer.

    export RIGYD_API_KEY=rgyd_live_xxx
    pip install rigyd-mujoco          # or: pip install -e .
    python examples/quickstart.py "a wooden dining chair" "push the chair to a table"
"""

import sys

import mujoco
import mujoco.viewer

import rigyd


def main():
    prompt = sys.argv[1] if len(sys.argv) > 1 else "a wooden dining chair"
    robot_task = sys.argv[2] if len(sys.argv) > 2 else "push the chair to a table"
    rigyd.configure()  # reads RIGYD_API_KEY

    print(f"Converting: {prompt!r}")
    model = rigyd.load_model(
        prompt=prompt,
        robot_task=robot_task,
        on_progress=lambda j: print(f"  {j.status} - {j.stage} - {j.progress}%"),
    )
    print(f"Loaded: {model.ngeom} geoms, {model.nbody} bodies")

    data = mujoco.MjData(model)
    mujoco.viewer.launch(model, data)


if __name__ == "__main__":
    main()
