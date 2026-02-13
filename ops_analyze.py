import random
import uuid

import bpy
from bpy.types import Operator
from mathutils import Vector

from .utils import (
    all_strips,
    build_occ,
    clamp01,
    dur_frames,
    pick_channel,
    plane_local_bounds_xy,
    plane_world_normal,
    seq_editor,
    seq_scene,
    sound_files,
    strips,
)


class SP_OT_analyze_add_sounds(Operator):
    """
    Analyze object motion and add sound strips when objects cross trigger planes.

    Processing rules:
    - Each Sound Set has its own independent 'Process' checkbox.
    - ONLY sets with Process = True are analyzed when this operator runs.
    - Multiple sets can be processed at the same time.
    - Sets with Process disabled are ignored by the analyzer, but remain fully
      editable and expandable in the UI.

    Auto-clear (per set):
    - If a set has "Auto-Clear Set Channels" enabled, the operator will remove
      previously generated Sound Planes strips for that set (tagged strips) in
      the set's channel range before adding new strips.

    Volume:
    - The operator measures a per-crossing "raw speed" (frame-to-frame delta
      along the plane normal). The set's Speed Multiplier is applied:
      speed = raw_speed * speed_multiplier
    - Then volume blending is applied via Velocity Factor.
    - Then a per-set random variation is applied via Volume Randomness.

    Crossing rule:
    - A crossing event is detected when an object moves from the plane's +normal
      side to the -normal side, within the finite plane bounds (local XY bounds).
    - If you get no events, try flipping the plane (rotate 180°), which flips
      the normal direction.

    Output:
    - For each crossing event, a random sound file from the set's Sound Folder
      is added to the VSE in an available channel within the set's channel range.
    """

    bl_idname = "soundplanes.analyze_add_sounds"
    bl_label = "Analyze Process Sets & Add Sounds"
    bl_description = (
        "Analyze animation and add random sound strips ONLY for Sound Sets "
        "with 'Process' enabled (multiple sets can be processed)."
    )
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        cfg = context.scene.soundplanes
        anim_scene = context.scene
        s_scene = seq_scene(context)

        f0 = int(cfg.frame_start or anim_scene.frame_start)
        f1 = int(cfg.frame_end or anim_scene.frame_end)
        if f0 >= f1:
            self.report({"ERROR"}, "Start must be less than End.")
            return {"CANCELLED"}

        min_gap = int(cfg.min_gap)

        runnable = []
        for set_index, s in enumerate(cfg.sets):
            if not s.active:
                continue

            if not getattr(s, "uid", ""):
                s.uid = uuid.uuid4().hex

            objs = [it.obj for it in s.objects if it.obj]
            planes = [
                it.plane for it in s.planes if it.plane and it.plane.type == "MESH"
            ]
            files = sound_files(s.sound_folder)

            if not objs or not planes:
                continue

            if not files:
                self.report(
                    {"ERROR"},
                    f"Set '{s.name}': no sound files in "
                    f"{bpy.path.abspath(s.sound_folder)}",
                )
                return {"CANCELLED"}

            ch0, ch1 = int(s.channel_start), int(s.channel_max)
            if ch0 < 1 or ch1 > 128 or ch0 > ch1:
                self.report(
                    {"ERROR"},
                    f"Set '{s.name}': invalid channel range {ch0}-{ch1}.",
                )
                return {"CANCELLED"}

            runnable.append((set_index, s, objs, planes, files))

        if not runnable:
            self.report(
                {"ERROR"},
                "No runnable sets are enabled for processing. Enable 'Process' "
                "on at least one set and ensure it has folder + objects + planes.",
            )
            return {"CANCELLED"}

        ed = seq_editor(s_scene)

        # Optional per-set clearing (before building occupancy).
        removed = 0
        strip_coll = strips(ed)
        for _set_index, s, _objs, _planes, _files in runnable:
            if not bool(getattr(s, "auto_clear_channels", False)):
                continue

            ch0, ch1 = int(s.channel_start), int(s.channel_max)
            uid = str(getattr(s, "uid", ""))

            for st in list(all_strips(ed)):
                try:
                    ch = int(getattr(st, "channel", 0))
                except Exception:
                    continue

                if ch < ch0 or ch > ch1:
                    continue

                tagged = False
                try:
                    tagged = bool(st.get("soundplanes", False)) and (
                        str(st.get("soundplanes_set_uid", "")) == uid
                    )
                except Exception:
                    tagged = False

                # Fallback for older strips: match our prefix and set name.
                if not tagged:
                    try:
                        nm = str(getattr(st, "name", ""))
                        if nm.startswith("SP_") and f"SP_{s.name}_" in nm:
                            tagged = True
                    except Exception:
                        tagged = False

                if not tagged:
                    continue

                try:
                    strip_coll.remove(st)
                    removed += 1
                except Exception:
                    try:
                        if hasattr(ed, "sequences") and ed.sequences is not None:
                            ed.sequences.remove(st)
                            removed += 1
                            continue
                    except Exception:
                        pass
                    try:
                        if hasattr(ed, "strips") and ed.strips is not None:
                            ed.strips.remove(st)
                            removed += 1
                            continue
                    except Exception:
                        pass

        occ = build_occ(ed)

        original = anim_scene.frame_current
        events = []
        try:
            prev_pos: dict[tuple[int, int], Vector] = {}
            last_f: dict[tuple[int, int, int], int] = {}

            for f in range(f0, f1 + 1):
                anim_scene.frame_set(f)
                dg = context.evaluated_depsgraph_get()

                plane_cache: dict[
                    tuple[int, int],
                    tuple[object, Vector, Vector, float, float, float, float],
                ] = {}

                for set_index, _s, _objs, planes, _files in runnable:
                    for plane in planes:
                        pid = plane.as_pointer()
                        key = (set_index, pid)
                        if key in plane_cache:
                            continue

                        pe = plane.evaluated_get(dg)
                        inv = pe.matrix_world.inverted_safe()
                        origin = pe.matrix_world.translation.copy()
                        normal = plane_world_normal(pe)
                        xmin, xmax, ymin, ymax = plane_local_bounds_xy(pe)
                        plane_cache[key] = (
                            inv,
                            origin,
                            normal,
                            xmin,
                            xmax,
                            ymin,
                            ymax,
                        )

                for set_index, _s, objs, planes, _files in runnable:
                    for obj in objs:
                        oid = obj.as_pointer()
                        ok = (set_index, oid)

                        pos = obj.evaluated_get(dg).matrix_world.translation.copy()
                        ppos = prev_pos.get(ok)
                        if ppos is None:
                            prev_pos[ok] = pos
                            continue

                        for plane in planes:
                            pid = plane.as_pointer()
                            inv, origin, normal, xmin, xmax, ymin, ymax = (
                                plane_cache[(set_index, pid)]
                            )

                            d_prev = (ppos - origin).dot(normal)
                            d_curr = (pos - origin).dot(normal)

                            if not (d_curr < 0.0 <= d_prev):
                                continue

                            lk = (set_index, oid, pid)
                            last = last_f.get(lk, -(min_gap + 1))
                            if (f - last) < min_gap:
                                continue

                            denom = d_prev - d_curr
                            t = 0.0 if denom == 0.0 else clamp01(d_prev / denom)
                            ip = ppos + (pos - ppos) * t

                            lp = inv @ ip
                            if not (xmin <= lp.x <= xmax and ymin <= lp.y <= ymax):
                                continue

                            raw_speed = abs(d_curr - d_prev)
                            events.append((f, set_index, obj, plane, raw_speed))
                            last_f[lk] = f

                        prev_pos[ok] = pos
        finally:
            anim_scene.frame_set(original)

        if not events:
            if removed:
                self.report(
                    {"INFO"},
                    f"No crossings found. (Auto-cleared {removed} strip(s).)",
                )
            else:
                self.report(
                    {"INFO"},
                    "No crossings found for processed sets. (Try flipping a plane: "
                    "rotate 180°.)",
                )
            return {"FINISHED"}

        events.sort(key=lambda x: x[0])

        set_map = {i: (s, files) for i, s, _o, _p, files in runnable}

        added = 0
        for fr, set_index, obj, plane, raw_speed in events:
            s, files = set_map[set_index]
            path = random.choice(files)

            dur = dur_frames(path, s_scene)
            a, b = int(fr), int(fr + dur)

            ch0, ch1 = int(s.channel_start), int(s.channel_max)
            ch = pick_channel(occ, a, b, ch0, ch1)
            if ch is None:
                self.report(
                    {"ERROR"},
                    f"Set '{s.name}': no free channel in range {ch0}-{ch1}.",
                )
                return {"CANCELLED"}

            strip = strip_coll.new_sound(
                name=f"SP_{s.name}_{obj.name}_{plane.name}_{fr}",
                filepath=path,
                channel=ch,
                frame_start=fr,
            )

            # Tag strip so it can be auto-cleared safely later.
            try:
                strip["soundplanes"] = True
                strip["soundplanes_set_uid"] = str(getattr(s, "uid", ""))
                strip["soundplanes_set_name"] = str(getattr(s, "name", ""))
            except Exception:
                pass

            base = float(getattr(strip, "volume", 1.0))
            vf = float(s.velocity_factor)
            sm = float(getattr(s, "speed_multiplier", 1.0))
            vr = float(getattr(s, "volume_randomness", 0.0))

            speed = max(0.0, float(raw_speed)) * max(0.0, sm)
            vol = speed * vf + base - (base * vf)

            # Apply per-set randomness (multiplicative).
            if vr > 0.0:
                r = max(0.0, vr)
                lo = max(0.0, 1.0 - r)
                hi = 1.0 + r
                vol *= random.uniform(lo, hi)

            vol = max(0.0, float(vol))

            if hasattr(strip, "volume"):
                strip.volume = vol

            ia = int(getattr(strip, "frame_final_start", a))
            ib = int(getattr(strip, "frame_final_end", b))
            occ.setdefault(ch, []).append((ia, ib))
            occ[ch].sort()
            added += 1

        if removed:
            self.report(
                {"INFO"},
                f"Auto-cleared {removed} strip(s). Added {added} strip(s).",
            )
        else:
            self.report({"INFO"}, f"Added {added} sound strip(s).")

        return {"FINISHED"}


_CLASSES = (SP_OT_analyze_add_sounds,)


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)