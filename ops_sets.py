import uuid

import bpy
from bpy.types import Operator

from .constants import DEFAULT_CHANNEL_BLOCK


class SP_OT_add_set(Operator):
    bl_idname = "soundplanes.add_set"
    bl_label = "Add Sound Set"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        cfg = context.scene.soundplanes
        s = cfg.sets.add()
        s.uid = uuid.uuid4().hex
        s.name = f"Set {len(cfg.sets)}"
        s.ui_expand = True
        s.active = True

        # Auto-assign a channel block after the previous set.
        if len(cfg.sets) > 1:
            prev = cfg.sets[len(cfg.sets) - 2]
            start = int(prev.channel_max) + 1
        else:
            start = 1

        end = min(128, start + DEFAULT_CHANNEL_BLOCK - 1)
        if start > 128:
            start = 128
            end = 128

        s.channel_start = start
        s.channel_max = end
        return {"FINISHED"}


class SP_OT_remove_set(Operator):
    bl_idname = "soundplanes.remove_set"
    bl_label = "Remove Sound Set"
    bl_options = {"REGISTER", "UNDO"}

    index: bpy.props.IntProperty()

    def execute(self, context):
        cfg = context.scene.soundplanes
        i = int(self.index)
        if i < 0 or i >= len(cfg.sets):
            return {"CANCELLED"}
        cfg.sets.remove(i)
        return {"FINISHED"}


_CLASSES = (SP_OT_add_set, SP_OT_remove_set)


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)