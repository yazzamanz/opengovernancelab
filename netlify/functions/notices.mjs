// Looks through the cases somebody asked to be told about, and sends what is new (issue #609). Runs every hour on the published
// site. netlify/lib/notices.mjs says what it does and what it never does.
import { kitOf } from "../lib/kit.mjs";
import { expire, round } from "../lib/notices.mjs";

export default async (request, context) => {
  const kit = await kitOf(process.env, context);
  if (!kit) return;
  if (!kit.on) { console.log("notices off", JSON.stringify(await expire(kit))); return; }
  // The commit the site was built from, written by scripts/netlify_build.sh. Without it nothing is said to be live.
  const deployed = await fetch(kit.site + "/data/deployed.json").then(r => (r.ok ? r.json() : null)).then(said => (/^[0-9a-f]{40}$/.test(said?.commit) ? said.commit : null)).catch(() => null);
  console.log("notices", JSON.stringify(await round({ ...kit, deployed, until: Date.now() + 20000 })));   // counts only
};
export const config = { schedule: "@hourly" };
