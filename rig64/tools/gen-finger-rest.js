// gen-finger-rest.js — sinh vị trí nghỉ (local) của 40 xương ngón tay cho rig64.
// Công thức: Bvh 78_armature.js fingerPos() — neo ở cổ tay thật + hướng cẳng tay→bàn tay,
// cong nghỉ 15°/15°/10° (ngón II–V), cái 10°/10°/8°, tay hero buông dọc thân (d = -Y),
// lòng bàn tay hướng vào trong (về đường giữa), ngón xòe dọc +Z (trỏ trước, út sau).
// Tay hero là nắm đấm sphere (không có hình học ngón tách riêng) => xương ngón là
// XƯƠNG ẢO/CONTROL (virtual, weight 0) theo đúng quy ước Bvh 78_armature.js.
// Chạy: node gen-finger-rest.js  -> in JSON local positions (6 số lẻ) để dán vào studio64-rig.js
// và in world positions để đối chiếu.
'use strict';
const HAND_L = 0.11;                 // cổ tay -> đầu ngón giữa (m), đo từ sphere nắm đấm r=0.065
const WRIST = { L: [0.28, 0.83, 0], R: [-0.28, 0.83, 0] };
const D = [0, -1, 0];                // hướng cẳng tay -> bàn tay (tay buông dọc thân)
const FZ = [0, 0, 1];                // trước (+Z)
const CURL = [15, 15, 10];           // cong nghỉ ngón II-V (độ)
const THUMB_CURL = [10, 10, 8];      // cong nghỉ ngón cái (độ)
const SEG = [0.24, 0.16, 0.13];      // tỉ lệ đốt [gần, giữa, xa] x handL
const LK = { Index: 1.0, Middle: 1.06, Ring: 0.98, Pinky: 0.82 };
const OFF = { Index: 0.3, Middle: 0.1, Ring: -0.1, Pinky: -0.3 }; // xòe dọc +Z
const THUMB_SEG = [0.20, 0.17, 0.14]; // đốt cái x handL (mở rộng Bvh [0.20,0.17] cho 4 đốt Mixamo)

const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const scl = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const len = a => Math.hypot(a[0], a[1], a[2]);
const norm = a => scl(a, 1 / (len(a) || 1));
const D2R = Math.PI / 180;
// Rodrigues: xoay v quanh trục đơn vị k một góc deg
function rotAxis(v, k, deg) {
  const t = deg * D2R, c = Math.cos(t), s = Math.sin(t);
  const kx = cross(k, v);
  return add(add(scl(v, c), scl(kx, s)), scl(k, dot(k, v) * (1 - c)));
}
const r6 = v => +v.toFixed(6);

function fingerWorld(side) {
  const sg = side === 'L' ? 1 : -1;
  const wrist = WRIST[side];
  const up = scl(norm(cross(FZ, D)), sg);       // (+-1,0,0): hướng mu bàn tay
  const curlAx = norm(cross(D, up));            // L:(0,0,1) R:(0,0,-1)
  const out = {};
  // Ngón II–V: MCP = wrist + d*0.46*handL + fz*(off*0.28*handL)
  for (const fn of ['Index', 'Middle', 'Ring', 'Pinky']) {
    const mcp = add(add(wrist, scl(D, HAND_L * 0.46)), scl(FZ, HAND_L * OFF[fn] * 0.7 * 0.4));
    const seg = SEG.map(x => x * HAND_L * LK[fn]);
    let q = mcp.slice(), dir = D.slice();
    const pts = [mcp];
    for (let i = 0; i < 3; i++) {
      dir = rotAxis(dir, curlAx, -CURL[i]);
      q = add(q, scl(dir, seg[i]));
      pts.push(q.slice());
    }
    // pts[0]=MCP(1), pts[1]=(2), pts[2]=(3), pts[3]=tip(4)
    out[fn] = pts;
  }
  // Ngón cái: gốc = wrist + d*0.12*handL + fz*0.18*handL + up*(-0.04*handL)
  const base = add(add(add(wrist, scl(D, HAND_L * 0.12)), scl(FZ, HAND_L * 0.18)), scl(up, -0.04 * HAND_L));
  const td0 = norm(add(add(scl(D, 0.55), scl(FZ, 0.75)), scl(up, -0.2)));
  const thAx = norm(cross(td0, up));
  const tseg = THUMB_SEG.map(x => x * HAND_L);
  let q = base.slice(), tdir = td0.slice();
  const tpts = [base];
  let cum = 0;
  for (let i = 0; i < 3; i++) {
    cum += THUMB_CURL[i];
    tdir = rotAxis(td0, thAx, -cum);
    q = add(q, scl(tdir, tseg[i]));
    tpts.push(q.slice());
  }
  out.Thumb = tpts;
  return out;
}

const result = {};
for (const side of ['L', 'R']) {
  const fw = fingerWorld(side);
  const wrist = WRIST[side];
  result[side] = {};
  for (const fn of ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky']) {
    const pts = fw[fn];
    // local = world - world của cha (cha của đốt 1 là Hand; đốt sau cha là đốt trước;
    // rest rotation identity nên local = hiệu world)
    const parents = [wrist, pts[0], pts[1], pts[2]];
    result[side][fn] = pts.map((p, i) => ({
      world: p.map(r6),
      local: sub(p, parents[i]).map(r6),
      len: i < 3 ? r6(len(sub(pts[i + 1], p))) : 0.01,
    }));
  }
}
console.log(JSON.stringify(result, null, 1));
// Đối chiếu nhanh: độ dài tay (cổ tay -> đầu ngón giữa), đối xứng L/R
for (const side of ['L', 'R']) {
  const tip = result[side].Middle[3].world;
  console.log(side, 'wrist->middleTip m =', r6(len(sub(tip, WRIST[side]))),
    '| indexTip y =', result[side].Index[3].world[1],
    '| thumbBase =', JSON.stringify(result[side].Thumb[0].world));
}
const symErr = Math.max(...['Thumb', 'Index', 'Middle', 'Ring', 'Pinky'].flatMap(fn =>
  [0, 1, 2, 3].map(i => Math.abs(result.L[fn][i].world[0] + result.R[fn][i].world[0])
    + Math.abs(result.L[fn][i].world[1] - result.R[fn][i].world[1])
    + Math.abs(result.L[fn][i].world[2] - result.R[fn][i].world[2]))));
console.log('max L/R symmetry err (m) =', r6(symErr));
