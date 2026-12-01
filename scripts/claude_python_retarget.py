# -*- coding: utf-8 -*-
"""
claude_python_retarget.py — [v5.4 Claude Python] Template: retarget clip tu armature nguon
sang armature dich theo ten xuong (map Mixamo 21 xuong / CMU 31 xuong).
Cach lam: moi frame, lay ma tran the gioi cua xuong nguon, doi sang khong gian nghi
cua xuong dich (rest matrix), roi ghi keyframe rotation_quaternion + location cho
xuong dich. Khong doi ten xuong, khong bo track.
Chay headless: blender --background --python claude_python_retarget.py -- --src /duong/src.blend --src-arm Armature --src-action Run --dst-arm MixamoRig --out //retargeted.blend
Neu --src la .fbx/.glb: import file nguon truoc roi tim armature/action trong scene.
Neu khong truyen --src-action: dung action dang active cua armature nguon.
"""
import argparse
import sys

import bpy
from mathutils import Matrix


MIXAMO_MAP = {
    "Hips": "Hips", "Spine": "Spine", "Spine1": "Spine1", "Spine2": "Spine2",
    "Neck": "Neck", "Head": "Head",
    "LeftShoulder": "LeftShoulder", "LeftArm": "LeftArm", "LeftForeArm": "LeftForeArm",
    "LeftHand": "LeftHand", "RightShoulder": "RightShoulder", "RightArm": "RightArm",
    "RightForeArm": "RightForeArm", "RightHand": "RightHand",
    "LeftUpLeg": "LeftUpLeg", "LeftLeg": "LeftLeg", "LeftFoot": "LeftFoot",
    "LeftToeBase": "LeftToeBase", "RightUpLeg": "RightUpLeg", "RightLeg": "RightLeg",
    "RightFoot": "RightFoot", "RightToeBase": "RightToeBase",
}


def parse_args(argv):
    p = argparse.ArgumentParser(description="Retarget action theo ten xuong")
    p.add_argument("--src", required=True, help="File nguon (.blend/.fbx/.glb) chua armature + action")
    p.add_argument("--src-arm", default="", help="Ten armature nguon (de trong = tu tim)")
    p.add_argument("--src-action", default="", help="Ten action nguon (de trong = action active)")
    p.add_argument("--dst-arm", default="", help="Ten armature dich (de trong = armature dau tien khac nguon)")
    p.add_argument("--out", default="//retargeted.blend", help="Duong dan luu .blend")
    p.add_argument("--new-action", default="Retargeted", help="Ten action moi tao tren armature dich")
    return p.parse_args(argv)


def find_armatures():
    return [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]


def load_source(path):
    low = path.lower()
    if low.endswith(".blend"):
        with bpy.data.libraries.load(path, link=False) as (data_from, data_to):
            data_to.objects = [n for n in data_from.objects if n]
        for o in data_to.objects:
            if o is not None:
                bpy.context.scene.collection.objects.link(o)
        print("[retarget] mo .blend: %d object" % len(data_to.objects))
    elif low.endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=path)
    elif low.endswith(".glb") or low.endswith(".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    else:
        raise SystemExit("Dinh dang nguon khong ho tro: " + path)


def rest_matrix(arm_obj, bone_name):
    """Ma tran the gioi cua xuong o tu the nghi (rest pose)."""
    bone = arm_obj.data.bones[bone_name]
    return arm_obj.matrix_world @ bone.matrix_local


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    print("[retarget] src=%s action=%s" % (args.src, args.src_action or "(active)"))

    before = set(find_armatures())
    load_source(args.src)
    after = find_armatures()
    new_arms = [o for o in after if o not in before]
    src_arm = None
    if args.src_arm:
        src_arm = bpy.context.scene.objects.get(args.src_arm)
    if src_arm is None and new_arms:
        src_arm = new_arms[0]
    if src_arm is None:
        raise SystemExit("Khong tim thay armature nguon trong file " + args.src)
    dst_arm = None
    if args.dst_arm:
        dst_arm = bpy.context.scene.objects.get(args.dst_arm)
    if dst_arm is None:
        others = [o for o in after if o is not src_arm]
        dst_arm = others[0] if others else None
    if dst_arm is None:
        raise SystemExit("Khong tim thay armature dich — scene can 2 armature (nguon + dich)")

    action = None
    if args.src_action:
        action = bpy.data.actions.get(args.src_action)
    if action is None:
        action = src_arm.animation_data.action if src_arm.animation_data else None
    if action is None:
        raise SystemExit("Armature nguon %s khong co action nao" % src_arm.name)
    print("[retarget] %s (%s) -> %s, action '%s'" % (src_arm.name, len(src_arm.data.bones), dst_arm.name, action.name))

    # Map xuong theo ten (chi map xuong co o ca 2 ben)
    pairs = []
    missing = []
    for sb in src_arm.data.bones:
        db_name = MIXAMO_MAP.get(sb.name, sb.name)
        if db_name in dst_arm.data.bones:
            pairs.append((sb.name, db_name))
        else:
            missing.append(sb.name)
    print("[retarget] map duoc %d/%d xuong; khong map duoc: %s" % (len(pairs), len(src_arm.data.bones), missing or "khong co"))

    # Khung hinh cua action nguon
    f_start, f_end = int(action.frame_range[0]), int(action.frame_range[1])
    print("[retarget] frame %d..%d (%d frame)" % (f_start, f_end, f_end - f_start + 1))

    # Tao action moi tren armature dich
    new_action = bpy.data.actions.new(name=args.new_action)
    new_action.use_fake_user = True
    if dst_arm.animation_data is None:
        dst_arm.animation_data_create()
    dst_arm.animation_data.action = new_action

    scene = bpy.context.scene
    scene.frame_set(f_start)
    bpy.context.view_layer.update()
    mapped = 0
    for frame in range(f_start, f_end + 1):
        scene.frame_set(frame)
        src_arm.animation_data.action = action
        scene.frame_set(frame)  # danh gia lai pose nguon o frame nay
        bpy.context.view_layer.update()
        for sb_name, db_name in pairs:
            sb = src_arm.pose.bones[sb_name]
            db = dst_arm.pose.bones[db_name]
            # Ma tran the gioi cua xuong nguon o frame nay, doi ve khong gian rest dich
            src_world = src_arm.matrix_world @ sb.matrix
            dst_rest = rest_matrix(dst_arm, db_name)
            local = dst_rest.inverted() @ src_world
            # Tach rotation + translation (loai scale de tranh bien dang)
            loc, rot, _sca = local.decompose()
            db.location = loc
            db.rotation_mode = "QUATERNION"
            db.rotation_quaternion = rot
            db.keyframe_insert(data_path="location", frame=frame)
            db.keyframe_insert(data_path="rotation_quaternion", frame=frame)
            mapped += 1
    print("[retarget] da ghi %d keyframe (xuong*frame)" % mapped)

    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(args.out))
    print("[retarget] DONE — action '%s' tren %s, luu %s" % (args.new_action, dst_arm.name, args.out))


if __name__ == "__main__":
    main()
