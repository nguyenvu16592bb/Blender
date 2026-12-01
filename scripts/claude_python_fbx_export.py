# -*- coding: utf-8 -*-
"""
claude_python_fbx_export.py — [v5.4 Claude Python] Template: xuat FBX 7300 dung chuan.
Xuat cac object da chon (hoac toan scene) sang FBX 7.4 binary, bake animation,
up-axis Z, forward -Y (chu Blender/Mixamo), scale tuy chon.
Chay headless: blender --background --python claude_python_fbx_export.py -- --blend /duong/scene.blend --out //model.fbx --scale 1.0 --bake
Neu khong truyen --blend: xuat scene hien tai.
"""
import argparse
import sys

import bpy


def parse_args(argv):
    p = argparse.ArgumentParser(description="Xuat FBX 7300 bake_anim")
    p.add_argument("--blend", default="", help="File .blend mo truoc khi xuat")
    p.add_argument("--out", default="//model.fbx", help="Duong dan file FBX xuat ra")
    p.add_argument("--scale", type=float, default=1.0, help="Ti le xuat (1.0 = giu nguyen met)")
    p.add_argument("--bake", action="store_true", help="Bake animation vao FBX")
    p.add_argument("--start", type=int, default=1, help="Frame bat dau khi bake")
    p.add_argument("--end", type=int, default=120, help="Frame ket thuc khi bake")
    p.add_argument("--selected-only", action="store_true", help="Chi xuat object dang chon")
    p.add_argument("--rename-mixamo", action="store_true",
                   help="Doi ten xuong kieu Blender (thigh.L) sang kieu Mixamo (LeftUpLeg) truoc khi xuat")
    return p.parse_args(argv)


RENAME_MAP = {
    "thigh.L": "LeftUpLeg", "shin.L": "LeftLeg", "foot.L": "LeftFoot", "toe.L": "LeftToeBase",
    "thigh.R": "RightUpLeg", "shin.R": "RightLeg", "foot.R": "RightFoot", "toe.R": "RightToeBase",
    "upper_arm.L": "LeftArm", "forearm.L": "LeftForeArm", "hand.L": "LeftHand",
    "upper_arm.R": "RightArm", "forearm.R": "RightForeArm", "hand.R": "RightHand",
    "shoulder.L": "LeftShoulder", "shoulder.R": "RightShoulder",
    "chest": "Spine1", "spine": "Spine", "hips": "Hips", "neck": "Neck", "head": "Head",
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    if args.blend:
        bpy.ops.wm.open_mainfile(filepath=args.blend)
        print("[fbx] mo %s" % args.blend)

    renamed = 0
    if args.rename_mixamo:
        for arm in [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]:
            for b in arm.data.bones:
                if b.name in RENAME_MAP:
                    b.name = RENAME_MAP[b.name]
                    renamed += 1
        print("[fbx] doi ten %d xuong sang kieu Mixamo" % renamed)

    objs = [o for o in bpy.context.scene.objects if o.type in ("MESH", "ARMATURE")]
    n_anim = sum(1 for o in objs if o.animation_data and o.animation_data.action)
    print("[fbx] xuat %d object (%d co action), scale=%.3f, bake=%s" % (
        len(objs), n_anim, args.scale, args.bake))

    out = bpy.path.abspath(args.out)
    bpy.ops.export_scene.fbx(
        filepath=out,
        check_existing=False,
        use_selection=args.selected_only,
        global_scale=args.scale,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        bake_anim=args.bake,
        bake_anim_use_all_bones=args.bake,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=args.bake,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        primary_bone_axis="Y",
        secondary_bone_axis="X",
    )
    import os
    print("[fbx] DONE — %s (%d byte)" % (out, os.path.getsize(out)))


if __name__ == "__main__":
    main()
