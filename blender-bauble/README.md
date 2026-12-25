# Blue-hour bauble

A 5-second macro shot, built entirely in Python and rendered with Cycles in Blender 5.3.
The only outside asset is the dusk sky photo that ships with Blender.

```sh
uv venv -p 3.13 .venv && uv pip install -p .venv/bin/python bpy==5.3.1 scipy scikit-image pillow
.venv/bin/python scene.py --out exr --res 1280x720 --spp 20      # add --gpu HIP (AMD), OPTIX, CUDA or METAL
.venv/bin/python grade.py exr png                                 # bloom, AgX, vignette, grain
ffmpeg -framerate 24 -i png/%04d.png -c:v libx264 -crf 15 -pix_fmt yuv420p bauble.mp4
```

Finished frames are skipped, so an interrupted render resumes. `--save-blend scene.blend` saves the scene for the Blender UI.
