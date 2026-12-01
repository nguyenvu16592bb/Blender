# -*- coding: utf-8 -*-
"""
claude_python_make_clip.py — [v5.4 Claude Python] Template: tao clip procedural moi.
Tao Action moi tren armature tu mo ta don gian: dang clip (wave/idle/run/attack/bow),
so frame, fps — xoay xuong bang ham sin/cos theo phase, ghi keyframe that.
Chay headless: blender --background --python claude_python_make_clip.py -- --blend /duong/scene.blend --arm MixamoRig --kind wave --frames 60 --fps 30 --out //clip.blend
Neu khong truyen --blend: tao clip tren armature dau tien trong scene hien tai.
"""
import argparse
import math
import sys

import bpy
from mathutils import Euler


KINDS = ["wave", "idle", "run", "attack", "bow", "jump"]

# Ten xuong Mixamo — dung de chon armature "dung" khi scene co nhieu armature
# (vd sau khi import GLB: V54Rig test 2 xuong + Armature that 21 xuong).
PREFERRED_BONES = {
    "Hips", "Spine", "Spine1", "Neck", "Head",
    "LeftArm", "RightArm", "LeftForeArm", "RightForeArm",
    "LeftHand", "RightHand", "LeftUpLeg", "RightUpLeg",
    "LeftLeg", "RightLeg", "LeftFoot", "RightFoot",
}


def pick_armature():
    """Chon armature co nhieu xuong Mixamo nhat; neu khong co thi lay armature dau tien."""
    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    if not arms:
        return None
    return max(arms, key=lambda o: sum(1 for b in o.data.bones if b.name in PREFERRED_BONES))


def parse_args(argv):
    p = argparse.ArgumentParser(description="Tao clip procedural moi")
    p.add_argument("--blend", default="", help="File .blend mo truoc khi tao")
    p.add_argument("--arm", default="", help="Ten armature (de trong = armature dau tien)")
    p.add_argument("--kind", default="wave", choices=KINDS, help="Dang clip")
    p.add_argument("--frames", type=int, default=60, help="Tong so frame")
    p.add_argument("--fps", type=int, default=30, help="FPS cua clip")
    p.add_argument("--name", default="", help="Ten action moi (de trong = <kind>_proc)")
    p.add_argument("--out", default="//clip.blend", help="Duong dan luu .blend")
    return p.parse_args(argv)


def pose_at(kind, t, arm):
    """Dat pose xuong tai thoi diem chuan hoa t (0..1). Tra ve dict ten xuong -> Euler XYZ (radian)."""
    s = math.sin(t * math.pi * 2)
    c = math.cos(t * math.pi * 2)
    pose = {}
    if kind == "wave":
        pose["RightArm"] = (0, 0, math.radians(-140))
        pose["RightForeArm"] = (0, 0, math.radians(-20 + s * 25))
        pose["LeftArm"] = (0, 0, math.radians(15))
        pose["Spine"] = (0, 0, math.radians(s * 5))
    elif kind == "idle":
        pose["Spine"] = (math.radians(s * 2), 0, 0)
        pose["RightArm"] = (0, 0, math.radians(8 + s * 3))
        pose["LeftArm"] = (0, 0, math.radians(-8 - s * 3))
        pose["Head"] = (math.radians(s * 4), 0, 0)
    elif kind == "run":
        pose["LeftArm"] = (math.radians(s * 55), 0, 0)
        pose["RightArm"] = (math.radians(-s * 55), 0, 0)
        pose["LeftUpLeg"] = (math.radians(s * 60), 0, 0)
        pose["RightUpLeg"] = (math.radians(-s * 60), 0, 0)
        pose["LeftLeg"] = (math.radians(max(0, -s) * 70), 0, 0)
        pose["RightLeg"] = (math.radians(max(0, s) * 70), 0, 0)
        pose["Spine"] = (math.radians(8 + s * 4), 0, 0)
    elif kind == "attack":
        a = min(1.0, t * 2.5)  # ra don nhanh nua dau, thu ve nua sau
        swing = math.sin(a * math.pi) if t < 0.6 else math.sin((1 - t) / 0.4 * math.pi * 0.5)
        pose["RightArm"] = (math.radians(-swing * 120), 0, math.radians(-swing * 40))
        pose["RightForeArm"] = (0, 0, math.radians(-swing * 30))
        pose["Spine"] = (0, math.radians(swing * 25), 0)
        pose["LeftArm"] = (0, 0, math.radians(-swing * 30))
    elif kind == "bow":
        bend = math.sin(t * math.pi)
        pose["Spine"] = (math.radians(bend * 45), 0, 0)
        pose["Head"] = (math.radians(bend * 20), 0, 0)
        pose["RightArm"] = (math.radians(bend * 20), 0, 0)
        pose["LeftArm"] = (math.radians(bend * 20), 0, 0)
    elif kind == "jump":
        h = math.sin(t * math.pi)
        pose["LeftUpLeg"] = (math.radians(-h * 70), 0, 0)
        pose["RightUpLeg"] = (math.radians(-h * 70), 0, 0)
        pose["LeftLeg"] = (math.radians(h * 90), 0, 0)
        pose["RightLeg"] = (math.radians(h * 90), 0, 0)
        pose["LeftArm"] = (math.radians(-h * 120), 0, 0)
        pose["RightArm"] = (math.radians(-h * 120), 0, 0)
        pose["Spine"] = (math.radians(h * 10), 0, 0)
    # Chi giu xuong co that tren armature dich
    return {k: v for k, v in pose.items() if k in arm.pose.bones}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    if args.blend:
        bpy.ops.wm.open_mainfile(filepath=args.blend)
        print("[clip] mo %s" % args.blend)

    arm = None
    if args.arm:
        arm = bpy.context.scene.objects.get(args.arm)
    if arm is None:
        arm = pick_armature()
    if arm is None:
        raise SystemExit("Khong tim thay armature nao de tao clip")
    print("[clip] armature: %s (%d xuong)" % (arm.name, len(arm.data.bones)))

    name = args.name or (args.kind + "_proc")
    action = bpy.data.actions.new(name=name)
    action.use_fake_user = True
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = action
    bpy.context.scene.render.fps = args.fps
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = args.frames

    bones = [b for b in arm.pose.bones if b.name in
             ("Hips", "Spine", "Spine1", "Neck", "Head",
              "LeftArm", "RightArm", "LeftForeArm", "RightForeArm",
              "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg")]
    n_keys = 0
    for f in range(1, args.frames + 1):
        t = (f - 1) / max(1, args.frames - 1)
        pose = pose_at(args.kind, t, arm)
        for bname, eul in pose.items():
            pb = arm.pose.bones[bname]
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler(eul, "XYZ")
            pb.keyframe_insert(data_path="rotation_euler", frame=f)
            n_keys += 1
    print("[clip] action '%s': dang=%s, %d frame @ %d fps, %d xuong, %d keyframe" % (
        name, args.kind, args.frames, args.fps, len(pose_at(args.kind, 0.0, arm)), n_keys))

    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(args.out))
    print("[clip] DONE — luu %s" % args.out)


if __name__ == "__main__":
    main()
