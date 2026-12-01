# -*- coding: utf-8 -*-
"""
claude_python_rig.py — [v5.4 Claude Python] Template: sinh rig co ban trong Blender 5.1.
Tao armature humanoid 22 xuong kieu Mixamo (Hips, Spine, Neck, Head, tay/chan 2 ben),
them IK chan (chan trai/phai, pole target dau goi) + IK tay (pole target khuyu),
va skin automatic weights neu truyen --mesh.
Chay headless: blender --background --python claude_python_rig.py -- --height 1.8 --mesh /duong/dan/model.glb --out //rigged.blend
Neu khong truyen --mesh: tao capsule test de kiem tra rig.
Don vi: met. Truc len: Z. Mat nhan vat huong -Y (chu Blender).
Khong can mang, khong goi API.
"""
import argparse
import math
import sys

import bpy
from mathutils import Vector


def parse_args(argv):
    p = argparse.ArgumentParser(description="Sinh rig humanoid 22 xuong")
    p.add_argument("--height", type=float, default=1.8, help="Chieu cao nhan vat (m)")
    p.add_argument("--mesh", default="", help="Duong dan file GLB/FBX da import san (tuy chon)")
    p.add_argument("--out", default="//claude_rig.blend", help="Duong dan luu .blend")
    p.add_argument("--name", default="ClaudeRig", help="Ten armature")
    return p.parse_args(argv)


def bone_defs(h):
    """(ten, head, tail, parent) — ti le theo chieu cao h (goc giua 2 ban chan)."""
    s = h / 1.8
    def v(x, y, z):
        return (x * s, y * s, z * s)
    return [
        ("Hips", v(0, 0, 0.95), v(0, 0, 1.05), None),
        ("Spine", v(0, 0, 1.05), v(0, 0, 1.25), "Hips"),
        ("Spine1", v(0, 0, 1.25), v(0, 0, 1.42), "Spine"),
        ("Neck", v(0, 0, 1.42), v(0, 0, 1.52), "Spine1"),
        ("Head", v(0, 0, 1.52), v(0, 0, 1.75), "Neck"),
        ("LeftShoulder", v(0.10, 0, 1.40), v(0.22, 0, 1.40), "Spine1"),
        ("LeftArm", v(0.22, 0, 1.40), v(0.25, 0, 1.12), "LeftShoulder"),
        ("LeftForeArm", v(0.25, 0, 1.12), v(0.26, 0, 0.86), "LeftArm"),
        ("LeftHand", v(0.26, 0, 0.86), v(0.26, 0, 0.68), "LeftForeArm"),
        ("RightShoulder", v(-0.10, 0, 1.40), v(-0.22, 0, 1.40), "Spine1"),
        ("RightArm", v(-0.22, 0, 1.40), v(-0.25, 0, 1.12), "RightShoulder"),
        ("RightForeArm", v(-0.25, 0, 1.12), v(-0.26, 0, 0.86), "RightArm"),
        ("RightHand", v(-0.26, 0, 0.86), v(-0.26, 0, 0.68), "RightForeArm"),
        ("LeftUpLeg", v(0.10, 0, 0.95), v(0.11, 0, 0.50), "Hips"),
        ("LeftLeg", v(0.11, 0, 0.50), v(0.11, 0, 0.10), "LeftUpLeg"),
        ("LeftFoot", v(0.11, 0, 0.10), v(0.11, -0.12, 0.05), "LeftLeg"),
        ("LeftToeBase", v(0.11, -0.12, 0.05), v(0.11, -0.22, 0.03), "LeftFoot"),
        ("RightUpLeg", v(-0.10, 0, 0.95), v(-0.11, 0, 0.50), "Hips"),
        ("RightLeg", v(-0.11, 0, 0.50), v(-0.11, 0, 0.10), "RightUpLeg"),
        ("RightFoot", v(-0.11, 0, 0.10), v(-0.11, -0.12, 0.05), "RightLeg"),
        ("RightToeBase", v(-0.11, -0.12, 0.05), v(-0.11, -0.22, 0.03), "RightFoot"),
    ]


