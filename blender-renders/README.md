# Blender render pack

Ten short cinematic shots, built entirely in Python and rendered with Cycles (Blender 5.3).
No downloaded models or textures. A few scenes use the sky photos that ship with Blender.

| Scene | Shot | Blender features |
|---|---|---|
| `corridor` | Lost footage, 1998: a camcorder in an abandoned hospital | volumetrics, flicker-synced animation, VHS damage |
| `rov` | Lost footage, 3,811 m down: that is not a rock wall | light through water, rigged eye, link-loss glitches |
| `blast` | Fuel drums going up | custom combustion solver to OpenVDB, blackbody-style fire, ballistic debris |
| `bauble` | Glass bauble on a snowy fir | subsurface snow, focus pull |
| `neon` | Rainy back street at midnight | animated ripples, emissive neon |
| `rain_window` | Drops sliding down a window | refraction, drops that leave wet trails |
| `ocean` | Atlantic swell at sunset | ocean modifier, foam, camera that rides the swell |
| `dunes` | Footprints across a desert | 3M-point terrain |
| `dew` | Dew on grass at sunrise | translucency, shape-key wind |
| `marbles` | Glass marbles on oak | rigid-body physics, caustics |

## Run it (Linux)

You need [uv](https://docs.astral.sh/uv/). The first run installs Blender 5.3.1 into `.venv`.

```sh
./render.sh stills            # one 1080p frame of each scene: start here
./render.sh draft corridor    # quick low-res video of one scene
./render.sh final             # every scene, 1080p, 24 fps
./render.sh 4k rov blast      # 4K, only the scenes you name
```

Results land in `out/`. Finished frames are skipped, so you can stop and re-run at any time.
After changing a scene, delete its folder in `out/` or the old frames are kept.

**AMD cards** need the HIP runtime (ROCm). Package names: `hip-runtime-amd` on Arch, `rocm-hip` on Fedora;
on Ubuntu use AMD's ROCm installer. Your user must be in the `render` and `video` groups.
Other hardware: `GPU=OPTIX ./render.sh ...`, `GPU=CUDA`, `GPU=ONEAPI` or `GPU=CPU`.

Extra knobs: `RES=2560x1440`, `SPP=400` (samples), `BLAST_RES=256` (fire detail; more RAM and CPU time).

To open a scene in the Blender app: `.venv/bin/python scenes/neon.py --save-blend neon.blend`

`blast` uses its own fire solver (`firesim.py`) because the Mantaflow in Blender 5.3.1's Python build crashes on any gas simulation.
