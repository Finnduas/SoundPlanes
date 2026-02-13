import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import PropertyGroup

from .constants import DEFAULT_CHANNEL_BLOCK


class SP_ObjectItem(PropertyGroup):
    obj: PointerProperty(name="Object", type=bpy.types.Object)


class SP_PlaneItem(PropertyGroup):
    plane: PointerProperty(
        name="Trigger Plane",
        description=(
            "Finite area comes from the object's local bounds (scale is "
            "respected). Plane normal is local +Z."
        ),
        type=bpy.types.Object,
    )


class SP_SoundSet(PropertyGroup):
    uid: StringProperty(
        name="UID",
        default="",
        options={"HIDDEN"},
        description="Internal identifier used to tag generated strips",
    )

    name: StringProperty(name="Name", default="Set")

    active: BoolProperty(
        name="Process",
        description=(
            "If enabled, this set will be processed by 'Analyze & Add Sounds'. "
            "Multiple sets can be processed at the same time.\n"
            "If disabled, this set is ignored by the analyzer but remains fully "
            "editable in the UI."
        ),
        default=True,
    )

    auto_clear_channels: BoolProperty(
        name="Auto-Clear Set Channels",
        description=(
            "When running 'Analyze & Add Sounds', automatically remove previously "
            "generated Sound Planes strips for THIS set (tagged strips) in this "
            "set's channel range before adding new ones."
        ),
        default=False,
    )

    ui_expand: BoolProperty(
        name="Expand",
        description="Expand/collapse this set in the UI (independent of Process)",
        default=True,
    )

    sound_folder: StringProperty(
        name="Sound Folder",
        subtype="DIR_PATH",
        default="",
    )

    velocity_factor: FloatProperty(
        name="Velocity Factor",
        description=(
            "Volume blend uses:\n"
            "vol = max(0, speed) * vf + base - (base * vf)\n"
            "(vf=0 keeps base, vf=1 uses speed as volume)"
        ),
        default=0.0,
        min=0.0,
        soft_max=1.0,
    )

    speed_multiplier: FloatProperty(
        name="Speed Multiplier",
        description=(
            "Multiplier applied to the measured crossing speed used for volume. "
            "Final speed = raw_speed * speed_multiplier."
        ),
        default=1.0,
        min=0.0,
        soft_max=10.0,
    )

    volume_randomness: FloatProperty(
        name="Volume Randomness",
        description=(
            "Adds per-strip random variation to the computed volume when a sound "
            "is placed.\n"
            "Applied as a multiplier: volume *= uniform(1-r, 1+r)\n"
            "0 = no randomness."
        ),
        default=0.0,
        min=0.0,
        soft_max=1.0,
    )

    channel_start: IntProperty(
        name="Channel Start",
        description="Lowest VSE channel this set may use",
        default=1,
        min=1,
        max=128,
    )
    channel_max: IntProperty(
        name="Channel Max",
        description="Highest VSE channel this set may use",
        default=DEFAULT_CHANNEL_BLOCK,
        min=1,
        max=128,
    )

    objects: CollectionProperty(type=SP_ObjectItem)
    planes: CollectionProperty(type=SP_PlaneItem)


class SP_Settings(PropertyGroup):
    sets: CollectionProperty(type=SP_SoundSet)

    frame_start: IntProperty(name="Start", default=0)
    frame_end: IntProperty(name="End", default=0)
    min_gap: IntProperty(name="Min Gap (frames)", default=5, min=1)


_CLASSES = (
    SP_ObjectItem,
    SP_PlaneItem,
    SP_SoundSet,
    SP_Settings,
)


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.soundplanes = PointerProperty(type=SP_Settings)


def unregister():
    if hasattr(bpy.types.Scene, "soundplanes"):
        del bpy.types.Scene.soundplanes
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)