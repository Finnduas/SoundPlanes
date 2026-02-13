import bpy
from bpy.types import Panel


class SP_PT_panel(Panel):
    bl_label = "Sound Planes"
    bl_idname = "SP_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Sound Planes"

    def draw(self, context):
        cfg = context.scene.soundplanes
        layout = self.layout

        box = layout.box()
        row = box.row(align=True)
        row.label(text="Sound Sets")
        row.operator("soundplanes.add_set", text="", icon="ADD")

        box.label(
            text="Only sets with 'Process' enabled are analyzed.",
            icon="INFO",
        )

        if not cfg.sets:
            box.label(text="Add a set to begin.", icon="INFO")
            return

        for i, s in enumerate(cfg.sets):
            header = box.row(align=True)
            header.prop(s, "active", text="Process")
            header.prop(
                s,
                "ui_expand",
                text="",
                icon="TRIA_DOWN" if s.ui_expand else "TRIA_RIGHT",
            )
            header.prop(s, "name", text="")
            rm = header.operator("soundplanes.remove_set", text="", icon="X")
            rm.index = i

            if not s.ui_expand:
                continue

            inner = box.box()
            inner.prop(s, "sound_folder")
            inner.prop(s, "velocity_factor")
            inner.prop(s, "speed_multiplier")
            inner.prop(s, "volume_randomness")

            row = inner.row(align=True)
            row.prop(s, "channel_start")
            row.prop(s, "channel_max")

            inner.prop(s, "auto_clear_channels")

            obox = inner.box()
            row = obox.row(align=True)
            row.label(text="Objects")
            op = row.operator(
                "soundplanes.add_selected_objects",
                text="Add Selected",
                icon="ADD",
            )
            op.set_index = i
            op2 = row.operator("soundplanes.clear_objects", text="", icon="X")
            op2.set_index = i

            if s.objects:
                for j, it in enumerate(s.objects):
                    r = obox.row(align=True)
                    r.prop(it, "obj", text="")
                    op = r.operator("soundplanes.remove_object", text="", icon="TRASH")
                    op.set_index = i
                    op.index = j
            else:
                obox.label(text="No objects.", icon="INFO")

            pbox = inner.box()
            row = pbox.row(align=True)
            row.label(text="Planes")
            op = row.operator(
                "soundplanes.add_plane",
                text="Add Plane",
                icon="MESH_PLANE",
            )
            op.set_index = i
            op = row.operator(
                "soundplanes.add_selected_planes",
                text="Add Selected",
                icon="ADD",
            )
            op.set_index = i
            op2 = row.operator("soundplanes.clear_planes", text="", icon="X")
            op2.set_index = i

            if s.planes:
                for j, it in enumerate(s.planes):
                    r = pbox.row(align=True)
                    r.prop(it, "plane", text="")
                    op = r.operator("soundplanes.remove_plane", text="", icon="TRASH")
                    op.set_index = i
                    op.index = j
            else:
                pbox.label(text="No planes.", icon="INFO")

        box = layout.box()
        box.label(text="Global Timing")
        box.prop(cfg, "min_gap")
        row = box.row(align=True)
        row.prop(cfg, "frame_start")
        row.prop(cfg, "frame_end")
        box.label(text="(0 = scene range)", icon="INFO")

        row = layout.row()
        row.scale_y = 1.6
        row.operator("soundplanes.analyze_add_sounds", icon="PLAY_SOUND")


_CLASSES = (SP_PT_panel,)


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)