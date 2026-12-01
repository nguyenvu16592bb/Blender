# -*- coding: utf-8 -*-
"""
auto_rig_pro_blender51.py — Auto-Rig Pro style: tao armature 72 xuong cho nhan vat
cao 1.8 m, skin heatmap (automatic weights), IK chan/tay.
v5.2: them ngon tay (3 dot x 10 ngon = 30 xuong), mat (eye.L/R, brow.L/R), twist cang tay/chan (4 xuong) — tong 72 xuong.
Chay trong Blender 5.1: blender --background --python auto_rig_pro_blender51.py
  -- --mesh <duong-dan-file-fbx-hoac-glb-da-import> (xem huong dan cuoi file)
Neu khong truyen --mesh: script tao mot humanoid test (cube/capsule don gian)
de kiem tra rig, roi van tao armature + IK day du.
Tat ca don vi: met. Truc len: Z. Mat nhan vat huong -Y (chu Blender).
"""
import bpy
import math
from mathutils import Vector

# ---------------------------------------------------------------------------
# 1. Tham so ti le co the (nhan vat cao 1.8 m, dung thang, chan rong vai)
#    (x, y, z): x = trai/phai, y = truoc/sau, z = cao. Goc toa do o giua 2 ban chan.
# ---------------------------------------------------------------------------
HEIGHT = 1.8
BONE_DEFS = [
    # (ten, head, tail, parent)
    ("root",        (0.0, 0.0, 0.0),    (0.0, 0.0, 0.05),   None),
    ("hips",        (0.0, 0.0, 0.95),   (0.0, 0.0, 1.05),   "root"),
    ("spine",       (0.0, 0.0, 1.05),   (0.0, 0.0, 1.25),   "hips"),
    ("chest",       (0.0, 0.0, 1.25),   (0.0, 0.0, 1.42),   "spine"),
    ("neck",        (0.0, 0.0, 1.42),   (0.0, 0.0, 1.52),   "chest"),
    ("head",        (0.0, 0.0, 1.52),   (0.0, 0.0, 1.75),   "neck"),
    ("jaw",         (0.0, -0.05, 1.56), (0.0, -0.10, 1.56),  "head"),
    ("shoulder.L",  (0.10, 0.0, 1.40),  (0.22, 0.0, 1.40),   "chest"),
    ("upper_arm.L", (0.22, 0.0, 1.40),  (0.25, 0.0, 1.12),   "shoulder.L"),
    ("forearm.L",   (0.25, 0.0, 1.12),  (0.26, 0.0, 0.86),   "upper_arm.L"),
    ("hand.L",      (0.26, 0.0, 0.86),  (0.26, 0.0, 0.68),   "forearm.L"),
    ("shoulder.R",  (-0.10, 0.0, 1.40), (-0.22, 0.0, 1.40),  "chest"),
    ("upper_arm.R", (-0.22, 0.0, 1.40), (-0.25, 0.0, 1.12),  "shoulder.R"),
    ("forearm.R",   (-0.25, 0.0, 1.12), (-0.26, 0.0, 0.86),  "upper_arm.R"),
    ("hand.R",      (-0.26, 0.0, 0.86), (-0.26, 0.0, 0.68),  "forearm.R"),
    ("thigh.L",     (0.10, 0.0, 0.95),  (0.11, 0.0, 0.50),   "hips"),
    ("shin.L",      (0.11, 0.0, 0.50),  (0.11, 0.0, 0.10),   "thigh.L"),
    ("foot.L",      (0.11, 0.0, 0.10),  (0.11, -0.12, 0.05), "shin.L"),
    ("toe.L",       (0.11, -0.12, 0.05),(0.11, -0.22, 0.03), "foot.L"),
    ("thigh.R",     (-0.10, 0.0, 0.95), (-0.11, 0.0, 0.50),  "hips"),
    ("shin.R",      (-0.11, 0.0, 0.50), (-0.11, 0.0, 0.10),  "thigh.R"),
    ("foot.R",      (-0.11, 0.0, 0.10), (-0.11, -0.12, 0.05),"shin.R"),
    ("toe.R",       (-0.11, -0.12, 0.05),(-0.11, -0.22, 0.03),"foot.R"),
    # [v5.2] Xuong bo sung: ngon tay 30 + mat 4 + twist 4
    ("thumb_01.L", (0.31, -0.02, 0.68), (0.31, -0.04, 0.62), "hand.L"),
    ("thumb_02.L", (0.31, -0.04, 0.62), (0.31, -0.06, 0.57), "thumb_01.L"),
    ("thumb_03.L", (0.31, -0.06, 0.57), (0.31, -0.08, 0.53), "thumb_02.L"),
    ("index_01.L", (0.29, -0.02, 0.68), (0.29, -0.04, 0.62), "hand.L"),
    ("index_02.L", (0.29, -0.04, 0.62), (0.29, -0.06, 0.57), "index_01.L"),
    ("index_03.L", (0.29, -0.06, 0.57), (0.29, -0.08, 0.53), "index_02.L"),
    ("middle_01.L", (0.26, -0.02, 0.68), (0.26, -0.04, 0.62), "hand.L"),
    ("middle_02.L", (0.26, -0.04, 0.62), (0.26, -0.06, 0.57), "middle_01.L"),
    ("middle_03.L", (0.26, -0.06, 0.57), (0.26, -0.08, 0.53), "middle_02.L"),
    ("ring_01.L", (0.23, -0.02, 0.68), (0.23, -0.04, 0.62), "hand.L"),
    ("ring_02.L", (0.23, -0.04, 0.62), (0.23, -0.06, 0.57), "ring_01.L"),
    ("ring_03.L", (0.23, -0.06, 0.57), (0.23, -0.08, 0.53), "ring_02.L"),
    ("pinky_01.L", (0.21, -0.02, 0.68), (0.21, -0.04, 0.62), "hand.L"),
    ("pinky_02.L", (0.21, -0.04, 0.62), (0.21, -0.06, 0.57), "pinky_01.L"),
    ("pinky_03.L", (0.21, -0.06, 0.57), (0.21, -0.08, 0.53), "pinky_02.L"),
    ("thumb_01.R", (-0.31, -0.02, 0.68), (-0.31, -0.04, 0.62), "hand.R"),
    ("thumb_02.R", (-0.31, -0.04, 0.62), (-0.31, -0.06, 0.57), "thumb_01.R"),
    ("thumb_03.R", (-0.31, -0.06, 0.57), (-0.31, -0.08, 0.53), "thumb_02.R"),
    ("index_01.R", (-0.29, -0.02, 0.68), (-0.29, -0.04, 0.62), "hand.R"),
    ("index_02.R", (-0.29, -0.04, 0.62), (-0.29, -0.06, 0.57), "index_01.R"),
    ("index_03.R", (-0.29, -0.06, 0.57), (-0.29, -0.08, 0.53), "index_02.R"),
    ("middle_01.R", (-0.26, -0.02, 0.68), (-0.26, -0.04, 0.62), "hand.R"),
    ("middle_02.R", (-0.26, -0.04, 0.62), (-0.26, -0.06, 0.57), "middle_01.R"),
    ("middle_03.R", (-0.26, -0.06, 0.57), (-0.26, -0.08, 0.53), "middle_02.R"),
    ("ring_01.R", (-0.23, -0.02, 0.68), (-0.23, -0.04, 0.62), "hand.R"),
    ("ring_02.R", (-0.23, -0.04, 0.62), (-0.23, -0.06, 0.57), "ring_01.R"),
    ("ring_03.R", (-0.23, -0.06, 0.57), (-0.23, -0.08, 0.53), "ring_02.R"),
    ("pinky_01.R", (-0.21, -0.02, 0.68), (-0.21, -0.04, 0.62), "hand.R"),
    ("pinky_02.R", (-0.21, -0.04, 0.62), (-0.21, -0.06, 0.57), "pinky_01.R"),
    ("pinky_03.R", (-0.21, -0.06, 0.57), (-0.21, -0.08, 0.53), "pinky_02.R"),
    ("eye.L", (0.06, -0.06, 1.62), (0.06, -0.08, 1.62), "head"),
    ("brow.L", (0.06, -0.05, 1.68), (0.06, -0.07, 1.68), "head"),
    ("eye.R", (-0.06, -0.06, 1.62), (-0.06, -0.08, 1.62), "head"),
    ("brow.R", (-0.06, -0.05, 1.68), (-0.06, -0.07, 1.68), "head"),
    ("forearm_twist.L", (0.255, 0.0, 0.99), (0.255, 0.0, 0.93), "forearm.L"),
    ("shin_twist.L", (0.11, 0.0, 0.30), (0.11, 0.0, 0.24), "shin.L"),
    ("forearm_twist.R", (-0.255, 0.0, 0.99), (-0.255, 0.0, 0.93), "forearm.R"),
    ("shin_twist.R", (-0.11, 0.0, 0.30), (-0.11, 0.0, 0.24), "shin.R"),
    # Xuong dieu khien IK (khong skin, chi de animator keo)
    ("foot_ik.L",   (0.11, -0.05, 0.05),(0.11, -0.05, 0.15), "root"),
    ("foot_ik.R",   (-0.11, -0.05, 0.05),(-0.11, -0.05, 0.15),"root"),
    ("hand_ik.L",   (0.26, 0.0, 0.68),  (0.26, 0.0, 0.78),   "root"),
    ("hand_ik.R",   (-0.26, 0.0, 0.68), (-0.26, 0.0, 0.78),  "root"),
    ("pole_leg.L",  (0.11, 0.25, 0.55), (0.11, 0.25, 0.65),  "root"),
    ("pole_leg.R",  (-0.11, 0.25, 0.55),(-0.11, 0.25, 0.65), "root"),
    ("pole_arm.L",  (0.45, 0.0, 1.15),  (0.55, 0.0, 1.15),   "root"),
    ("pole_arm.R",  (-0.45, 0.0, 1.15), (-0.55, 0.0, 1.15),  "root"),
    ("chest_ctrl",  (0.0, 0.0, 1.25),   (0.0, 0.0, 1.35),   "root"),
    ("hips_ctrl",   (0.0, 0.0, 0.95),   (0.0, 0.0, 1.05),   "root"),
    ("head_ctrl",   (0.0, 0.0, 1.60),   (0.0, 0.0, 1.70),   "root"),
]
DEFORM_BONES = {n for n, _, _, _ in BONE_DEFS if not (
    n.endswith("_ik.L") or n.endswith("_ik.R") or n.startswith("pole_")
    or n.endswith("_ctrl"))}

