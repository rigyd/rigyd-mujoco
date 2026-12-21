# rigyd-mujoco

Python SDK for [Rigyd](https://rigyd.com) that converts any **3D model, text
prompt, or image** into a physics-enabled **MuJoCo (MJCF)** asset and loads it
straight into MuJoCo as a `mujoco.MjModel`.

> Rigyd emits a complete MJCF package — `.xml` + per-material visual STLs + CoACD
> collision hulls + textures, with inertials, friction, a free joint and a ground
> plane — so this SDK is a thin API client + loader, not a converter.
>
> Note: MuJoCo has no asset-import *plugin* hook (engine plugins only add
> actuators/sensors/forces/SDF), so the idiomatic integration is this SDK, not a
> compiled plugin.

## Install

```bash
pip install rigyd-mujoco        # or, from a clone:  pip install -e .
export RIGYD_API_KEY=rgyd_live_xxx
```

## Use

```python
import rigyd
rigyd.configure()                                  # reads RIGYD_API_KEY

# one call: convert + wait + return a loaded model
model = rigyd.load_model(file="chair.glb")                   # 3D file
model = rigyd.load_model(prompt="a wooden dining chair",     # text
                         robot_task="push the chair to a table")
model = rigyd.load_model(images=["front.png"],               # images
                         prompt="a wooden dining chair",
                         robot_task="push the chair to a table")

# lower level
job = rigyd.convert(prompt="a wooden dining chair", robot_task="push the chair to a table")
job.wait(on_progress=lambda j: print(j.status, j.stage, j.progress))
xml = job.download(fmt="mjcf")                     # path to the .xml package
model = rigyd.load_model(...) ; print(rigyd.account())   # user + credit balance
```

Run it:

```bash
python examples/quickstart.py "a wooden dining chair" "push the chair to a table"   # opens the MuJoCo viewer
```

| Flow | Input |
|------|-------|
| Text → SimReady | `prompt=` and `robot_task=` |
| Image → SimReady | `images=` (1 or 4: front, right, back, left), `prompt=` and `robot_task=` |
| 3D file → SimReady | `file=` (`.glb/.gltf/.fbx/.obj/.stl/.ply/.usd*`) |

`robot_task` says what the robot will do with the asset; it guides proportions and
moving parts. Text and image inputs are generated first and then
converted, so they take longer and cost more than a 3D file. Current prices:
`rigyd.configure().pricing()`.

## How it works

Submits to `api.rigyd.com`, follows a text or image input through its generation,
polls the conversion to completion, downloads the
`format=mjcf` result ZIP, extracts it (preserving the `meshes/` + `textures/`
layout MuJoCo expects), and returns `mujoco.MjModel.from_xml_path(...)`.

## Layout

```
rigyd/
  __init__.py   # configure / convert / generate / load_model / account
  client.py     # stdlib urllib client for the Rigyd API
  job.py        # Job: status, wait(), download(), load()
  cache.py      # result-ZIP extraction + local cache
  errors.py     # RigydError
examples/quickstart.py
scripts/smoke_test.py
```

## License

MIT — see [LICENSE](./LICENSE).