def build_armature(name, defs):
    bpy.ops.object.armature_add(enter_editmode=True, location=(0, 0, 0))
    arm = bpy.context.object
    arm.name = name
    arm.data.name = name + "Data"
    bones = arm.data.edit_bones
    # Xoa xuong mac dinh cua armature_add
    for b in list(bones):
        bones.remove(b)
    created = {}
    for bname, head, tail, parent in defs:
        b = bones.new(bname)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = created[parent]
        created[bname] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def add_ik(arm, chain_root, chain_end, target_name, pole_name, pole_loc, chain_len):
    """Them IK constraint + target/pole empties cho 1 chuoi xuong."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
    tgt = bpy.context.object
    tgt.name = target_name
    # Dat target tai vi tri tail cua xuong cuoi chuoi (vi tri the gioi)
    tail = arm.pose.bones[chain_end].tail
    tgt.location = arm.matrix_world @ tail
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=pole_loc)
    pole = bpy.context.object
    pole.name = pole_name
    pb = arm.pose.bones[chain_end]
    con = pb.constraints.new("IK")
    con.name = "IK_" + chain_end
    con.target = tgt
    con.pole_target = pole
    con.pole_angle = math.radians(90.0)
    con.chain_count = chain_len
    return tgt, pole


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    print("[claude_rig] height=%.2f mesh=%s out=%s" % (args.height, args.mesh or "(khong)", args.out))

    mesh_obj = None
    if args.mesh:
        low = args.mesh.lower()
        if low.endswith(".glb") or low.endswith(".gltf"):
            bpy.ops.import_scene.gltf(filepath=args.mesh)
        elif low.endswith(".fbx"):
            bpy.ops.import_scene.fbx(filepath=args.mesh)
        else:
            raise SystemExit("Dinh dang mesh khong ho tro: " + args.mesh)
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        print("[claude_rig] import duoc %d mesh" % len(meshes))
        if meshes:
            mesh_obj = max(meshes, key=lambda o: len(o.data.vertices))
            print("[claude_rig] mesh chinh: %s (%d verts)" % (mesh_obj.name, len(mesh_obj.data.vertices)))
    if mesh_obj is None:
        # Capsule test de kiem tra rig khi khong co mesh that
        bpy.ops.mesh.primitive_capsule_add(radius=0.18, depth=1.2, location=(0, 0, 0.95))
        mesh_obj = bpy.context.object
        mesh_obj.name = "TestBody"
        print("[claude_rig] tao capsule test thay mesh")

    arm = build_armature(args.name, bone_defs(args.height))
    print("[claude_rig] armature %s: %d xuong" % (arm.name, len(arm.data.bones)))

    s = args.height / 1.8
    add_ik(arm, "LeftUpLeg", "LeftFoot", "IK_Foot.L", "Pole_Knee.L", (0.11 * s, 0.35 * s, 0.55 * s), 2)
    add_ik(arm, "RightUpLeg", "RightFoot", "IK_Foot.R", "Pole_Knee.R", (-0.11 * s, 0.35 * s, 0.55 * s), 2)
    add_ik(arm, "LeftArm", "LeftHand", "IK_Hand.L", "Pole_Elbow.L", (0.45 * s, 0.30 * s, 1.15 * s), 2)
    add_ik(arm, "RightArm", "RightHand", "IK_Hand.R", "Pole_Elbow.R", (-0.45 * s, 0.30 * s, 1.15 * s), 2)
    print("[claude_rig] da them 4 IK (2 chan + 2 tay) + pole target")

    # Skin: gan mesh vao armature bang automatic weights
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    print("[claude_rig] skin xong: parent ARMATURE_AUTO cho %s" % mesh_obj.name)

    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(args.out))
    print("[claude_rig] DONE — luu %s" % args.out)


if __name__ == "__main__":
    main()
