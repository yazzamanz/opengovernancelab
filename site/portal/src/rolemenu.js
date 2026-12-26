// ---- the menu "Rolle" in the header ---------------------------------------------------------------------------------
// One button with an icon opens the roles, each with an icon of its own, and one press chooses (the owner, 26 Dec 2026). It
// took the place of the select "Vis som" and keeps its id. The button's value is the role that is chosen, and it sends
// "change" when the reader has chosen, as the select did. Every role is named in words; an icon never stands for one alone,
// but on a phone, where the button is the icon and its name is given to a screen reader.
const ROLE_ICONS = {   // drawn for this page, one line each on a field of 24 by 24
  "": "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8M4.5 20.5c.6-4 3.6-6 7.5-6s6.9 2 7.5 6",
  kommuneleder: "M4 20.5h16M6 20.5V11l6-4 6 4v9.5M12 7V3h4v2.2h-4M10 20.5v-5h4v5",
  folkevalgt: "M4 12.5h16v8H4zM9 12.5l-1.5-6 7-2.5 2.2 8.5M8.5 16h7",
  departement: "M3.5 9.5 12 4l8.5 5.5zM6 9.5v8M10 9.5v8M14 9.5v8M18 9.5v8M3.5 20.5h17M4.5 17.5h15",
  utreder: "M12 20.5H5.5v-17h8l4 4v2M13.5 3.5v4h4M8.5 11h3M8.5 14.5h2M16 18.5a3 3 0 1 0 0-6 3 3 0 0 0 0 6M18.2 17.7l2.8 2.8",
  horingsinstans: "M4 4.5h16V16h-9l-4.5 4v-4H4zM8 8.5h8M8 12h5",
  storting: "M5 10h14l-1.5 4h-11zM9 14v6.5M15 14v6.5M7 20.5h10M12 10V6M12 6a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3",
  naering: "M3.5 8h17v11.5h-17zM9 8V5h6v3M3.5 13h17M12 12v2.5",
  jurist: "M12 4v16.5M8 20.5h8M5 6.5h14M5 6.5l-2.5 7h5zM19 6.5l-2.5 7h5zM2.5 13.5a2.5 2.5 0 0 0 5 0M16.5 13.5a2.5 2.5 0 0 0 5 0",
  skjemaeier: "M6 5h12v15.5H6zM9.5 3.5h5v3h-5zM9 11h6M9 14.5h6",
};
function roleIcon(key) {
  const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg"), line = document.createElementNS(ns, "path");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("class", "roleicon"); svg.setAttribute("aria-hidden", "true");
  line.setAttribute("d", ROLE_ICONS[key] || ROLE_ICONS[""]); svg.append(line);
  return svg;
}
// The button says the role that is chosen. Called wherever the choice is made, also from the front page and "Slett alt".
function showRole(key) {
  const button = document.getElementById("vis-som"), name = ROLES[key] ? ROLES[key].name : "";
  button.value = name ? key : "";
  button.setAttribute("aria-label", "Rolle: " + (name || "alle"));
  button.replaceChildren(roleIcon(name ? key : ""), el("span", { class: "rolename" }, name || "Rolle"), el("span", { class: "chevron", "aria-hidden": "true" }));
}
{
  const button = document.getElementById("vis-som"), menu = document.getElementById("rolle-meny"), box = button.parentElement;
  const item = (key, name) => { const b = el("button", { type: "button", role: "menuitemradio", tabindex: "-1", "data-role": key }, roleIcon(key), el("span", {}, name)); b.addEventListener("click", () => choose(key)); return b; };
  const items = [item("", "Alle"), ...Object.entries(ROLES).map(([key, r]) => item(key, r.name))];
  menu.append(...items);
  const open = (on, at) => {
    menu.hidden = !on; button.setAttribute("aria-expanded", String(on));
    if (!on) return;
    for (const i of items) i.setAttribute("aria-checked", String(i.getAttribute("data-role") === button.value));
    menu.classList.remove("end");
    if (menu.getBoundingClientRect().right > document.documentElement.clientWidth - 8) menu.classList.add("end");   // it opens to the left where the screen ends
    (at || items.find(i => i.getAttribute("aria-checked") === "true") || items[0]).focus({ preventScroll: true });
  };
  const choose = key => { open(false); showRole(key); button.focus({ preventScroll: true }); button.dispatchEvent(new Event("change", { bubbles: true })); };
  showRole(lens());
  button.addEventListener("click", () => open(menu.hidden));
  button.addEventListener("keydown", event => { if (event.key === "ArrowDown" || event.key === "ArrowUp") { event.preventDefault(); open(true, event.key === "ArrowUp" ? items[items.length - 1] : null); } });
  button.addEventListener("change", () => { showRole(button.value); keep.set("rolle", button.value); if (location.hash.replace(/^#/, "") === "") route(); else location.hash = ""; });
  menu.addEventListener("keydown", event => {
    const at = items.indexOf(document.activeElement), go = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: items.length - 1 }[event.key];
    if (go !== undefined) { event.preventDefault(); items[(go + items.length) % items.length].focus(); return; }
    if (event.key === "Tab") { open(false); button.focus(); return; }   // the key then goes on from the button
    if (event.key.length === 1 && /\p{L}/u.test(event.key) && !event.ctrlKey && !event.metaKey && !event.altKey) {   // a letter goes to the next role that begins with it
      const next = [...items.slice(at + 1), ...items.slice(0, at + 1)].find(i => i.textContent.toLowerCase().startsWith(event.key.toLowerCase())); if (next) next.focus(); }
  });
  // Escape closes this menu alone, and not the phone's menu around it.
  box.addEventListener("keydown", event => { if (event.key === "Escape" && !menu.hidden) { event.stopPropagation(); open(false); button.focus(); } });
  document.addEventListener("pointerdown", event => { if (!menu.hidden && !box.contains(event.target)) open(false); });
  box.addEventListener("focusout", event => { if (!menu.hidden && event.relatedTarget && !box.contains(event.relatedTarget)) open(false); });
}
