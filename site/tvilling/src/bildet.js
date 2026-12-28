/* ---- The picture: one dot for each row. A new picture only gives the dots new places, so the same dot moves. ---- */
let cone = null,
  coneId = null,
  spin = 0,
  whirl = 0,
  turn = null;
const ensure = (r) => {
    let p = pos.get(r.id);
    if (!p) {
      p = { x: W / 2 + (Math.random() - 0.5) * W * 0.5, y: H / 2 + (Math.random() - 0.5) * 40, a: 0, r: 2 };
      pos.set(r.id, p);
    }
    return p;
  },
  put = (r, x, y, rad) => {
    const p = ensure(r);
    p.fx = p.x;
    p.fy = p.y;
    p.fa = p.a;
    p.fr = p.r;
    p.tx = x;
    p.ty = y;
    p.ta = 1;
    p.tr = rad;
    p.on = 1;
    p.row = r;
    p.cone = null;
  };
