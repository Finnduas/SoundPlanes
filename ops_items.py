import uuid

import bpy
from bpy.props import FloatProperty, IntProperty
from bpy.types import Operator

from .utils import (
    get_set,
    link_object_to_collection,
    move_object_to_collection,
    set_planes_collection,
)


class SP_OT_add_selected_objects(Operator):
    bl_idname = "soundplanes.add_selected_objects"
    bl_label = "Add Selected Objects"
    bl_options = {"REGISTER", "UNDO"}

    set_index: IntProperty()

    def execute(self, context):
        s = get_set(context.scene, int(self.set_index))
        if s is None:
            self.report({"ERROR"}, "Invalid set.")
            return {"CANCELLED"}

        existing = {it.obj for it in s.objects if it.obj}
        added = 0
        for obj in context.selected_objects:
            if obj not in existing:
                s.objects.add().obj = obj
                added += 1

        self.report({"INFO"}, f"Added {added} object(s) to {s.name}")
        return {"FINISHED"}


class SP_OT_clear_objects(Operator):
    bl_idname = "soundplanes.clear_objects"
    bl_label = "Clear Objects"
    bl_options = {"REGISTER", "UNDO"}

    set_index: IntProperty()

    def execute(self, context):
        s = get_set(context.scene, int(self.set_index))
        if s is None:
            return {"CANCELLED"}
        s.objects.clear()
        return {"FINISHED"}


class SP_OT_remove_object(Operator):
    bl_idname = "soundplanes.remove_object"
    bl_label = "Remove Object"
    bl_options = {"REGISTER", "UNDO"}

    set_index: IntProperty()
    index: IntProperty()

    def execute(self, context):
        s = get_set(context.scene, int(self.set_index))
        if s is None:
            return {"CANCELLED"}
        s.objects.remove(int(self.index))
        return {"FINISHED"}


class SP_OT_add_plane(Operator):
    bl_idname = "soundplanes.add_plane"
    bl_label = "Add Trigger Plane"
    bl_options = {"REGISTER", "UNDO"}

    set_index: IntProperty()
    size: FloatProperty(name="Size", default=2.0, min=0.01)

    def execute(self, context):
        s = get_set(context.scene, int(self.set_index))
        if s is None:
            self.report({"ERROR"}, "Invalid set.")
            return {"CANCELLED"}

        if not getattr(s, "uid", ""):
            s.uid = uuid.uuid4().hex

        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass

        loc = context.scene.cursor.location
        bpy.ops.mesh.primitive_plane_add(
            size=self.size,
            enter_editmode=False,
            location=(float(loc.x), float(loc.y), float(loc.z)),
        )
        plane = context.active_object
        if not plane:
            self.report({"ERROR"}, "Could not create plane.")
            return {"CANCELLED"}

        plane.name = f"SoundPlane_{plane.name}"
        plane.display_type = "WIRE"

        # Put created planes into the shared "sound planes" collection.
        planes_coll = set_planes_collection(context.scene, str(s.uid))
        move_object_to_collection(plane, planes_coll)

        s.planes.add().plane = plane
        return {"FINISHED"}


class SP_OT_add_selected_planes(Operator):
    bl_idname = "soundplanes.add_selected_planes"
    bl_label = "Add Selected as Planes"
    bl_options = {"REGISTER", "UNDO"}

    set_index: IntProperty()

    def execute(self, context):
        s = get_set(context.scene, int(self.set_index))
        if s is None:
            self.report({"ERROR"}, "Invalid set.")
            return {"CANCELLED"}

        if not getattr(s, "uid", ""):
            s.uid = uuid.uuid4().hex

        existing = {it.plane for it in s.planes if it.plane}
        added = 0

        # Shared "sound planes" collection (no per-set sub-collections).
        planes_coll = set_planes_collection(context.scene, str(s.uid))

        for obj in context.selected_objects:
            # Only mesh objects behave like finite planes here (bounds + +Z normal).
            if obj.type != "MESH":
                continue
            if obj in existing:
                continue

            s.planes.add().plane = obj
            # For existing objects, we only LINK them to the shared collection,
            # we do not move/unlink them from the user's collections.
            link_object_to_collection(obj, planes_coll)
            added += 1

        self.report({"INFO"}, f"Added {added} plane(s) to {s.name}")
        return {"FINISHED"}


class SP_OT_clear_planes(Operator):
    bl_idname = "soundplanes.clear_planes"
    bl_label = "Clear Planes"
    bl_options = {"REGISTER", "UNDO"}

    set_index: IntProperty()

    def execute(self, context):
        s = get_set(context.scene, int(self.set_index))
        if s is None:
            return {"CANCELLED"}
        s.planes.clear()
        return {"FINISHED"}


class SP_OT_remove_plane(Operator):
    bl_idname = "soundplanes.remove_plane"
    bl_label = "Remove Plane"
    bl_options = {"REGISTER", "UNDO"}

    set_index: IntProperty()
    index: IntProperty()

    def execute(self, context):
        s = get_set(context.scene, int(self.set_index))
        if s is None:
            return {"CANCELLED"}
        s.planes.remove(int(self.index))
        return {"FINISHED"}


_CLASSES = (
    SP_OT_add_selected_objects,
    SP_OT_clear_objects,
    SP_OT_remove_object,
    SP_OT_add_plane,
    SP_OT_add_selected_planes,
    SP_OT_clear_planes,
    SP_OT_remove_plane,
)


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)