# -*- coding: utf-8 -*-
"""
claude_python_fix_joints.py — [v5.4 Claude Python] Template: sua bien dang khop.
Do goc xoay cua khuyu/co tay/goi/co chan tren action hien tai, roi sua bang cach:
- doi rotation sang Euler XYZ, GIU LAI chi truc ban le (local X) va dat Y/Z ve 0
  (khop ban le chi gap theo 1 truc; xoay lech truc khac la bien dang),
- clamp goc ban le ve gioi han sinh ly (khuyu 0..145 do, goi 0..150 do,
  co tay -70..70 do, co chan -50..45 do),
- ghi keyframe moi + in bang do truoc/sau de kiem tra.
Chay headless: blender --background --python claude_python_fix_joints.py -- --blend /duong/scene.blend --arm MixamoRig --out //fixed.blend
Neu khong truyen --blend: sua action active trong scene hien tai.
Ghi chu: day la sua dang heuristic theo truc ban le — khong thay the retarget dung
huong nghi (xem scripts/fix_elbow_knee.py de sua goc).
"""
import argparse
import math
import sys

import bpy
from mathutils import Euler


# ten xuong -> (gioi han duoi do, gioi han tren do)
LIMITS = {
    "LeftForeArm": (-5.0, 145.0), "RightForeArm": (-5.0, 145.0),
    "LeftLeg": (0.0, 150.0), "RightLeg": (0.0, 150.0),
    "LeftHand": (-70.0, 70.0), "RightHand": (-70.0, 70.0),
    "LeftFoot": (-50.0, 45.0), "RightFoot": (-50.0, 45.0),
    "forearm.L": (-5.0, 145.0), "forearm.R": (-5.0, 145.0),
    "shin.L": (0.0, 150.0), "shin.R": (0.0, 150.0),
    "hand.L": (-70.0, 70.0), "hand.R": (-70.0, 70.0),
    "foot.L": (-50.0, 45.0), "foot.R": (-50.0, 45.0),
}


def parse_args(argv):
    p = argparse.ArgumentParser(description="Sua bien dang khop ban le")
    p.add_argument("--blend", default="", help="File .blend mo truoc khi sua")
    p.add_argument("--arm", default="", help="Ten armature (de trong = armature dau tien)")
    p.add_argument("--action", default="", help="Ten action can sua (de trong = action active)")
    p.add_argument("--out", default="//fixed.blend", help="Duong dan luu .blend")
    return p.parse_args(argv)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    if args.blend:
        bpy.ops.wm.open_mainfile(filepath=args.blend)
        print("[fix] mo %s" % args.blend)

    arm = None
    if args.arm:
        arm = bpy.context.scene.objects.get(args.arm)
    if arm is None:
        # Uu tien armature co nhieu xuong Mixamo nhat (tranh nham armature test 2 xuong)
        preferred = {"Hips", "Spine", "LeftArm", "RightArm", "LeftUpLeg", "RightUpLeg"}
        arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
        arm = max(arms, key=lambda o: sum(1 for b in o.data.bones if b.name in preferred)) if arms else None
    if arm is None:
        raise SystemExit("Khong tim thay armature nao")
    if arm.animation_data is None:
        arm.animation_data_create()
    if args.action:
        act = bpy.data.actions.get(args.action)
        if act is None:
            raise SystemExit("Khong tim thay action: " + args.action)
        arm.animation_data.action = act
    action = arm.animation_data.action
    if action is None:
        raise SystemExit("Armature %s khong co action nao" % arm.name)

    targets = [b for b in arm.pose.bones if b.name in LIMITS]
    print("[fix] armature %s, action '%s', khop can sua: %s" % (
        arm.name, action.name, [b.name for b in targets] or "khong co khop nao khop ten"))

    scene = bpy.context.scene
    f_start, f_end = int(action.frame_range[0]), int(action.frame_range[1])
    fixed_frames = 0
    worst = {}
    for frame in range(f_start, f_end + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        for pb in targets:
            lo, hi = LIMITS[pb.name]
            # Do rotation hien tai (doi sang Euler XYZ de tach truc)
            e = pb.rotation_euler if pb.rotation_mode == "XYZ" else pb.rotation_quaternion.to_euler("XYZ")
            deg = [math.degrees(a) for a in e]
            off_hinge = max(abs(deg[1]), abs(deg[2]))
            worst[pb.name] = max(worst.get(pb.name, 0.0), off_hinge)
            new_x = max(lo, min(hi, deg[0]))
            if abs(new_x - deg[0]) > 0.01 or abs(deg[1]) > 0.01 or abs(deg[2]) > 0.01:
                pb.rotation_mode = "XYZ"
                pb.rotation_euler = Euler((math.radians(new_x), 0.0, 0.0), "XYZ")
                pb.keyframe_insert(data_path="rotation_euler", frame=frame)
                fixed_frames += 1
    print("[fix] do lech truc ban le lon nhat truoc khi sua (do):")
    for name, val in sorted(worst.items()):
        print("  %-16s %.1f do" % (name, val))
    print("[fix] da sua %d keyframe (frame*xuong) trong %d..%d" % (fixed_frames, f_start, f_end))

    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(args.out))
    print("[fix] DONE — luu %s" % args.out)


if __name__ == "__main__":
    main()
