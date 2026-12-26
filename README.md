# Frame Resume

A tiny Python tool to recover interrupted Blender image-sequence renders.
Cloud render jobs can end half-way through; manually rerendering the entire
sequence wastes compute and time. Frame Resume checks each PNG and renders only
missing or corrupted frame ranges.

## Install locally

Python 3.10+, Blender available on PATH. No Python runtime dependencies.

```sh
python -m pip install .
```

## Verify a sequence

```sh
frame-resume scan ./frames --first 1 --last 480 --width 640 --height 1136
```

Exit code 0 means every expected PNG passed structural/CRC and dimensions
checks; 1 means at least one missing or invalid frame. `--json` emits machine-readable results.

## Start or resume a render

```sh
frame-resume render ./frames --blend scene.blend --first 1 --last 480 \
    --width 640 --height 1136 --threads 8
```

The tool records a SHA-256 manifest of the scene file and render parameters,
uses Blender's background renderer, and writes to temporary PNGs before
atomically replacing each completed frame. Run the same command again after
interruption. Verified frames are skipped. Use `--dry-run` for a preview of the
missing ranges. If you have pre-existing frames, use `--adopt` only after
confirming they match the unchanged scene and settings.

## Boundaries

PNG validates signatures, chunk structure and CRCs, presence of image data and
dimensions—not a full visual quality/pixel decode test. A changed .blend file
or changed output dimensions require a new output directory. External linked
assets are not hashed, and render drivers or Blender versions may still affect
results; keep them stable. One process per directory: concurrent render writers
are not supported. This is an early, independently useful implementation—not a
distributed render farm. No credentials/network services are needed.

## Development and contributions

Run `PYTHONPATH=src python -m unittest discover -s tests -v`.
Report reproducible problems with version, frame range, expected dimensions
and sanitized errors; do not upload proprietary scenes or credentials.
Initial roadmap: CI across platforms, optional full pixel-decode validation,
and checkpoint archive integrity verification. Contributions are welcome.

MIT licensed.
