# Hypacrosaurus and Camptosaurus, ready to print

Two research-based figures with bases. The outlines follow the supplied artwork, and the limb bones match published measurements.

| File in `models/` | Scale | Size |
|---|---|---|
| `hypacrosaurus_1-30.stl` | 1:30 | 286 x 38 x 98 mm |
| `hypacrosaurus_base_1-30.stl` | 1:30 | 117 x 64 x 7 mm |
| `camptosaurus_1-20.stl` (bristle mane, as in the artwork) | 1:20 | 234 x 31 x 70 mm |
| `camptosaurus_scaly_1-20.stl` (no mane, the cautious option) | 1:20 | 234 x 31 x 70 mm |
| `camptosaurus_base_1-20.stl` (fits both) | 1:20 | 61 x 59 x 7 mm |

To show both at the same scale, print the Camptosaurus and its base at **66.7 %**. Its claws get very fine at that size.

## Printing

Units are millimetres and Z is up. All five meshes are watertight. **They have not been test printed or run through a slicer**, so check the preview first.

- **Resin is the better choice.** The scales are only 0.1 to 0.2 mm high. Use 0.03 to 0.05 mm layers.
- Check your build plate. Hypacrosaurus is 286 mm long: tilt it, scale it down, or cut the tail in the slicer.
- Resin supports: tilt the figure 30 to 45 degrees and keep supports on the belly, soles and underside of the tail. Add light ones under the Camptosaurus fingers.
- The figures are solid (146 and 74 cm3). If you hollow them, leave 2 mm walls and add drain holes in the belly. Leave the legs solid.
- Filament: 0.2 mm nozzle, 0.08 mm layers, tree supports. The bodies will look good, but claws and small scales will soften.
- Bases print flat with no supports. The feet drop 1.6 mm into sockets with about 0.2 mm of clearance. If they are tight, sand the soles. Glue them in.
- Weakest parts: Camptosaurus claws (down to about 0.3 mm at the tip) and ankles.

## Pictures in `reference/`

- `*_turnaround.jpg`: painted views from every side, for painting
- `*_details.jpg`: close-ups of the bare print surface
- `*_bone_check.jpg`: published bone lengths against the model
- `*_fossils.jpg`: the original fossil plates
- `size_comparison.jpg`: both animals beside a 1.75 m person

[RESEARCH.md](RESEARCH.md) separates what is known from what is a guess.

## Rebuilding

    pip install numpy scipy numba scikit-image trimesh matplotlib pillow fast-simplification bpy
    cd src
    python build.py hypacrosaurus --voxel 0.2 --tris 980000
    python build.py camptosaurus --voxel 0.16 --tris 980000
    python build.py camptosaurus_scaly --voxel 0.16 --tris 980000
    python refs.py
