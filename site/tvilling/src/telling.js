/* ---- which surfaces are opened (issue #839) ----
   The same counter as the portal's (portal/src/counter.js has the rules, netlify/lib/teller.mjs what is kept). Only the name of the surface is sent.
   No kommune: here it is the one the reader has chosen, and that stays in the browser. Nor which ministry, improvement or selection it is. */
const SURFACE_NAMES = [
    "tvillingen", "landet", "borgerreisen", "lover", "lovendringer", "stortinget", "feil", "forenkling", "forbedring", "forbedring-sak", "prototyper", "lovlab",
    "tjenester", "skjemaer", "losninger", "forvaltningen", "departement", "administrasjon", "kommune", "krav", "min", "utvalg", "simnorge",
  ],
  countedAs = (id) =>
    id === "departement"
      ? "forvaltningen"
      : id.startsWith("dep-")
        ? "departement"
        : id.startsWith("sak-")
          ? "forbedring-sak"
          : id.startsWith("alt-")
            ? "utvalg"
            : id,
  saidNo = () => {
    try {
      return !!localStorage.getItem("lovgraf.ikke-tell");
    } catch {
      return !!saidNo.now; // a browser that keeps nothing: the answer holds for this visit
    }
  },
  tellView = viewCounter(saidNo),
  tellSurface = (id) => {
    const page = countedAs(id);
    if (SURFACE_NAMES.includes(page)) tellView({ page: "ny/" + page });
  };
/* The reader's own no, the same one as under "Personvern" on the portal */
function omCount() {
  const says = el("p", { role: "status" }),
    box = el("input", {
      type: "checkbox",
      checked: saidNo(),
      onchange: () => {
        saidNo.now = box.checked;
        try {
          if (box.checked) localStorage.setItem("lovgraf.ikke-tell", "ja");
          else localStorage.removeItem("lovgraf.ikke-tell");
        } catch {}
        says.textContent = box.checked ? "Sidene du åpner i denne nettleseren, telles ikke." : "Sidene du åpner i denne nettleseren, telles.";
      },
    });
  return el("div", {}, el("p", {}, el("label", {}, box, " Ikke tell sidene jeg åpner i denne nettleseren")), says);
}
