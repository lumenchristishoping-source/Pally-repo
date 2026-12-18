# Blender stage curtain (18 Dec 2026)

Goal: a photoreal Blender-rendered stage-curtain opening used by docs/curtain-blender.html, matching the Curtains.js demo composition (docs/curtain.html): dark stage, two cream/ivory velvet panels each 0.54 of the frame width, centre seam, pelmet overlay, 2.4 s cubic in-out open and reverse.

## Build (headless Blender 4.2.23 on the Colab T4 runtime pally-blender)

- Two panels, each a 64x56 quad grid spanning 4.32 m wide (0.54 of an 8 m frame) from z=-2.2 to z=4.61, with 4.5 cosine pleats per panel (amplitude ~0.125-0.175 m, reduced near the seam), one panel at y=+0.08 behind and the other at y=-0.08 in front so they overlap at the centre line.
- Cloth modifier: top row pinned (vertex group PIN), quality 9, mass 0.5, air damping 6, tension/compression 25, shear 8, bending 1.0; baked for the closed settle only (frames 1..F_CLOSED+2), then the evaluated mesh at F_CLOSED is frozen via meshes.new_from_object, the modifiers are dropped and the drape becomes a static mesh.
- Open animation: object-level X scale 1 -> 0.42 and X translation 0 -> 4.35 m (staggered 0/2 frames, 56-58 frames at 25 fps), cubic ease in-out; baked frames f0000 (closed) .. f0060 (open), 61 frames.
- Shading: procedural ivory velvet (Principled, sheen weight 1.0, roughness 0.62, roughness sheen 0.36, warm sheen tint, noise nap colour variation, fine weave bump), dark radial-gradient emission backdrop, four stage lights (warm left key spot 2100 W, warm right spot 800 W, top rake 520 W, cool fill 110 W, warm foot 35 W).
- Camera: 50 mm, 36 mm sensor, (0.35, -11.1, 2.45) looking at (0, 0, 2.25); 1280x720 at 100%.
- Render: Cycles, CUDA (T4), 64 samples, adaptive 0.02, OpenImageDenoise, AgX High Contrast, exposure -0.45, persistent data.
- Phone stills: same camera with 88.9 mm lens at 720x1560 (same vertical FOV, exact centre crop of the wide frame), frames 0, 30, 60.

## Files
- build.py: the whole pipeline; run with blender -b -P build.py, mode chosen by env CURTAIN_MODE=preview|render (or probe).
- runner.py, sheet.py: box-side helpers (Colab MCP driver; contact sheet via paste.rs).
- verify.mjs: headless Chrome check (puppeteer-core, cached Chrome, SwiftShader) at 1280x720 and 390x844.
- curtain.blend: saved scene after freezing (1.7 MB, no cloth cache needed).
- frames/: full 1280x720 PNG sequence f0000..f0060 (61 frames).
- phone/: 720x1560 stills phone_f000/030/060.png.
- web/: web JPEGs and zips.
- verify/: headless Chrome screenshots.

## Page
- docs/curtain-blender.html in Pally-repo plays docs/curtain-frames/f000..f060.jpg on a canvas (cover fit), preloads all 61, closed frame shown first, tap opens over 2.4 s with the same cubic in-out and fades in the stage text, tap again reverses. Pelmet, text and hint match docs/curtain.html, which is left untouched.

## Render record (18 Dec 2026, T4 runtime pally-blender)
- Cloth bake (pre-roll 38 frames): 6-8 s.
- Wide sequence: 61 frames at 1280x720, Cycles CUDA, 64 samples + OIDN: 1235.3 s total, about 20.3 s per frame (first frame 21 s, steady 19.7-21.6 s).
- Phone stills: 3 frames at 720x1560, 64 samples: 27.6 s, 23.7 s, 25.3 s (76.6 s total).
- Whole render process (build + bake + 61 wide + 3 phone): 1312.0 s (21.9 min).
- Frame counts/sizes: 61 PNG frames, about 636 KB each (30 MB uncompressed, 33 MB zip); web JPEGs 1280x720 q80, 61 files, 1.47 MB total (about 24 KB each); phone stills 720x1560 PNG ~650 KB each, phone JPEGs ~27 KB each.
- .blend: 1.7 MB (cloth frozen before animation, so no cache is needed).
- Headless Chrome check (verify.mjs): 1280x720 and 390x844, all 61 frames loaded, mid at frame 30 after 1.2 s, open at frame 60 after 2.4 s, stage text opacity 1, second tap returns to frame 0, no console/page errors.
