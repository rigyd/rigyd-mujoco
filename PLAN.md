# Track B — `rigyd-mujoco` Python SDK

> Status: planning → execution. New repo/dir: `rigyd-mujoco/` (this folder).
> Goal: a pip-installable helper that converts a model / prompt / images via the Rigyd API and returns a ready-to-simulate `mujoco.MjModel`, removing the manual download/unzip step.

## Why (and why NOT a MuJoCo plugin)
MuJoCo **engine plugins** (C++ `mjp_registerPlugin`, declared via `<extension><plugin>` in MJCF) only implement **actuators / sensors / passive forces / SDF shapes** — they **cannot** import or fetch assets and have **no GUI hook** in the `simulate` viewer. So "plugin" is the wrong vehicle. MuJoCo users consume assets through **Python / MJCF files** (e.g. MuJoCo Menagerie). Rigyd already emits a complete MJCF package (`mjcf/{asset}/{asset}.xml` + per-material visual STL + CoACD collision STL + diffuse textures + inertial/friction/free-joint/ground — `physiq/pipeline/mjcf_exporter.py`). So the right integration is a **thin SDK + asset layout convention**, no native code.

## Integration contract (from `api.rigyd.com`)
Base: `https://api.rigyd.com/api`. Auth: `Authorization: Bearer rgyd_live_…`.
- `POST /conversions` (3D file) / `POST /compositions/generate` (text, or 1 or 4 images; needs `prompt` and `robot_task`)
- `GET /compositions/:id` → poll `workflow` until `conversion_job_id` is there
- `GET /conversions/:id` → poll `status`/`progress`/`stage`
- `GET /conversions/:id/result?format=mjcf` → ZIP: `mjcf/{asset}/{asset}.xml`, `meshes/*.stl`, `textures/*.png`

⚠️ Verify: result URL is presigned vs. Bearer-gated, and exact `output` field names (`custom-controller.ts`).

## Public API
```python
import rigyd

rigyd.configure(api_key="rgyd_live_…")              # or RIGYD_API_KEY env

# blocking convenience: convert + wait + return a loaded model
model = rigyd.load_model(prompt="a wooden chair")   # or file="chair.glb" / images=[...]
#   -> mujoco.MjModel, downloaded+unzipped under a cache dir

# lower level
job   = rigyd.convert(file="chair.glb")
job.wait()                                          # polls until completed/failed (progress callback)
path  = job.download(format="mjcf", dest="assets/") # returns path to {asset}.xml
model = mujoco.MjModel.from_xml_path(path)
```

## Architecture
```
rigyd-mujoco/
  pyproject.toml               # deps: mujoco, httpx; py>=3.10
  rigyd/
    __init__.py                # configure / convert / load_model
    client.py                  # HTTP: create, poll, result download
    job.py                     # Job: status/progress, wait(), download()
    cache.py                   # local asset cache (~/.cache/rigyd or dest dir)
  examples/
    quickstart.py              # prompt -> MjModel -> mujoco.viewer
    menagerie_layout.md        # how to vendor an asset Menagerie-style
  tests/
  README.md
  PLAN.md  (this file)
```
- `client.py`: thin httpx wrapper, Bearer auth, multipart upload, ZIP download.
- `job.py`: poll every ~2s with optional `on_progress` callback; raise on `failed` (surface API error + credit refund note).
- `download()`: unzip MJCF package into a cache/dest dir preserving the `meshes/`+`textures/` relative layout MuJoCo's compiler expects; return the `.xml` path.

## Milestones
- **M0 — Scaffold:** `pyproject.toml`, package skeleton, `configure()`.
- **M1 — Client + Job:** `convert(...)` → `POST`; `Job.wait()` polling with progress; error handling.
- **M2 — Download + load (vertical slice):** `download(format="mjcf")` unzip with correct relative paths; `load_model(...)` returns a `mujoco.MjModel`. **Proof of integration.**
- **M3 — All input flows:** file upload, text, 1–4 images.
- **M4 — Polish + Menagerie:** cache dir, `examples/quickstart.py`, `menagerie_layout.md`; basic tests; `README`.
- **M5 — Publish:** PyPI release (`pip install rigyd-mujoco`).

## Verification
1. `pip install -e .`; `rigyd.configure(api_key=…)`.
2. `model = rigyd.load_model(prompt="a wooden chair")` returns a `MjModel` with no compiler errors.
3. `python -m mujoco.viewer` on the model (or `examples/quickstart.py`): meshes + materials + collisions render; the body falls and settles under gravity.
4. Repeat for `file=` and `images=` flows.

## Out of scope
Engine plugins, resource providers, decoders, viewer UI — none fit this use case. Revisit only if we later ship custom physics behaviors (e.g. a Rigyd sensor), which is a separate effort.
