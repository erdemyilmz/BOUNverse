"""Writes CHARACTER_ANIMATIONS_25A.md from the published manifest."""
import json, pathlib
R = pathlib.Path(__file__).resolve().parents[2]; M = json.load(open(R / "frontend/public/campus/production/characters/v25/manifest.json", encoding="utf-8")); o = []
o.append(f"""# Step 25A: animation contract

Status: {M['status']}. Generated from `manifest.json` ({M['generated']}); the manifest wins if the two ever differ.

All clips are 30 fps, in place, with full-body keys on all {M['skeleton']['bone_count']} joints. `Root` stays still. Only `pelvis` has translation.

## Locomotion

| Clip | Duration (s) | Authored speed (m/s) | Stride (m) | Use between (m/s) | Left foot contact (s) | Right foot contact (s) |
|---|---|---|---|---|---|---|""")
ct = lambda c, s: ", ".join(f"{a:.2f}–{b:.2f}" for a, b in c["foot_contacts_s"][s]) or "none"
for c in M["clips"]:
    if "authored_speed_mps" in c: o.append(f"| `{c['name']}` | {c['duration_s']:.2f} | {c['authored_speed_mps']:.2f} | {c['stride_length_m']:.2f} | {c['recommended_speed_range_mps'][0]}–{c['recommended_speed_range_mps'][1]} | {ct(c,'left')} | {ct(c,'right')} |")
o.append("""
A contact that ends at the clip's end continues at time 0. One loop is one full stride (two steps). Time 0 is the left foot strike in every gait.

## Stationary, turns and jump

| Clip | Duration (s) | Loop | Notes |
|---|---|---|---|""")
note = {"idle": "Breathing and small sway. Default state.", "idle_shift": "Weight shift. Starts and ends in the idle pose; play once every 10–25 s.", "look_around": "Looks left, then right. Starts and ends in the idle pose.", "jump_rise": "Hold the last frame if the rise lasts longer.", "fall_loop": "While airborne.", "land": "Ends in the idle pose."}
for c in M["clips"]:
    if "authored_speed_mps" not in c: o.append(f"| `{c['name']}` | {c['duration_s']:.2f} | {'yes' if c['loop'] else 'no'} | " + (f"Yaw {c['yaw_degrees']:+d}°, removed from the clip; apply `yaw_curve_deg_30fps`." if "yaw_degrees" in c else f"Anticipation. Feet leave the ground at {c['takeoff_time_s']:.2f} s." if "takeoff_time_s" in c else note[c["name"]]) + " |")
o.append("""
## Blending

| Into | Fade (s) |
|---|---|""")
for c in M["clips"]: o.append(f"| `{c['name']}` | {c['fade_in_s']} |")
o.append("""
- Gait to gait: synchronise the phase (`time / duration`), then cross-fade. Never cross-fade two gaits at different phases.
- Set `LoopOnce` and `clampWhenFinished = true` on `jump_start`, `jump_rise`, `land` and every `turn_*`.
- Every stationary clip starts and ends in the first frame of `idle`, so any of them can be chained. `jump_rise` and `fall_loop` are the exceptions.
- Foot contacts can drive footstep sounds: fire at the start of each contact.

## Foot sliding

Feet were locked to the moving ground with leg IK. Remaining ball-of-foot slide at the authored speed, measured on the 30 fps keys:
""")
for c in M["clips"]:
    if "residual_slide_mps" in c: o.append(f"- `{c['name']}`: left {c['residual_slide_mps']['left']*100:.2f} cm/s, right {c['residual_slide_mps']['right']*100:.2f} cm/s")
o.append("""
Sliding returns when playback speed and ground speed disagree, so apply the `timeScale` rule from the handoff.

## Known limits

- Sprint is a real 4.2 m/s capture played 1.2× faster. There is no 7 m/s athletic sprint.
- Strafes and the backward walk are walking-speed clips. Do not stretch them above the listed range.
- `fall_loop` is a captured airborne pose with authored sway, and the head motion in `look_around` is authored. All other body motion is captured.
- Fingers are authored (the captures have no finger data).
- Stairs, sitting and phone clips are not included.

## Sources

| Clip | Source |
|---|---|""")
for c in M["clips"]: o.append(f"| `{c['name']}` | {c['source']} |")
(R / "CHARACTER_ANIMATIONS_25A.md").write_text("\n".join(o) + "\n", encoding="utf-8")
