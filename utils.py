import bisect
import math
import os
from pathlib import Path

import bpy
from mathutils import Vector

from .constants import SOUND_EXTS

_DUR_CACHE: dict[str, int] = {}

# Single shared collection name for all Sound Planes trigger planes.
_SOUND_PLANES_COLLECTION_NAME = "sound planes"


def seq_scene(context: bpy.types.Context) -> bpy.types.Scene:
    return getattr(context, "sequencer_scene", None) or context.scene


def seq_editor(scene: bpy.types.Scene) -> bpy.types.SequenceEditor:
    if not scene.sequence_editor:
        scene.sequence_editor_create()
    return scene.sequence_editor


def strips(seq_ed: bpy.types.SequenceEditor):
    coll = getattr(seq_ed, "strips", None)
    if coll is not None:
        return coll

    coll = getattr(seq_ed, "sequences", None)
    if coll is not None:
        return coll

    raise AttributeError(
        "No VSE strip collection found (expected `SequenceEditor.strips` "
        "or `SequenceEditor.sequences`)."
    )


def all_strips(seq_ed: bpy.types.SequenceEditor):
    # Prefer *_all if available.
    coll = getattr(seq_ed, "strips_all", None)
    if coll is not None:
        return coll

    coll = getattr(seq_ed, "sequences_all", None)
    if coll is not None:
        return coll

    return strips(seq_ed)


def fps(scene: bpy.types.Scene) -> float:
    f = float(scene.render.fps)
    base = float(scene.render.fps_base) if scene.render.fps_base else 1.0
    return f / (base or 1.0)


def sound_files(folder: str) -> list[str]:
    folder = bpy.path.abspath(folder) if folder else ""
    if not folder or not os.path.isdir(folder):
        return []
    return [
        os.path.join(folder, name)
        for name in sorted(os.listdir(folder))
        if Path(name).suffix.lower() in SOUND_EXTS
    ]


def dur_frames(path: str, scene_for_fps: bpy.types.Scene) -> int:
    if path in _DUR_CACHE:
        return _DUR_CACHE[path]

    length_sec = 0.0
    try:
        snd = bpy.data.sounds.load(path, check_existing=True)
        if snd and snd.factory:
            length_sec = float(snd.factory.length)
    except Exception:
        length_sec = 0.0

    if not math.isfinite(length_sec) or length_sec <= 0.0:
        length_sec = 1.0

    frames = max(1, int(math.ceil(length_sec * fps(scene_for_fps))))
    _DUR_CACHE[path] = frames
    return frames


def clamp01(x: float) -> float:
    if x < 0.0:
        return 0.0
    if x > 1.0:
        return 1.0
    return x


def plane_local_bounds_xy(
    plane_eval: bpy.types.Object,
) -> tuple[float, float, float, float]:
    bb = plane_eval.bound_box
    xs = [v[0] for v in bb]
    ys = [v[1] for v in bb]
    return min(xs), max(xs), min(ys), max(ys)


def plane_world_normal(plane_eval: bpy.types.Object) -> Vector:
    m3 = plane_eval.matrix_world.to_3x3()
    local_n = Vector((0.0, 0.0, 1.0))
    try:
        n = (m3.inverted().transposed() @ local_n).normalized()
    except Exception:
        n = (m3 @ local_n).normalized()
    return n


# Occupancy intervals are (start, end) in frames, end-exclusive.


def fits(intervals: list[tuple[int, int]], a: int, b: int) -> bool:
    i = bisect.bisect_right(intervals, (a, 10**18))
    if i and intervals[i - 1][1] > a:
        return False
    if i < len(intervals) and intervals[i][0] < b:
        return False
    return True


def occupy(intervals: list[tuple[int, int]], a: int, b: int) -> None:
    bisect.insort(intervals, (a, b))


def build_occ(seq_ed: bpy.types.SequenceEditor) -> dict[int, list[tuple[int, int]]]:
    occ: dict[int, list[tuple[int, int]]] = {}
    for s in all_strips(seq_ed):
        occ.setdefault(int(s.channel), []).append(
            (int(s.frame_final_start), int(s.frame_final_end))
        )
    for ch in occ:
        occ[ch].sort()
    return occ


def pick_channel(
    occ: dict[int, list[tuple[int, int]]],
    a: int,
    b: int,
    ch0: int,
    ch1: int,
) -> int | None:
    for ch in range(ch0, ch1 + 1):
        intervals = occ.setdefault(ch, [])
        if fits(intervals, a, b):
            return ch
    return None


def get_set(scene: bpy.types.Scene, set_index: int):
    cfg = scene.soundplanes
    if set_index < 0 or set_index >= len(cfg.sets):
        return None
    return cfg.sets[set_index]


# ----------------------------
# Collections (plane organizing)
# ----------------------------


def ensure_collection(
    scene: bpy.types.Scene,
    name: str,
    parent: bpy.types.Collection | None = None,
) -> bpy.types.Collection:
    """
    Ensure a Blender Collection with `name` exists and is linked under `parent`.

    If `parent` is None, the scene master collection is used.
    """
    parent_coll = parent or scene.collection

    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)

    try:
        # bpy_prop_collection membership is name-based.
        if coll.name not in parent_coll.children:
            parent_coll.children.link(coll)
    except Exception:
        # Linking can fail in some edge cases (already linked differently, etc).
        pass

    return coll


def sound_planes_collection(scene: bpy.types.Scene) -> bpy.types.Collection:
    """
    Shared collection for ALL trigger planes created/managed by the addon.

    Requested behavior: no per-set sub-collections; everything goes into a single
    collection called "sound planes".
    """
    return ensure_collection(scene, _SOUND_PLANES_COLLECTION_NAME)


def set_planes_collection(scene: bpy.types.Scene, set_uid: str) -> bpy.types.Collection:
    """
    Backwards-compatible helper used by operators.

    Previous versions created per-set sub-collections; now we always return the
    single shared "sound planes" collection (set_uid is ignored).
    """
    _ = set_uid
    return sound_planes_collection(scene)


def link_object_to_collection(obj: bpy.types.Object, coll: bpy.types.Collection) -> None:
    try:
        if obj.name not in coll.objects:
            coll.objects.link(obj)
    except Exception:
        pass


def move_object_to_collection(obj: bpy.types.Object, coll: bpy.types.Collection) -> None:
    """
    Ensure the object is linked to `coll` and unlinked from other collections.
    Useful for newly created planes so they end up in the dedicated collection.
    """
    link_object_to_collection(obj, coll)

    try:
        for c in list(getattr(obj, "users_collection", [])):
            if c == coll:
                continue
            try:
                c.objects.unlink(obj)
            except Exception:
                pass
    except Exception:
        pass