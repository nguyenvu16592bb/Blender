# -*- coding: utf-8 -*-
"""
claude_python_bake.py — [v5.4 Claude Python] Template: bake clip thanh keyframe.
Dung bpy.ops.nla.bake (visual keying) de "nung" pose hien tai (ke ca IK/constraint/
driver) thanh keyframe that tren armature, roi (tuy chon) xoa constraint.
Chay headless: blender --background --python claude_python_bake.py -- --blend /duong/scene.blend --arm MixamoRig --start 1 --end 120 --out //baked.blend
Neu khong truyen --blend: bake armature dang chon trong scene hien tai.
"""
import argparse
import sys

import bpy


def parse_args(argv):
    p = argparse.ArgumentParser(description="Bake action thanh keyframe")
    p.add_argument("--blend", default="", help="File .blend mo truoc khi bake")
    p.add_argument("--arm", default="", help="Ten armature (de trong = armature dau tien)")
    p.add_argument("--action", default="", help="Ten action can bake (de trong = action active)")
    p.add_argument("--start", type=int, default=1, help="Frame bat dau")
    p.add_argument("--end", type=int, default=120, help="Frame ket thuc")
    p.add_argument("--step", type=int, default=1, help="Buoc frame khi bake")
    p.add_argument("--clear-constraints", action="store_true", help="Xoa constraint sau khi bake")
    p.add_argument("--out", default="//baked.blend", help="Duong dan luu .blend")
    return p.parse_args(argv)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    if args.blend:
        bpy.ops.wm.open_mainfile(filepath=args.blend)
        print("[bake] mo %s" % args.blend)

    arm = None
    if args.arm:
        arm = bpy.context.scene.objects.get(args.arm)
    if arm is None:
        # Uu tien armature co nhieu xuong Mixamo nhat (tranh nham armature test 2 xuong)
        preferred = {"Hips", "Spine", "LeftArm", "RightArm", "LeftUpLeg", "RightUpLeg"}
        arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
        arm = max(arms, key=lambda o: sum(1 for b in o.data.bones if b.name in preferred)) if arms else None
    if arm is None:
        raise SystemExit("Khong tim thay armature nao trong scene")
    print("[bake] armature: %s (%d xuong)" % (arm.name, len(arm.data.bones)))

    if arm.animation_data is None:
        arm.animation_data_create()
    if args.action:
        act = bpy.data.actions.get(args.action)
        if act is None:
            raise SystemExit("Khong tim thay action: " + args.action)
        arm.animation_data.action = act
    action = arm.animation_data.action
    if action is None:
        raise SystemExit("Armature %s khong co action nao de bake" % arm.name)
    print("[bake] action '%s' frame %d..%d step %d" % (action.name, args.start, args.end, args.step))

    # Chon armature + tat ca xuong de bake
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")

    bpy.ops.nla.bake(
        frame_start=args.start,
        frame_end=args.end,
        step=args.step,
        only_selected=True,
        visual_keying=True,
        clear_constraints=args.clear_constraints,
        clear_parents=False,
        use_current_action=True,
        bake_types={"POSE"},
    )
    baked = arm.animation_data.action
    print("[bake] action sau bake: '%s', fcurves=%d, frame_range=%s" % (
        baked.name if baked else "(khong co)",
        len(baked.fcurves) if baked else 0,
        tuple(baked.frame_range) if baked else None))
    # Dem keyframe that
    n_keys = sum(len(fc.keyframe_points) for fc in baked.fcurves) if baked else 0
    print("[bake] tong keyframe: %d" % n_keys)

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(args.out))
    print("[bake] DONE — luu %s" % args.out)


if __name__ == "__main__":
    main()
