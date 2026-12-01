# -*- coding: utf-8 -*-
"""
facial_shapekeys_blender51.py — Tao shape key khuon mat cho nhan vat da rig.
BONUS (ngoai 4 script chinh): facial tren web Studio Pro chi la gia lap bang
head/spine scale-rotate; facial THAT can shape key — script nay tao shape key
that trong Blender 5.1 de dung cung rig ARP 72 xuong.
Cach dung: mo file .blend co mesh + rig, chay trong Text Editor hoac:
  blender --background --python facial_shapekeys_blender51.py --
      --blend nhanvat.blend --mesh TenMesh --out nhanvat_facial.blend
Shape key tao ra (dung dinh truoc/sau cua mesh, khong can sculpt tay):
  blink_L / blink_R (nham mat), smile (cuoi), mouth_open (mo mieng),
  brow_raise (nang long may), brow_frown (chau may), cheek_puff (phong ma).
Cach lam that: dich chuyen cac dinh gan vung mat/mom theo huong da biet truoc
(dua vao ty le khuon mat chuan 1.8 m), roi dung lai thanh shape key.
"""
import bpy
import sys
import math
from mathutils import Vector

def parse_args(argv):
    d = {"blend": None, "mesh": None, "out": None}
    for i, a in enumerate(argv):
        if a == "--blend" and i + 1 < len(argv):
            d["blend"] = argv[i + 1]
        elif a == "--mesh" and i + 1 < len(argv):
            d["mesh"] = argv[i + 1]
        elif a == "--out" and i + 1 < len(argv):
            d["out"] = argv[i + 1]
    return d

# Vung khuon mat theo ty le chuan (nhan vat cao 1.8 m, dau tam z ~1.6 m).
# Moi shape key la ham dich chuyen dinh (x, y, z) -> (dx, dy, dz) theo vi tri.
def shift_blink_L(v):
    # Mi tren trai ha xuong: dinh quanh mat trai (x > 0.02, z 1.60-1.68)
    if 0.02 < v.x < 0.12 and 1.58 < v.z < 1.70 and v.y < -0.02:
        return (0.0, 0.0, -0.018 * (1.0 - abs(v.x - 0.07) / 0.05))
    return (0.0, 0.0, 0.0)

def shift_blink_R(v):
    if -0.12 < v.x < -0.02 and 1.58 < v.z < 1.70 and v.y < -0.02:
        return (0.0, 0.0, -0.018 * (1.0 - abs(v.x + 0.07) / 0.05))
    return (0.0, 0.0, 0.0)

def shift_smile(v):
    # Khoang mieng keo sang hai ben + len: vung mieng (z 1.44-1.52)
    if 1.42 < v.z < 1.54 and v.y < -0.02:
        side = 1.0 if v.x >= 0 else -1.0
        return (side * 0.012 * abs(v.x) / 0.08, 0.0, 0.006)
    return (0.0, 0.0, 0.0)

def shift_mouth_open(v):
    # Ham duoi ha xuong: vung cam duoi (z < 1.48, y < 0)
    if v.z < 1.48 and v.y < -0.01:
        return (0.0, 0.0, -0.025 * (1.48 - v.z) / 0.10)
    return (0.0, 0.0, 0.0)

def shift_brow_raise(v):
    # Long may nang len: vung tran tren mat (z 1.68-1.74)
    if 1.66 < v.z < 1.76 and v.y < -0.02:
        return (0.0, 0.0, 0.012)
    return (0.0, 0.0, 0.0)

def shift_brow_frown(v):
    # Chau may: hai dau long may keo vao giua + ha xuong
    if 1.66 < v.z < 1.74 and abs(v.x) < 0.08 and v.y < -0.02:
        return (-math.copysign(0.008, v.x), 0.0, -0.006)
    return (0.0, 0.0, 0.0)

def shift_cheek_puff(v):
    # Phong ma: hai ben ma day ra ngoai
    if 1.50 < v.z < 1.60 and abs(v.x) > 0.05 and v.y < -0.01:
        return (math.copysign(0.010, v.x), -0.006, 0.0)
    return (0.0, 0.0, 0.0)

SHAPES = [
    ("blink_L", shift_blink_L), ("blink_R", shift_blink_R),
    ("smile", shift_smile), ("mouth_open", shift_mouth_open),
    ("brow_raise", shift_brow_raise), ("brow_frown", shift_brow_frown),
    ("cheek_puff", shift_cheek_puff),
]

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse_args(argv)
    if args["blend"]:
        bpy.ops.wm.open_mainfile(filepath=args["blend"])
    mesh_obj = None
    if args["mesh"]:
        mesh_obj = bpy.data.objects.get(args["mesh"])
    if mesh_obj is None:
        meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
        mesh_obj = max(meshes, key=lambda o: len(o.data.vertices)) if meshes else None
    if mesh_obj is None:
        raise RuntimeError("Khong tim thay mesh nao de tao shape key")
    print(f"[FACIAL] Mesh: {mesh_obj.name} ({len(mesh_obj.data.vertices)} dinh)")
    bpy.context.view_layer.objects.active = mesh_obj
    # Basis phai co truoc: shape key dau tien luon la Basis (trang thai goc)
    if not mesh_obj.data.shape_keys:
        mesh_obj.shape_key_add(name="Basis", from_mix=False)
    for name, fn in SHAPES:
        sk = mesh_obj.shape_key_add(name=name, from_mix=False)
        moved = 0
        for i, v in enumerate(mesh_obj.data.vertices):
            d = fn(v.co)
            if d != (0.0, 0.0, 0.0):
                sk.data[i].co = Vector((v.co.x + d[0], v.co.y + d[1], v.co.z + d[2]))
                moved += 1
        print(f"[FACIAL] Shape key {name}: dich chuyen {moved} dinh")
    # Dat gia tri mac dinh ve 0 (khong bien dang luc mo file)
    for kb in mesh_obj.data.shape_keys.key_blocks:
        kb.value = 0.0
    out = args["out"] or bpy.path.abspath("//facial.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print(f"[FACIAL] XONG: {len(SHAPES)} shape key + Basis. Da luu: {out}")
    print("[FACIAL] Dung trong Blender: chon mesh > Properties > Object Data > "
          "Shape Keys > keo thanh truot blink_L/smile/mouth_open... hoac keyframe "
          "gia tri value theo frame de lam facial animation.")

if __name__ == "__main__":
    main()
