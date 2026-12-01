# -*- coding: utf-8 -*-
"""
fbx_ascii_check_blender51.py — Kiem tra file FBX ASCII DAY DU do Studio Pro v5.2
xuat (nut "Xuat FBX ASCII 7.4 DAY DU" trong panel FBX Moi Cach) bang Blender that.
[MOI v5.2]

VIEC KIEM (that, khong bia):
  1. Import file .fbx vao Blender bang operator chuan (import_scene.fbx).
  2. Dem that: so mesh, so dinh, so tam giac, so armature, so xuong,
     so action / frame range cua animation.
  3. In bao cao ra console + tra ve exit code 0 neu import duoc,
     1 neu import loi (file khong dung dinh dang FBX).

CACH DUNG (Blender 5.1, headless):
  blender --background --python fbx_ascii_check_blender51.py -- --fbx Model_idle_FULL.fbx
  blender --background --python fbx_ascii_check_blender51.py -- --fbx out.fbx --strict

Tuy chon:
  --fbx <file>   file .fbx can kiem (bat buoc)
  --strict       (tuy chon) them dieu kien chat: doi it nhat 1 mesh CO DINH
                 (>0 vertices), it nhat 1 armature, it nhat 1 action co
                 keyframe; neu khong dat thi exit code 1 ngay ca khi import duoc.

Luu y that:
  - Script nay CHI kiem duoc khi co Blender that. May build cua Studio (may ao
    Linux dung de viet code) KHONG co Blender — tren may do chi kiem duoc cau
    truc file bang validator Python thuan (xem phan cuoi file nay / ham
    check_structure_text) chu khong kiem duoc bang import that.
  - Neu file la "FBX ASCII skeleton draft" cu (chi LimbNode, khong geometry):
    import co the thanh cong nhung bao cao se hien 0 mesh / 0 vertices —
    do la bang chung file draft khong phai model day du, KHONG phai loi script.
"""

import os
import sys

try:
    import bpy
    HAVE_BPY = True
except ImportError:  # noqa: BLE001 - chay ngoai Blender thi bao ro
    HAVE_BPY = False


def check_structure_text(path):
    """Kiem cau truc file FBX ASCII bang text thuan (khong can Blender).

    Dem so Objects theo loai, dem Connections, kiem moi Connection tro toi
    mot ID ton tai (hoac 0 = scene root). Tra ve (ok, bao_cao_dict).
    Ham nay dung duoc ca trong Blender lan ngoai Blender (python3 thuan).
    """
    import re

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    ids = {}
    counts = {"Model": 0, "Geometry": 0, "Deformer": 0, "SubDeformer": 0,
              "Pose": 0, "AnimationStack": 0, "AnimationLayer": 0,
              "AnimationCurveNode": 0, "AnimationCurve": 0}
    for m in re.finditer(
            r"^    (Model|Geometry|Deformer|SubDeformer|Pose|AnimationStack|"
            r"AnimationLayer|AnimationCurveNode|AnimationCurve): (\d+),",
            text, re.M):
        ids[m.group(2)] = m.group(1)
        counts[m.group(1)] += 1
    bad = []
    n_conn = 0
    for m in re.finditer(r'C: "(OO|OP|OA)", (\d+), (\d+)', text):
        n_conn += 1
        if m.group(2) != "0" and m.group(2) not in ids:
            bad.append("Connection tro toi ID khong ton tai: " + m.group(2))
        if m.group(3) != "0" and m.group(3) not in ids:
            bad.append("Connection tro toi ID khong ton tai: " + m.group(3))
        if len(bad) > 5:
            break
    v_match = re.search(r"Vertices: \*(\d+) \{", text)
    p_match = re.search(r"PolygonVertexIndex: \*(\d+) \{", text)
    report = {
        "counts": counts,
        "connections": n_conn,
        "has_fbx7400": "FBXVersion: 7400" in text,
        "has_vertices": bool(v_match),
        "vertices": int(v_match.group(1)) // 3 if v_match else 0,
        "triangles": int(p_match.group(1)) // 3 if p_match else 0,
        "bad_connections": bad[:5],
    }
    ok = (report["has_fbx7400"] and report["has_vertices"]
          and report["triangles"] > 0 and not bad)
    return ok, report


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    fbx = None
    strict = False
    for i, a in enumerate(argv):
        if a == "--fbx" and i + 1 < len(argv):
            fbx = argv[i + 1]
        elif a == "--strict":
            strict = True
    if not fbx:
        print("[fbx-check] LOI: thieu --fbx <file.fbx>")
        return 2
    if not os.path.isfile(fbx):
        print(f"[fbx-check] LOI: khong tim thay file: {fbx}")
        return 2

    # Buoc 0 (khong can Blender): kiem cau truc text truoc.
    ok_struct, rep = check_structure_text(fbx)
    print(f"[fbx-check] Cau truc text: FBX7400={rep['has_fbx7400']}, "
          f"Model={rep['counts']['Model']}, Geometry={rep['counts']['Geometry']}, "
          f"Cluster={rep['counts']['SubDeformer']}, "
          f"Curve={rep['counts']['AnimationCurve']}, "
          f"Connections={rep['connections']}, Vertices={rep['vertices']}, "
          f"Tam giac={rep['triangles']}, Loi connection={rep['bad_connections'] or 'khong'}")
    if not ok_struct:
        print("[fbx-check] KET LUAN: cau truc file CO LOI — khong can thu import.")
        return 1

    if not HAVE_BPY:
        print("[fbx-check] Khong co bpy (may nay khong co Blender) — "
              "chi kiem duoc cau truc text o tren, KHONG kiem duoc bang import that.")
        print("[fbx-check] Hay chay script nay trong Blender 5.1 tren may co Blender.")
        return 0 if ok_struct else 1

    # Buoc 1 (can Blender that): import FBX.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        bpy.ops.import_scene.fbx(filepath=os.path.abspath(fbx))
    except Exception as e:  # noqa: BLE001 - bao loi that cua Blender
        print(f"[fbx-check] IMPORT LOI: {e}")
        return 1
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    arms = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
    n_verts = sum(len(m.data.vertices) for m in meshes)
    n_tris = sum(len(m.data.polygons) for m in meshes)
    n_bones = sum(len(a.data.bones) for a in arms)
    actions = list(bpy.data.actions)
    scene = bpy.context.scene
    print(f"[fbx-check] IMPORT THANH CONG: {fbx}")
    print(f"[fbx-check] Mesh: {len(meshes)} (dinh: {n_verts}, tam giac: {n_tris})")
    print(f"[fbx-check] Armature: {len(arms)} (xuong: {n_bones})")
    print(f"[fbx-check] Action: {len(actions)} "
          f"({[a.name for a in actions]}), frame {scene.frame_start}–{scene.frame_end}")
    if strict:
        if not meshes or n_verts == 0:
            print("[fbx-check] STRICT FAIL: khong co mesh co dinh (co the la file draft chi khung xuong).")
            return 1
        if not arms or n_bones == 0:
            print("[fbx-check] STRICT FAIL: khong co armature/xuong.")
            return 1
        if not actions:
            print("[fbx-check] STRICT FAIL: khong co action/animation nao.")
            return 1
    print("[fbx-check] KET LUAN: file FBX import duoc bang Blender that.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
