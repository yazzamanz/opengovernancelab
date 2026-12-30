/* The frame of the window */
let WS = [],
  WN = null,
  tab = () => {};
async function openWin(x) {
  if (sideOn() && !openWin.big) return side(specOf(x), 1);
  openWin.big = 0;
  const s = specOf(x),
    d = $("dlg");
  if (!d.open) WS = [];
  else if (WN) WN.keep = { tab: WN.tab, top: d.querySelector("#wm")?.scrollTop || 0 };
  await drawWin(s, 1);
}
async function drawWin(s, push, back) {
  const d = $("dlg"),
    me = (drawWin.n = (drawWin.n || 0) + 1);
  d.className = "big";
  d.style.setProperty(
    "--k",
    "var(--" +
      ({
        law: s.k?.[0] === "l" ? "law" : "reg",
        svc: "svc",
        svcid: "svc",
        form: "form",
        formid: "form",
        feil: "dep",
        bill: "svc",
        sol: "sol",
        lab: "guide",
      }[s.t] || "accent") +
      ")",
  );
  d.setAttribute("aria-label", "Alle detaljer");
  if (!d.open || !d.querySelector("#wm"))
    d.replaceChildren(
      el(
        "div",
        { class: "wh" },
        el("p", { class: "soft", role: "status" }, "Henter detaljene …"),
        el("button", { type: "button", class: "btn", onclick: () => d.close() }, "Lukk"),
      ),
    );
  if (!d.open) d.showModal();
  let v;
  try {
    v = await WT2[s.t](s);
  } catch (e) {
    console.error(e);
    if (me === drawWin.n)
      d.replaceChildren(
        el(
          "div",
          { class: "wh" },
          el("p", {}, "Detaljene kom ikke fram."),
          el("button", { type: "button", class: "pri", onclick: () => drawWin(s, push, back) }, "Prøv igjen"),
          el("button", { type: "button", class: "btn", onclick: () => d.close() }, "Lukk"),
        ),
      );
    return;
  }
  if (me !== drawWin.n || !d.open) return;
  const T3 = v.tabs.filter(Boolean),
    nav = el("div", { id: "wt", role: "group", "aria-label": "Deler" }),
    main = el(
      "div",
      { id: "wm", tabindex: "0", role: "region", "aria-label": "Innhold" },
      T3.map((t) => el("section", { "data-w": t[0], "aria-label": t[1] }, t[3])),
    ),
    st = el("span", { role: "status", class: "soft" });
  if (push) WS.push(s);
  WN = s;
  tab = (id) => {
    const t = T3.find((q) => q[0] === id) || T3[0];
    s.tab = t[0];
    [...main.children].forEach((c) => (c.hidden = c.dataset.w !== t[0]));
    nav.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.w === t[0]));
    main.scrollTop = 0;
  };
  nav.append(
    ...T3.map((t) =>
      el(
        "button",
        { type: "button", "data-w": t[0], onclick: () => tab(t[0]) },
        el("span", {}, t[1]),
        t[2] ? el("small", {}, nf(t[2])) : null,
      ),
    ),
  );
  const why = v.r && v.A === A ? whyOf(v.r) : [],
    go = (v.go || []).filter((g) => g && (g[2] !== undefined || g.length === 2) && surf(g[1])),
    onMap = v.r?.places && v.A && surf("tvillingen").rows.includes(v.r);
  const save = el(
    "div",
    { class: "dlm" },
    el("button", { type: "button", class: "btn", onclick: () => getAll(v, main, st, "md") }, "Last ned alt"),
    el("button", { type: "button", class: "btn", onclick: () => getAll(v, main, st, "json") }, "Last ned data"),
  );
  d.replaceChildren(
    el(
      "header",
      { class: "wh" },
      WS.length > 1
        ? el(
            "button",
            {
              type: "button",
              class: "btn",
              onclick: () => {
                WS.pop();
                const p = WS[WS.length - 1];
                drawWin(p, 0, 1);
              },
            },
            "← Tilbake",
          )
        : null,
      el(
        "div",
        { class: "wn" },
        el("p", { class: "soft" }, v.type),
        el("div", { class: "aih" }, v.ai ? kib(v.ai[1], v.ai[2] || undefined, v.ai[3]) : null, el("h2", {}, v.name)),
        v.sub ? el("p", { class: "soft" }, v.sub) : null,
      ),
      el("button", { type: "button", class: "btn", onclick: () => d.close() }, "Lukk"),
    ),
    el(
      "div",
      { class: "wa" },
      v.src ? el("a", { class: "pri", href: v.src[0], target: "_blank", rel: "noopener" }, v.src[1] + " ↗") : null,
      (v.more || [])
        .filter(Boolean)
        .filter((m) => m[0] !== v.src?.[0])
        .map((m) => out(m[0], m[1])),
      save,
      st,
    ),
    ...[helpNow(v.r?.e?.id)].filter(Boolean),
    el(
      "div",
      { class: "wb" },
      el(
        "aside",
        {},
        nav,
        el(
          "div",
          { class: "wf" },
          factList(v.facts || []),
          why.length
            ? el(
                "div",
                { class: "aib in" },
                el("div", { class: "aih" }, kib(), el("h3", {}, "Hvorfor se på denne")),
                el(
                  "ul",
                  {},
                  why.map((w) => el("li", {}, ...w)),
                ),
              )
            : null,
          go.length || onMap
            ? el(
                "div",
                { class: "wg" },
                el("h3", {}, "Gå til"),
                go.map((g) => el("button", { type: "button", class: "btn", onclick: () => toSurf(g[1], g[2]) }, g[0])),
                onMap ? el("button", { type: "button", class: "btn", onclick: () => toSurf("tvillingen", v.r, 1) }, "Vis på kartet") : null,
              )
            : null,
        ),
      ),
      main,
    ),
  );
  tab(back && s.keep ? s.keep.tab : s.tab);
  if (back && s.keep) main.scrollTop = s.keep.top;
  else if (v.at) v.at();
  d.querySelector(".wh h2").setAttribute("tabindex", "-1");
  d.querySelector(".wh h2").focus({ preventScroll: true });
}
/* To another work surface, with the same thing chosen there */
function toSurf(id, r, map) {
  $("dlg").close();
  if ($("rpro")?.hidden === false) protoShut(); // the window was opened from a prototype, and the reader goes on to another surface
  const go = () => {
    if (!r) return;
    const o = A.rows.find((q) => q.id === r.id) || A.rows.find((q) => q.name === r.name);
    if (!o) return;
    if (!vis.includes(o)) {
      S.cf = {};
      S.area = S.only = S.place = "";
      S.q = "";
      S.dep = "";
      S.focus = new Set();
      S.kinds = new Set(A.kinds.map((_, i) => i));
      rail();
      bar();
      apply();
    }
    sel = null;
    choose(o);
    if (map) {
      S.view = A.views.findIndex((q) => q[1] === "map");
      S.gm = "own";
      rail();
      layout();
      mark();
      wake();
    }
  };
  if (A.id === id) go();
  else {
    addEventListener("hashchange", () => setTimeout(go, 60), { once: true });
    location.hash = id;
  }
}
/* Everything in the window as one text file, or as data. Section texts not yet opened are fetched first. */
function toMd(n) {
  if (n.nodeType === 3) return n.data;
  if (n.nodeType !== 1 || (["BUTTON", "SELECT", "INPUT", "IFRAME", "svg"].includes(n.tagName) && !n.classList.contains("lnk"))) return "";
  const k = [...n.childNodes].map(toMd).join(""),
    t = n.tagName;
  if (t === "A") return "[" + k.replace(" ↗", "") + "](" + n.href + ")";
  if (t === "H3") return "\n\n### " + k + "\n\n";
  if (t === "H4" || t === "SUMMARY") return "\n\n#### " + k + "\n\n";
  if (t === "LI") return "- " + k.trim() + "\n";
  if (t === "BLOCKQUOTE") return "\n> " + k + "\n\n";
  if (t === "DT") return "- " + k + ": ";
  if (t === "DD") return k + "\n";
  if (t === "DEL") return "~~" + k + "~~";
  if (t === "MARK" || t === "B") return k;
  return ["P", "DIV", "SECTION", "ARTICLE", "UL", "DL", "DETAILS"].includes(t) ? k + "\n" : k;
}
async function saveFile(name, text, st) {
  const d = window.claude?.use
    ? await Promise.race([window.claude.use("downloads"), new Promise((r) => setTimeout(() => r(null), 4000))])
    : null;
  if (!d) {
    // an ordinary page: the file is made here, in the browser, and nothing is sent
    const u = URL.createObjectURL(new Blob([text], { type: name.endsWith(".json") ? "application/json" : "text/plain;charset=utf-8" }));
    el("a", { href: u, download: name }).click();
    setTimeout(() => URL.revokeObjectURL(u), 60000);
    st.textContent = "Lastet ned.";
    return;
  }
  try {
    await d.save({ filename: name, data: text });
    st.textContent = "Lastet ned.";
  } catch {
    st.textContent = "Filen ble ikke lagret.";
  }
}
async function getAll(v, main, st, as) {
  st.textContent = "Samler alt …";
  const refs = [...main.querySelectorAll("details.ref")].map((d) => LATE.get(d)).filter(Boolean);
  for (let i = 0; i < refs.length; i += 6) await Promise.all(refs.slice(i, i + 6).map((f) => f()));
  const name = slug(v.name).slice(0, 60) || "detaljer",
    links = [
      ...new Set(
        [
          v.src?.[0],
          ...(v.more || []).filter(Boolean).map((m) => m[0]),
          ...[...main.querySelectorAll("a[href^=http]")].map((a) => a.href),
        ].filter(Boolean),
      ),
    ],
    hd = "Hentet fra forvaltningstvilling.no. " + readOn(A.src);
  if (as === "json") {
    const ut = {};
    main.querySelectorAll("details.ref").forEach((d) => {
      const p = d.querySelector(".par");
      if (p) ut[d.querySelector("summary b").textContent] = [...p.querySelectorAll(":scope>p")].map((z) => z.textContent).join("\n");
    });
    return saveFile(
      name + ".json",
      JSON.stringify(
        {
          navn: v.name,
          type: v.type,
          laget_av_ki: !!v.ai,
          ...(v.ai ? { ki: v.ai[1] + " " + kiWords(v.ai[2] || undefined, v.ai[3]) } : {}),
          om: hd,
          fakta: Object.fromEntries((v.facts || []).filter((f) => f[1] != null)),
          ...v.raw,
          ...(Object.keys(ut).length ? { lovtekster: ut } : {}),
          lenker: links,
        },
        null,
        1,
      ),
      st,
    );
  }
  return saveFile(
    name + ".md",
    (
      "# " +
      v.name +
      "\n\n" +
      v.type +
      ". " +
      hd +
      (v.ai ? "\n\n" + v.ai[1] + " " + kiWords(v.ai[2] || undefined, v.ai[3]) + "." : "") +
      "\n\n" +
      (v.facts || [])
        .filter((f) => f[1] != null)
        .map((f) => "- " + f[0] + ": " + f[1])
        .join("\n") +
      [...main.children].map((c) => "\n\n## " + c.getAttribute("aria-label") + "\n\n" + [...c.childNodes].map(toMd).join("")).join("") +
      "\n\n## Alle lenker\n\n" +
      links.map((u) => "- " + u).join("\n") +
      "\n"
    ).replace(/\n{3,}/g, "\n\n"),
    st,
  );
}