# ---------------------------------------------------------------------------
# 2. Tao armature
# ---------------------------------------------------------------------------
def build_armature(name="ARP_Rig_72"):
    arm_data = bpy.data.armatures.new(name)
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')
    for bone_name, head, tail, parent in BONE_DEFS:
        b = arm_data.edit_bones.new(bone_name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = arm_data.edit_bones[parent]
            # Chi noi lien mach (connected) cho chuoi cot song / chi chinh
            if bone_name in ("spine", "chest", "neck", "head",
                             "forearm.L", "forearm.R", "hand.L", "hand.R",
                             "shin.L", "shin.R", "foot.L", "foot.R"):
                b.use_connect = True
    bpy.ops.object.mode_set(mode='OBJECT')
    # Xuong IK / control khong tham gia skin
    for pb in arm_obj.pose.bones:
        pb.bone.use_deform = pb.name in DEFORM_BONES
    return arm_obj

# ---------------------------------------------------------------------------
# 3. Gan IK 2 xuong (chan: thigh->shin->foot; tay: upper_arm->forearm->hand)
#    Dung constraint IK chuan cua Blender, pole target chong xoay goi/khuyu.
# ---------------------------------------------------------------------------
def add_ik(arm_obj):
    def _ik(bone, target, pole, chain=2):
        c = arm_obj.pose.bones[bone].constraints.new('IK')
        c.target = arm_obj
        c.subtarget = target
        c.pole_target = arm_obj
        c.pole_subtarget = pole
        c.pole_angle = math.radians(90.0)
        c.chain_count = chain
        c.use_stretch = False
        return c
    _ik("foot.L", "foot_ik.L", "pole_leg.L")
    _ik("foot.R", "foot_ik.R", "pole_leg.R")
    _ik("hand.L", "hand_ik.L", "pole_arm.L")
    _ik("hand.R", "hand_ik.R", "pole_arm.R")
    print("[ARP] IK: 4 chain (2 chan + 2 tay), chain_count=2, pole_angle=90 deg")

# ---------------------------------------------------------------------------
# 4. Skin heatmap: parent mesh vao armature voi Automatic Weights
#    (Blender tu tinh heat diffusion — tuong duong heatmap trong Auto-Rig Pro)
# ---------------------------------------------------------------------------
def skin_mesh_to_rig(mesh_obj, arm_obj):
    bpy.ops.object.select_all(action='DESELECT')
    mesh_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    try:
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
        print(f"[ARP] Skin OK: {mesh_obj.name} <- {arm_obj.name} (ARMATURE_AUTO)")
    except RuntimeError as e:
        print(f"[ARP] Skin ARMATURE_AUTO that bai ({e}); thu ARMATURE_ENVELOPE")
        bpy.ops.object.parent_set(type='ARMATURE_ENVELOPE')

# ---------------------------------------------------------------------------
# 5. Main
# ---------------------------------------------------------------------------
def main():
    import sys
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mesh_path = None
    for i, a in enumerate(argv):
        if a == "--mesh" and i + 1 < len(argv):
            mesh_path = argv[i + 1]
    mesh_obj = None
    if mesh_path:
        ext = mesh_path.lower().rsplit(".", 1)[-1]
        if ext == "fbx":
            bpy.ops.import_scene.fbx(filepath=mesh_path)
        elif ext in ("glb", "gltf"):
            bpy.ops.import_scene.gltf(filepath=mesh_path)
        else:
            raise ValueError(f"Khong ho tro dinh dang mesh: {ext} (chi .fbx / .glb / .gltf)")
        meshes = [o for o in bpy.context.selected_objects if o.type == 'MESH']
        mesh_obj = max(meshes, key=lambda o: len(o.data.vertices)) if meshes else None
        print(f"[ARP] Da import mesh: {mesh_path} -> {mesh_obj.name if mesh_obj else 'KHONG THAY MESH'}")
    if mesh_obj is None:
        # Mesh test don gian de kiem tra rig khi khong co file that
        bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, 0, 1.0))
        mesh_obj = bpy.context.active_object
        mesh_obj.name = "TestHumanoid_Mesh"
        print("[ARP] Khong co --mesh: dung mesh test (cube) de kiem tra rig.")
    arm_obj = build_armature()
    add_ik(arm_obj)
    skin_mesh_to_rig(mesh_obj, arm_obj)
    # Luu file .blend canh script (neu chay background)
    out = bpy.path.abspath("//arp_rig_72.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print(f"[ARP] XONG: {len(BONE_DEFS)} xuong ({len(DEFORM_BONES)} deform), "
          f"4 IK chain, skin heatmap. Da luu: {out}")

if __name__ == "__main__":
    main()
