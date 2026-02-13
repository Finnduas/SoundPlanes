import uuid

import bpy

from . import ops_analyze, ops_items, ops_sets, props, ui

bl_info = {
    "name": "Sound Planes",
    "author": "Finnduas",
    "version": (0, 1, 0),
    "blender": (5, 0, 0),
    "location": "View3D > Sidebar > Sound Planes",
    "description": "Add sound strips in the VSE when objects cross planes",
    "category": "Sequencer",
}


def _ensure_default_set():
    try:
        scene = bpy.context.scene
    except Exception:
        return 0.5

    if scene is None:
        return 0.5

    if not hasattr(scene, "soundplanes"):
        return 0.5

    cfg = scene.soundplanes
    if not cfg.sets:
        s = cfg.sets.add()
        s.name = "Set 1"
        s.active = True
        s.channel_start = 1
        s.channel_max = 16
        s.ui_expand = True
        s.uid = uuid.uuid4().hex

    return None


def register():
    props.register()
    ops_sets.register()
    ops_items.register()
    ops_analyze.register()
    ui.register()

    bpy.app.timers.register(_ensure_default_set, first_interval=0.1)


def unregister():
    try:
        bpy.app.timers.unregister(_ensure_default_set)
    except Exception:
        pass

    ui.unregister()
    ops_analyze.unregister()
    ops_items.unregister()
    ops_sets.unregister()
    props.unregister()