# hiyoko_n56_proto (Hiyoko N56 Proto)

A duck-shaped **one-wheel** motorbike for FiveM. A yellow rubber-duck body sits on one big wheel; the eyes are the headlights, there is a wide tail light on the tip of the tail, turn indicators on the cheeks, a glass windscreen over the head, twin exhausts and a license plate.

> **Status: prototype (v0.1.0).** The author spawned it in the game and rode it: it renders, can be ridden, the lights and the license plate work. The riding is still being tuned (see "Known issues").

No dependencies: it is a plain vehicle resource (it works with any framework).

## Setup
1. Put the folder in `resources/`, **named `hiyoko_n56_proto`**, and add `ensure hiyoko_n56_proto` to `server.cfg`.
2. Spawn it by its model name `hiyoko_n56_proto` (for example `/car hiyoko_n56_proto` on Qbox as an admin, or `CreateVehicle(`hiyoko_n56_proto`, ...)` from a script). The name shown in the game is **Hiyoko N56 Proto** (maker: N.GORO).
3. **Qbox (optional):** to remove the harmless server warning `No vehicle type found for model` and to let shops / garages know the bike, paste the entry from `install/qbx_core_vehicles.lua` into `qbx_core/shared/vehicles.lua`.

## About the bike
| | |
|---|---|
| Size | about 1.5 m long, 0.75 m wide; one wheel of 0.66 m diameter |
| Seat | one (the rider). Layout `LAYOUT_BIKE_SCOOTER` |
| Color | yellow (color ids 88 / 89); the body can be repainted (primary color) |
| Lights | headlights (the eyes), a wide tail / brake light, four turn indicators, license plate |
| Handling | 180 kg, 6 gears. **Top speed is capped at 150 km/h** by `client.lua` (above that the one-wheel balance becomes unstable) |
| Engine sound | the Western Daemon's (`audioNameHash daemon`) |

### How the "one wheel" works
GTA's bike physics needs a front and a rear wheel. The big visible wheel is the front wheel (`wheel_lf`); the rear wheel (`wheel_lr`) is a physics-only wheel 0.45 m behind it, hidden under the body (its mesh is a few millimeters). So the bike behaves like a normal bike with a very short wheelbase.

### What `client.lua` does
- Sets the in-game names.
- Caps the top speed at 150 km/h (`MAX_KMH`; `0` = no cap).
- Resets the **rear wheel mod** (mod type 24) to stock: a custom rear rim would be drawn at the hidden rear wheel.

## Rebuilding the model (optional)
The built files are already in `stream/`, so this is only for changing the model. The model is made from a base model generated with Meshy (**not included**) through the scripts in `tools/`, in this order:
1. `blender -b -P tools/meshy_stage1.py -- <model.glb> work/meshy/stage1.npz` (orient / scale, visible faces)
2. `python tools/meshy_islands.py work/meshy/stage1.npz work/meshy/island_label_face.npy`
3. `python tools/meshy_stage2.py work/meshy/stage1.npz work/meshy/stage2.npz`
4. `python tools/meshy_segments.py 9 work/meshy/seg_9.npz`
5. `python tools/meshy_parts_v2.py`, `python tools/meshy_split_fivem.py`, `python tools/meshy_colors.py`
6. `python tools/build_all.py` (needs Blender 4.2 + Sollumz 2.9.x, Pillow, numpy / scipy, and a command-line `xml2bin` converter built on CodeWalker.Core, which is not included; set `HIYOKO_N56_PROTO_BLENDER` and `HIYOKO_N56_PROTO_XML2BIN`).

The numbers inside these scripts (cut lines, colors, part positions) were tuned for this particular base model. `tools/render_preview.py` draws preview pictures; `tools/make_release.py` builds the release zip. `dev/diag.lua` + `dev/server.lua` are debug tools (an AI riding test and a ride logger); they are not loaded (add them to `fxmanifest.lua` to use them).

## Known issues
- **High speed:** above about 150 km/h the bike starts to weave and can become uncontrollable, so the speed is capped. Hard turns at high speed can still make it jump.
- The bike rides slightly nose-down.
- The hidden rear wheel still casts the game's small "tire shadow" on the ground behind the wheel.
- Front wheel mods have not been tested (a custom front rim may overlap the bike's own wheel).
- No mod-kit parts (exhaust options were made but are disabled for now).

## License
- **Code, settings, textures, tools: MIT** (see `LICENSE`). Copyright (c) 2026 N.GORO & Claude.
- **3D model: Model created with Meshy – CC BY 4.0 License** (https://creativecommons.org/licenses/by/4.0/). The vehicle model `stream/hiyoko_n56_proto.yft` is derived from a base model generated with Meshy and was modified by N.GORO & Claude; see `NOTICE.md` for the attribution and the list of changes.
