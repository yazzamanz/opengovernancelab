/* ---- The picture and the table under it move together. What is pressed in the picture is found again in the table: a thing that is a row is marked and brought into view,
   and a thing that is not a row (a ministry, a square, a service on the journey) leaves the rows that belong to it. The rest of the picture keeps what it shows, so this is
   not a filter: it holds for the picture it was made in, stands in words over the table and is taken away there.
   `how` says what was pressed, for a ministry or a service, so that a shared or saved view can find the same rows again (issue #1323). PKW is such a choice that waits
   for the table of its surface. ---- */
let PK = null,
  PKW = null;
const pkNow = () => (PK && PK.a === A.id && PK.v === S.view ? PK : null),
  /* The rows the table shows now */
  tabRows = () => {
    const p = pkNow();
    return p?.ids ? vis.filter((r) => p.ids.has(r.id)) : vis;
  },
  rowOn = (r) => (pkNow()?.mark ? PK.mark === r.id : sel === r);
/* While the timeline plays, the table under a pointer stands still. A press is an answer the reader waits for, so it is drawn all the same. */
function drawRows() {
  table.id = "";
  table();
}
function pkOff() {
  PKW = null;
  if (!PK) return;
  PK = null;
  shown = 60;
  pills();
  drawRows();
}
/* `rows`: what belongs to the thing that was pressed. With none of them in the table, the table stays as it is. */
function pkSet(w, rows, how) {
  const has = new Set(vis),
    L = rows.filter((r) => has.has(r));
  if (!L.length || L.length === vis.length) return pkOff();
  PK = { a: A.id, v: S.view, w, ids: new Set(L.map((r) => r.id)), how };
  shown = 60;
  pills();
  drawRows();
  $("rows").scrollTop = 0;
}
/* The row is marked, and the table is moved to it when it is out of sight. The page itself does not move. */
function seeRow(r, mark) {
  const p = pkNow();
  if (p?.ids && !p.ids.has(r.id)) pkOff();
  if (!mark && PK) delete PK.mark;
  if (mark) {
    PK = { ...(pkNow() || { a: A.id, v: S.view }), mark: r.id };
    if (!PK.ids) pills();
  }
  const i = tabRows().indexOf(r);
  if (i < 0) return;
  if (i >= shown) {
    shown = i + 20;
    drawRows();
  }
  const R = $("rows"),
    T = [...R.querySelectorAll("tbody tr")];
  T.forEach((t) => t.classList.toggle("on", t.dataset.id === (mark ? r.id : sel?.id)));
  const t = T[i],
    top = R.querySelector("thead")?.offsetHeight || 0;
  if (!t) return;
  const y = t.offsetTop - R.scrollTop;
  if (y < top || y + t.offsetHeight > R.clientHeight) R.scrollTop = Math.max(0, t.offsetTop - top - 4);
}
/* The row a window is about, when the surface has it */
function rowOf(q) {
  if (!q) return null;
  const at = A.rows.find((r) => r === q || (q.id != null && r.id === q.id));
  if (at) return at;
  const s = specOf(q);
  if (s.t === "row" || s.k == null) return null;
  return A.rows.find((r) => {
    const x = specOf(r);
    return x.t === s.t && x.k === s.k;
  });
}
/* What people use, as a school or a hospital: the laws that hold it up, and on the journey the events it is used in */
function rowsOfUse(v) {
  const L = new Set((HOLDS[v.id] || []).map((l) => "l" + l));
  return A.rows.filter((r) => {
    if (r.liv != null) return LIV[r.liv].use === v.id;
    const q = specOf(r);
    return q.t === "law" && L.has(q.k);
  });
}
/* A press on the picture that does not choose a row by itself */
function pkFrom(r) {
  if (!r) return;
  if (r.dep != null && r.ghost && String(r.id).startsWith("st"))
    return pkPut({ d: r.dep < 0 ? "-" : DEP[r.dep] });
  const v = r.lag?.k === "folk" && FOLK?.s.find((q) => q.n === r.lag.name);
  if (v) return pkPut({ u: v.n });
  const x = rowOf(r.win || (r.ghost ? null : r));
  if (x) seeRow(x, 1);
  else if (pkNow()?.ids) pkOff(); // it has no row here, and the rows of what was pressed before are not its own
}
/* The rows of a ministry or a service pressed in the picture, from what a view carries. False while the service figures are still on their way. */
function pkPut(p) {
  let w, rows;
  // A name this build does not have (a ministry renamed or split) chooses nothing; it is not the rows without a ministry (QA, #1429)
  const i = typeof p?.d !== "string" ? -2 : p.d === "-" ? -1 : DEP.includes(p.d) ? DEP.indexOf(p.d) : -2;
  if (i > -2) {
    w = depName(i).replace(/departementet$/, "dep.");
    rows = A.rows.filter((x) => x.dep === i);
  } else if (typeof p?.u === "string") {
    if (!FOLK || FOLK.wait) return false;
    const v = FOLK.s.find((q) => q.n === p.u);
    if (v) [w, rows] = [v.n, rowsOfUse(v)];
  }
  PKW = null;
  if (!rows) return false;
  pkSet(w, rows, p);
  return !!pkNow()?.ids;
}
/* The words of the choice, for the files, the download window and a shared link */
const pkW = () => (pkNow()?.ids ? "Fra bildet: " + PK.w : null);
/* The journey: where one stands is found in the table */
let PKN = null;
function pkNode(id) {
  if (!id) return pkOff();
  if (PKN?.rows !== A.rows) {
    PKN = { rows: A.rows, at: new Map() };
    for (const r of A.rows) {
      const n = nodeId(r);
      if (n) PKN.at.set(n, [...(PKN.at.get(n) || []), r]);
    }
  }
  const own = PKN.at.get(id);
  if (own) {
    if (pkNow()?.ids) pkOff();
    return own.length > 1 ? pkSet(nodeN(id), own) : seeRow(own[0], 1);
  }
  const L = new Set(id[0] === "q" && A.id === "borgerreisen" ? [] : RV.direct.flatMap((x) => PKN.at.get(x.id) || []));
  // A law or a service is not tied to an event itself, but the event leads to it
  if (id[0] === "q" && A.id === "borgerreisen") {
    // A person stands in a part of life, and the events are those that part can meet
    const a = PERS[+id.slice(1)][1],
      p = SEG.findIndex((x) => a >= x[2] && a <= x[3]);
    for (const r of A.rows) if (r.liv != null && phasesOf(LIV[r.liv]).includes(p)) L.add(r);
  } else if (!L.size && A.id === "borgerreisen")
    for (const r of A.rows) {
      const f = r.liv != null && evFlow(r.liv),
        n = +id.slice(1);
      if (f && ((id[0] === "s" && f.K.includes(n)) || (id[0] === "d" && f.law.includes(n)))) L.add(r);
    }
  pkSet(nodeN(id) + (id[0] === "q" ? ", tenkt person" : ""), [...L]);
}
