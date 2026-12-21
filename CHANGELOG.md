# Changelog

## [1.1.0] - 2026-12-22
- Fix HTTP 405 for text and image inputs. They now use Rigyd's Asset Composer;
  the `Job` follows the generation into its conversion, with the same `wait()`,
  `download()` and `load()`.
- Text and image inputs need `robot_task=` (what the robot will do with the
  asset), and images also need `prompt=`. A missing one is named before anything
  is sent.
- `Job.id` is `None` until the generated asset is being converted;
  `Job.composition_id` identifies it until then. `wait()` allows 50 minutes for
  text and image inputs, 20 for a 3D file.
- Mesh reduction is gone, because the Rigyd API no longer offers it.
  `target_triangle_count` is still accepted by `convert()`, `load_model()` and
  `RigydClient.create_from_file()`, but does nothing. A value other than `None`
  gives a `FutureWarning`. It will be removed in a later release.

## [1.0.1] - 2026-12-10
- Package metadata: the repository link points at github.com/rigyd/rigyd-mujoco.
