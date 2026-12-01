# -*- coding: utf-8 -*-
"""
glb_to_fbx_blender51.py — DUONG FBX THAT: GLB (do Studio Pro xuat) -> FBX 7.4/7300.
================================================================================
TAI SAO CAN SCRIPT NAY (doc that, khong to ve):
  - Web (Three.js r128) KHONG co FBXExporter chinh thuc; ham exportFBX ASCII
    tren mot so trang web chi ghi header + LimbNode Lcl Translation — KHONG co
    Geometry / Vertices / PolygonVertexIndex / Deformer (skin) / AnimationCurve
    / Connections — file do KHONG import duoc vao Blender / Mixamo / Unity
    duoi dang model (cung lam la khung xuong rong, thuong bi tu choi).
  - Duong that: xuat GLB that bang GLTFExporter trong Studio Pro, roi chay
    script nay trong Blender 5.1 (bpy): import GLB -> (tuy chon) doi ten xuong
    theo chuan Mixamo -> export FBX that, bake animation.

CACH DUNG (Blender 5.1, headless):
  blender --background --python glb_to_fbx_blender51.py -- \
      --glb /duong/dan/nhanvat.glb --out /duong/dan/nhanvat.fbx
  blender --background --python glb_to_fbx_blender51.py -- \
      --glb nhanvat.glb --out nhanvat_mixamo.fbx --mixamo-names
  Neu khong truyen --glb: script bao loi va dung (khong tu tao du lieu gia).

Tuy chon:
  --glb <file>        file .glb do Studio Pro xuat (bat buoc)
  --out <file>        file .fbx dich (mac dinh: cung ten, duoi .fbx)
  --mixamo-names      doi ten xuong ARP/Studio (hips, spine, ...) sang ten
                      Mixamo (Hips, Spine, Spine1, Neck, Head, LeftUpLeg...)
                      de Mixamo auto-rigger / Unity Humanoid nhan dien.
  --no-bake           tat bake_anim khi xuat FBX (mac dinh: bake = True)
  --scale <so>        ti le ap dung cho armature (mac dinh 1.0)
  --frame-start <n>   frame bat dau bake (mac dinh lay theo scene)
  --frame-end <n>     frame ket thuc bake (mac dinh lay theo scene)

Don vi: met. Truc len: Z (chu Blender). FBX: version 7300 (FBX 7.4).
"""
import argparse
import os
import sys

import bpy

# ---------------------------------------------------------------------------
# 1. Map ten xuong Studio Pro / ARP -> Mixamo (chi doi ten khi --mixamo-names)
#    (ghi ro: day la map theo ten; neu rig goc khong co xuong do thi bo qua)
# ---------------------------------------------------------------------------
MIXAMO_RENAME = {
    "hips": "Hips",
    "spine": "Spine",
    "chest": "Spine1",
    "neck": "Neck",
    "head": "Head",
    "jaw": "Jaw",
    "shoulder.L": "LeftShoulder",
    "upper_arm.L": "LeftArm",
    "forearm.L": "LeftForeArm",
    "hand.L": "LeftHand",
    "shoulder.R": "RightShoulder",
    "upper_arm.R": "RightArm",
    "forearm.R": "RightForeArm",
    "hand.R": "RightHand",
    "thigh.L": "LeftUpLeg",
    "shin.L": "LeftLeg",
    "foot.L": "LeftFoot",
    "toe.L": "LeftToeBase",
    "thigh.R": "RightUpLeg",
    "shin.R": "RightLeg",
    "foot.R": "RightFoot",
    "toe.R": "RightToeBase",
    "cape": "Cape",
}


def parse_args(argv):
    p = argparse.ArgumentParser(description="GLB -> FBX that (Blender 5.1, bpy)")
    p.add_argument("--glb", required=True, help="file .glb nguon")
    p.add_argument("--out", default="", help="file .fbx dich")
    p.add_argument("--mixamo-names", action="store_true",
                   help="doi ten xuong sang chuan Mixamo")
    p.add_argument("--no-bake", action="store_true", help="tat bake_anim")
    p.add_argument("--scale", type=float, default=1.0)
    p.add_argument("--frame-start", type=int, default=-1)
    p.add_argument("--frame-end", type=int, default=-1)
    return p.parse_args(argv)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)

    glb = os.path.abspath(args.glb)
    if not os.path.isfile(glb):
        print(f"[glb_to_fbx] LOI: khong tim thay file GLB: {glb}")
        print("[glb_to_fbx] Hay xuat GLB that trong Studio Pro (Export Pro > Full GLB) truoc.")
        return 1
    out = os.path.abspath(args.out) if args.out else os.path.splitext(glb)[0] + ".fbx"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    # 2. Doc sach scene, import GLB that (co mesh + skin + animation neu co).
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print(f"[glb_to_fbx] Import GLB: {glb}")
    bpy.ops.import_scene.gltf(filepath=glb)

    armatures = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    print(f"[glb_to_fbx] Da import: {len(meshes)} mesh, {len(armatures)} armature, "
          f"{len(bpy.context.scene.objects)} object.")

    if not meshes and not armatures:
        print("[glb_to_fbx] LOI: GLB khong co mesh/armature nao — kiem tra lai file GLB goc.")
        return 1

    # 3. Tuy chon: doi ten xuong sang Mixamo (chi doi ten, khong doi cau truc).
    renamed = 0
    if args.mixamo_names:
        for arm in armatures:
            for bone in arm.data.bones:
                new = MIXAMO_RENAME.get(bone.name)
                if new and new != bone.name:
                    bone.name = new
                    renamed += 1
        print(f"[glb_to_fbx] Da doi ten {renamed} xuong theo chuan Mixamo.")

    # 4. Tuy chon: scale armature (giu nguyen mesh neu scale = 1).
    if args.scale != 1.0:
        for arm in armatures:
            arm.scale = (args.scale, args.scale, args.scale)
        print(f"[glb_to_fbx] Scale armature x{args.scale}.")

    # 5. Frame range bake (neu truyen) roi xuat FBX THAT (co geometry + skin + anim).
    scene = bpy.context.scene
    if args.frame_start >= 0:
        scene.frame_start = args.frame_start
    if args.frame_end >= 0:
        scene.frame_end = args.frame_end
    print(f"[glb_to_fbx] Frame bake: {scene.frame_start}–{scene.frame_end}, "
          f"fps={scene.render.fps}, bake_anim={not args.no_bake}")

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.fbx(
        filepath=out,
        use_selection=True,
        bake_anim=not args.no_bake,
        bake_anim_use_all_bones=not args.no_bake,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        add_leaf_bones=False,
        axis_forward="-Y",
        axis_up="Z",
    )
    size = os.path.getsize(out)
    print(f"[glb_to_fbx] XONG: {out} ({size} byte) — FBX that, mo duoc trong "
          f"Blender / Mixamo / Unity / Unreal.")
    print("[glb_to_fbx] Kiem tra nhanh: mo file FBX trong Blender, xem co mesh + "
          "armature + animation khong truoc khi dua len Mixamo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
