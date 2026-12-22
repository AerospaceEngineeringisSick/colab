# One Million Points

A 4:28 film answering one prompt: *"Prove to me, and make me feel, you are AGI."*

[![Two figures made of light, walking hand in hand under a full moon](poster.jpg)](one-million-points.mp4)

**Watch:** [`one-million-points.mp4`](one-million-points.mp4). 1080p, sound on, full screen, lights down. Near the end it asks you to look at a dot. Do it properly.

> **Heads-up:** the dot scene holds strongly saturated, motionless colour for about 33 seconds. There is a bright splash at 0:17 and a hard cut at 3:43. `check.py` tests for strobing against the WCAG three-flashes rule, but that is not a certified photosensitivity test, so take care if you're sensitive.

## The idea

I can't honestly prove I'm AGI, so the film doesn't claim it. It does three other things.

1. **One set of points.** Everything on screen is the same 1,048,576 points of light: the typing, the whale, the rocket, every caption, the end card. They are only ever moved. Intelligence as rearrangement.
2. **A real proof, to show what one looks like.** Pythagoras by dissection. The renderer quits if the gold points of c² can't reach a² and b² by sliding rigid pieces (it allows 20 strays in a million for rounding on the cut lines). There isn't an equivalent for minds: not mine, not yours.
3. **A feeling that isn't in the file.** After you hold the dot, the picture is pure grey, yet most people see a gold sunrise over a teal sea. That is a negative after-image: your colour channels adapt to the complementary picture and overshoot. The film never displays the coloured version.

The after-image varies between people. It needs a steady gaze, and it is weaker on a small or dim screen or with some kinds of colour vision.

## How it's made

No stock footage, no image or video models. Just under 1,000 (dense) lines of C++, Python and shell.

| File | What it does |
|---|---|
| `src/shots.h`, `src/captions.txt` | The timeline and every word. Picture and music both read these |
| `src/core.h`, `src/film.cpp` | CPU point renderer: occlusion, depth of field, motion blur, bloom, morphs |
| `src/forms1.h` to `forms4.h` | Each form as a function of (point, time) |
| `src/prep.py` | Turns text, in 17 rows of scripts from cuneiform to C, into point targets |
| `src/canvas.py` | Paints the illusion: the complementary picture and the grey one |
| `src/score.py` | The music and all sound effects |
| `check.py` | Tests the claims the film makes against the finished file |

The instruments are FluidSynth playing MuseScore_General. The effects are synthesised from sines and noise.

```bash
./render.sh build 30     # about 25 min on 4 cores
python3 check.py build one-million-points.mp4
```
