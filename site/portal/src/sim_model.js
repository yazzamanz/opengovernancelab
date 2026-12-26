// SIM Norge: Norway one year at a time, from 1 January 2026 to 1 January 2060. A model for trying choices, not a forecast.
// The numbers it reckons with come in with the data (simulator.json): `figures` are read or reckoned from sources, `assumptions` are guesses
// a language model wrote, each with its reason. A number the data lacks stops the model. What stands here in the code is the form of each
// reckoning and the game's own rules, in TERMS and LEVERS.
// The reckoning touches no page: tests/test_simulator.py runs it in node.
const simModel = (() => {
  const START = 2026, END = 2060, YEARS = END - START, OLDEST = 105, FISH_AGES = 13;
  const TERMS = [2027, 2030, 2034, 2038, 2042, 2046, 2050, 2054];   // the first full budget after each Storting election; the first is now
  // The game's own rules: how far each choice can go, its steps, and the most it can change from one term to the next. Where each starts is in the data.
  const LEVERS = {
    oil: { min: 0, max: 2, step: .25, most: 1 }, power: { min: 0, max: 6, step: .2, most: 2 }, industry: { min: 0, max: 5, step: .2, most: 2 },
    climate: { min: 0, max: 8, step: .5, most: 2.5 }, farm: { min: -1, max: 3, step: .25, most: 1 }, fish: { min: 0, max: 5, step: .5, most: 2 },
    catch: { min: .6, max: 1.8, step: .05, most: .3 }, tollFood: { min: 0, max: 40, step: 1, most: 10 }, tollGoods: { min: 0, max: 25, step: 1, most: 5 },
    tollInput: { min: 0, max: 25, step: 1, most: 5 }, protect: { min: 0, max: 6, step: .5, most: 2 }, tax: { min: -6, max: 10, step: .5, most: 2 },
    pension: { min: 0, max: 4, step: .5, most: 1.5 }, tech: { min: 0, max: 1.5, step: .1, most: .5 }, migration: { min: 0, max: 2, step: .1, most: .5 },
    robot: { min: 0, max: 1.5, step: .1, most: .5 }, auto: { min: 0, max: 10, step: .5, most: 3 }, office: { min: 0, max: 3, step: .25, most: 1 },
    open: { min: 0, max: 10, step: 1, most: 4 }, aid: { min: 0, max: 2, step: .1, most: .4 }, own: { min: 0, max: 5, step: .1, most: 1.5 },
    health: { min: 0, max: 1.5, step: .1, most: .5 }, school: { min: 0, max: 2, step: .1, most: .7 },
  };
  const TAXES = ["vat", "tax_people", "employers", "social_security", "tax_companies", "fees"];
  const INCOME = [...TAXES, "returns", "other", "fund"], SPENDING = ["kom", "hosp", "pens", "sick", "def", "edu", "road", "rest", "new"];
  const clip = x => Math.max(0, Math.min(100, x)), mean = a => a.reduce((x, y) => x + y, 0) / a.length;
  const strict = (held, what) => new Proxy(held, { get(o, k) {
    if (typeof k === "string" && !Number.isFinite(o[k])) throw new Error(`SIM Norge mangler ${what} «${k}»`);
    return o[k];
  } });
  // The same seed gives the same luck, so two readers with one address see one future.
  const dice = seed => { let a = seed >>> 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };

  function make(data) {
    const V = strict(Object.fromEntries(data.figures.map(f => [f.key, f.value])), "tallet"), A = strict(Object.fromEntries(data.assumptions.flatMap(a => a.values.map(v => [v.key, v.value]))), "antakelsen");
    const { ages: people, weather, fish } = data, B = Object.fromEntries(data.budget.groups.map(g => [g.id, [g.before, g.now]]));
    const WORLD = { oilPrice: A.oil_price_later, ret: A.fund_return, growth: V.growth_per_hour, trade: 0, heat: 1, births: 1, ai: A.ai_delivers };
    const today = Object.fromEntries(Object.keys(LEVERS).map(k => [k, A["start_" + k]]));
    const base = () => TERMS.map(y => ({ ...today, ...(y >= 2038 ? { power: A.later_power, industry: A.later_industry } : {}) }));

    // --- people ---------------------------------------------------------------------------------------------------------
    // The share at work at each age. SSB gives it for six groups; how it falls within the two oldest is assumed and scaled to SSB's share.
    const shape = a => a < 62 ? A.work_55 : a < 67 ? A.work_62 - A.work_fall * (a - 62) : a < 70 ? A.work_67 : A.work_70;
    const scaled = (from, to, share) => { let n = 0, w = 0; for (let a = from; a <= to; a++) { n += people.start[a]; w += people.start[a] * shape(a); } return share * n / w / 100; };
    const older = scaled(55, 66, V["at_work_55-66"]), oldest = scaled(67, 74, V["at_work_67-74"]);
    const atWork = (age, later = 0) => {
      const a = age - (age >= 60 ? Math.min(later, age - 60) : 0);
      if (a < 15 || a >= 75) return 0;
      if (a < 20) return V["at_work_15-19"] / 100;
      if (a < 25) return V["at_work_20-24"] / 100;
      if (a < 40) return V["at_work_25-39"] / 100;
      if (a < 55) return V["at_work_40-54"] / 100;
      return shape(a) * (a < 67 ? older : oldest);
    };
    const careNeed = age => age < 67 ? 1 : age < 80 ? A.care_67 : A.care_80;

    // --- the sea --------------------------------------------------------------------------------------------------------
    const spawners = (n, s) => { let b = 0; for (let i = 0; i < FISH_AGES; i++) b += n[i] * s.weight[i] * s.mature[i]; return b; };
    // The pressure the agreed management rule allows for the size of the stock.
    const allowed = (b, s) => {
      const r = s.rule;
      if (b >= s.safe) return r.pressure + (r.rises_to > r.rises_from ? (r.highest - r.pressure) * Math.max(0, Math.min(1, (b / s.safe - r.rises_from) / (r.rises_to - r.rises_from))) : 0);
      return r.lowest ? r.lowest + (r.pressure - r.lowest) * Math.max(0, (b - s.danger) / (s.safe - s.danger)) : r.pressure * b / s.safe;
    };
    // One year of fishing, death and growth. Gives the stock a year later and what was landed.
    function sea(k, n, b, press, young) {
      const s = fish[k], F = Math.min(A.fish_press_most, allowed(b, s) * press), next = new Array(FISH_AGES).fill(0);
      let landed = 0;
      for (let i = 0; i < FISH_AGES; i++) {
        const f = F * s.caught[i], z = f + s.death, left = Math.exp(-z);
        landed += n[i] * s.weight[i] * f / z * (1 - left);
        next[Math.min(FISH_AGES - 1, i + 1)] += n[i] * left;
      }
      next[0] = young * Math.min(1, b / s.danger);
      return [next, landed];
    }
    // The quotas for the first years are set already, so find the pressure that lands them.
    const agreed = Object.fromEntries(Object.entries(fish).map(([k, s]) => {
      let n = s.start;
      return [k, s.quotas.map((quota, t) => {
        const b = spawners(n, s);
        let low = 0, high = 5;
        for (let i = 0; i < 30; i++) { const m = (low + high) / 2; if (sea(k, n, b, m, 0)[1] < quota) low = m; else high = m; }
        n = sea(k, n, b, low, s.young_next[t])[0];
        return low;
      })];
    }));

    // --- luck: seed 0 is the middle road, without any --------------------------------------------------------------------
    function luck(seed) {
      const tool = A.luck_most / 2;
      if (!seed) return { years: Array.from({ length: YEARS }, () => ({ oil: 0, fund: 0, water: 1, growth: 0, grain: 1, damage: 1, cod: -1, her: -1 })), tech: tool, drift: 0, sea: 0, robot: tool, auto: tool, office: tool, open: (A.luck_most - A.luck_harm) / 2, health: tool, own: tool, school: (A.luck_school - A.luck_harm) / 2 };
      const r = dice(seed * 7919 + 13), normal = () => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
      const pick = list => Math.floor(r() * list.length), years = [];
      const nc = fish.cod.young, nh = fish.her.young;
      let oil = 0, i = pick(weather.water), a = pick(nc), b = pick(nh);
      for (let t = 0; t < YEARS; t++) {
        oil = A.oil_memory * oil + A.oil_swing * normal();
        i = r() < A.weather_break ? pick(weather.water) : (i + 1) % weather.water.length;   // the same real year for rivers and grain
        a = r() < A.fish_break ? pick(nc) : (a + 1) % nc.length;
        b = r() < A.fish_break ? pick(nh) : (b + 1) % nh.length;
        years.push({ oil: t ? oil : 0, fund: normal() * V.fund_swing / 100, water: weather.water[i], growth: normal() * A.growth_swing / 100, grain: weather.grain[i],
          damage: Math.exp(A.damage_swing * normal() - A.damage_swing ** 2 / 2), cod: a, her: b });
      }
      // How well each tool does in this future. Open source and AI in schools can also do harm.
      return { years, tech: A.luck_most * r(), drift: normal() * A.growth_drift, sea: normal() * A.fish_warming, robot: A.luck_most * r(), auto: A.luck_most * r(), office: A.luck_most * r(), open: (A.luck_most + A.luck_harm) * r() - A.luck_harm,
        health: A.luck_most * r(), own: A.luck_most * r(), school: (A.luck_school + A.luck_harm) * r() - A.luck_harm };
    }

    // Oil and gas a year, million Sm³: the directorate's own forecast as far as it goes, then even down to its middle scenario for 2050.
    const drilled = t => t < data.oil.forecast.length ? data.oil.forecast[t] : data.oil.forecast.at(-1) * Math.exp(-fall * (t - data.oil.forecast.length + 1));
    const ends = 2050 - START - data.oil.forecast.length + 1, fall = Math.log(data.oil.forecast.at(-1) / (V.oil_2025 * V.oil_middle_2050)) / ends;
    const down = Math.log(V.oil_middle_2050 / V.oil_low_2050) / (2050 - 2027), up = Math.log(V.oil_high_2050 / V.oil_middle_2050) / (2050 - A.field_ready);
    const between = (h, low, middle, high) => h < 1 ? low + (middle - low) * h : middle + (high - middle) * (h - 1);   // low, middle and high world emissions

    let deficit0 = B.fund[1] / V.prices_2027, reference = null, room0 = 1, each0 = 1;

    // One path from START to END: `plan` has one set of choices per term, `world` what Norway does not decide.
    function run(plan, world, seed) {
      const W = { ...WORLD, ...world }, Q = luck(seed), out = [], learnt = [], first = {};
      let p = people.start.slice(), fund = V.fund, each = 1, more = 1, S = V.power_made, U = V.power_used, farm = 1, farmed = 1, gases = V.gases_rest, save = 1, built = 0, industry = 0, shift = 0;
      let extra = 0, newcomers = 0, wall = 0, hands = 0, done = 0, moved = 0, saveCare = 1, saveHospital = 1, own = 0;
      const stock = { cod: fish.cod.start.slice(), her: fish.her.start.slice() };
      for (let t = 0; t <= YEARS; t++) {
        const y = START + t, q = Q.years[Math.min(t, YEARS - 1)], term = TERMS.reduce((n, from, i) => y >= from ? i : n, -1), set = term >= 0, L = set ? plan[term] : today;
        // people
        let all = 0, work = 0, care = 0, old = 0, young = 0, grown = 0, v80 = 0;
        if (t) shift += Math.max(-A.pension_pace, Math.min(A.pension_pace, L.pension - shift));
        for (let a = 0; a <= OLDEST; a++) {
          const n = p[a];
          all += n; work += n * atWork(a, shift); care += n * careNeed(a);
          if (a >= 67) old += n; if (a >= 80) v80 += n; if (a < 20) young += n; if (a >= 20 && a < 67) grown += n;
        }
        if (newcomers > 0) work -= A.newcomers_out * newcomers;
        if (!t) Object.assign(first, { all, work, care, old, young, grown });
        const tax = set ? L.tax : 0, tF = set ? L.tollFood / 100 : 0, tG = set ? L.tollGoods / 100 : 0, tI = set ? L.tollInput / 100 : 0;
        const labour = work / first.work * (1 - A.work_tax * tax / A.work_tax_keep), short = Math.max(0, U - S);
        const warm = t / 50 * between(W.heat, V.warming_low, V.warming_middle, V.warming_high);   // degrees warmer than in 2026
        // the sea
        const now = {};
        for (const k of ["cod", "her"]) {
          const s = fish[k], b = spawners(stock[k], s), arrive = (s.young_next[t] || (q[k] < 0 ? s.usual : s.young[q[k]])) * Math.max(A.fish_young_least, 1 + Q.sea * warm);
          const [next, landed] = sea(k, stock[k], b, agreed[k][t] || (set ? L.catch : today.catch), arrive);
          stock[k] = next; now[k] = { b, landed, worth: (landed / s.landed_2025) ** A.fish_price };
        }
        const wild = V.wild + V.cod * (now.cod.worth - 1) + V.herring * (now.her.worth - 1);
        // trade: the duties others set, their answer to ours, and what ours cost at home
        const answer = (tG * V.bought_goods + tI * V.bought_input) / (V.bought_goods + V.bought_input), against = (set ? W.trade / 100 : 0) + answer;
        const keep = Math.exp(-A.duty_theirs * against), keepFish = Math.exp(-A.duty_theirs * (against + A.duty_fish * tF)), bought = x => Math.exp(-A.duty_ours * x);
        const dearer = A.duty_ours / 2 * (tF * tF * V.bought_food + tG * tG * V.bought_goods + A.duty_input * tI * tI * V.bought_input) + A.duty_food_cost * tF;
        const lost = (A.sale_lost * (V.sold_land * (1 - keep) + (V.sold_farmed + V.sold_wild) * (1 - keepFish)) + dearer) / V.value_2026;
        const sea0 = A.farmed_value * (farmed - 1);
        const gdp = V.value_2026 * labour * each * (1 - lost - A.short_cost * short) + industry * A.industry_value + sea0 + wild - V.wild;
        const pop = all / first.all, careNow = care / first.care * save;
        // public money, billion kroner in 2025 prices
        const pens = V.spent_pensions * old / first.old * each ** A.pension_wages * A.pension_age ** t * (1 - A.pension_later * shift);
        const spend = pens + V.spent_sickness * grown / first.grown * each + V.spent_young * young / first.young * each + V.spent_care * careNow * each + V.spent_rest * pop * each;
        if (!t) first.tax = (spend - deficit0) / gdp;
        const cut = set ? L.climate * gases / 100 : 0, grow = gdp / V.value_2026;
        const damage = V.damage * (set ? q.damage : 1) * each ** A.damage_wealth * (1 + A.damage_warm * warm) * (1 - A.protect_most * (1 - Math.exp(-wall / V.protect_all)));
        // digital tools: what they cost to run, and what moving to shared open source does to that bill
        const it = A.it_bill * (1 + A.it_growth) ** t;
        const tools = set ? (A.tool_care * (L.tech ** 2 + L.health ** 2) + A.tool_office * done + A.tool_office_start * L.office ** 2 + A.tool_school * L.school ** 2) * (1 - A.own_tools * own) : 0, bill = it + tools;
        const openCut = A.open_cut * moved * Q.open * bill, openPay = set ? A.open_move * L.open / 100 * it : 0, freedPay = A.office_leaves * A.office_work * done * pop * each;
        const costs = set ? cut * A.tonne_price * (1 + L.climate / A.tonne_faster) * (V.gases_rest / gases) ** A.tonne_dearer + Math.max(0, V.gases_rest - gases) * A.tonne_run + tools - openCut + openPay - freedPay
          + A.robot_cost * L.robot ** 2 + (L.own - today.own) + L.auto + V.aid * (L.aid - 1) * grow + A.farm_cost * Math.max(0, farm - 1) + extra * A.newcomer_cost + L.protect + damage - V.damage : 0;
        const duty = (V.bought_food * tF * bought(tF) + V.bought_goods * tG * bought(tG) + V.bought_input * tI * bought(tI)) * grow, sale = A.power_sale * (S - U - (V.power_made - V.power_used));
        const deficit = t ? spend + costs - (first.tax + tax / 100) * gdp - duty - sale : B.fund[0] / V.prices_2026;
        // oil and gas
        const oil = drilled(t) * more, price = (t < 3 ? V["oil_price_" + y] : W.oilPrice * A.dollar) * Math.exp(q.oil - (seed ? A.oil_shift : 0));
        const flow = (n, kr) => Math.max(0, n * A.oil_income / 1000 * (kr - A.oil_floor));
        const cash = !t ? V.oil_cash_2026 / V.prices_2026 : t === 1 ? B.oil[1] / V.prices_2027 * flow(oil, price) / flow(drilled(1), V.oil_price_2027) : flow(oil, price);
        // power, food and gases
        const supply = S + V.power_water * (q.water - 1), bal = S - U, dry = bal - V.power_water * A.dry_year;
        const off = q.grain - 1, harvest = 1 + off * (off < 0 ? 1 + A.harvest_warm * warm : 1);
        const food = V.food * farm * (1 + A.harvest_food * (harvest - 1)) / pop + A.duty_food_most * (1 - Math.exp(-tF / A.duty_food_half));
        const air = V.gases_oil * (oil / V.oil_2025) ** A.gases_oil_follow + V.gases_farms * (1 - A.gases_farm_follow + A.gases_farm_follow * farm) * A.gases_farm_fall ** t + gases;
        const share = V.care_work_years * careNow / (V.work_years * labour) * 100, most = A.care_most + A.care_most_rise * t;   // the share of all work that care takes
        const unpaid = Math.max(0, deficit - cash - fund);   // an empty fund means cuts that people feel
        const room = (gdp * (1 - first.tax - tax / 100) - duty - unpaid - (damage - V.damage)) / pop;
        const xOil = V.sold_oil * oil * price / (V.oil_2025 * V.oil_price_2025), xFish = (V.sold_farmed * farmed + V.sold_wild * wild / V.wild) * keepFish;
        const xLand = (V.sold_land * grow + industry * A.industry_sold) * keep, xPow = V.sold_power * Math.max(0, bal) / (V.power_made - V.power_used), sell = xOil + xFish + xLand + xPow;
        const buy = (V.bought_food * bought(tF) + V.bought_goods * bought(tG) + V.bought_input * bought(tI) + V.bought_other) * grow;
        out.push({
          y, pop: all, old, v80, wa: grown, per80: grown / v80, gdp, gdpc: gdp * 1e6 / all, room: room * 1e6 / first.all, fund, fundpp: fund * 1e3 / all, deficit, cash, draw: fund ? deficit / fund * 100 : null,   // null: the fund is empty

          gap: (deficit - A.fund_return / 100 * fund) / gdp * 100, unpaid: unpaid / gdp * 100, oil, oilP: price, S, U, bal, supply: supply - U, dry, em: air, cutEm: (1 - air / V.gases_1990) * 100, food, harv: harvest,
          share, short: Math.max(0, share - hands - most), hands, shift, careFte: V.care_work_years * careNow, tech: save, freed: V.care_work_years * care / first.care * (1 - save) + A.office_jobs * done * pop, own, dig: bill - openCut + openPay,
          cod: now.cod.b / 1e3, codC: now.cod.landed / 1e3, codS: now.cod.b / fish.cod.safe, her: now.her.b / 1e3, herC: now.her.landed / 1e3, herS: now.her.b / fish.her.safe, wild, farm, fish: farmed, built,
          warm, dmg: damage, dmgS: damage / gdp * 1e3, sell, buy, trade: sell - buy, sellO: sell - xOil, xOil, xFish, xLand, xPow, duties: duty, open: 1 / (1 + against + tF * A.duty_closed), aid: set ? L.aid : 1,
          drives: { pens, sick: grown * each, hosp: careNow * each, edu: young * each, pop: pop * each, gdp, costs, duty, extra: tax / 100 * gdp + sale },
        });
        if (t === YEARS) break;
        // on to the next year
        const rain = V.power_water / 100 * between(W.heat, V.water_low, V.water_middle, V.water_high) / 50;   // more water in the rivers each year, TWh
        fund = Math.max(0, fund * (1 + W.ret / 100 + q.fund) + cash - deficit);
        each *= 1 + (W.growth + Q.drift + (W.ai - A.ai_delivers) * A.ai_growth + (set ? A.auto_growth * (1 - Math.exp(-L.auto / A.auto_money)) * Q.auto * (1 + A.own_lift * own * Q.own) + (learnt[t - A.school_wait] || 0) : 0)) / 100 + q.growth;
        const ai = W.ai / A.ai_delivers;
        if (set) {
          if (L.oil < 1) more *= Math.exp(-(1 - L.oil) * down); else if (y >= A.field_ready) more *= Math.exp((L.oil - 1) * up);   // a new field takes years
          S += L.power + rain; built += L.power; wall += L.protect; industry += L.industry;
          U += L.industry + Math.max(0, L.climate - today.climate) * gases / 100 * A.tonne_power + A.auto_power * L.auto + A.own_power * (L.own - today.own);
          farm = Math.min(A.farm_most, farm * (1 + L.farm / 100)); farmed *= 1 + L.fish / 100; gases *= 1 - L.climate / 100;
          own += A.own_pace * (Math.max(0, 1 - Math.exp(-(L.own - today.own) / A.own_money)) - own);   // shared models take years to build and to spread
          const lift = 1 + A.own_lift * own * Q.own;
          learnt[t] = (learnt[t - 1] || 0) + A.school_growth * L.school * Q.school;   // felt later, when the pupils are at work
          saveCare *= 1 - L.tech * Q.tech * ai * lift * (1 - saveCare > V.care_known / 100 ? W.ai : 1) / 100;   // past what known tools can do, it takes tools nobody has yet
          saveHospital *= 1 - L.health * Q.health * ai * lift / 100;
          hands += A.robot_hands * L.robot * Q.robot; done = Math.min(A.office_most, done + L.office * Q.office * ai * lift / 100); moved = Math.min(A.open_most, moved + L.open / 100);
        } else {
          S += L.power + rain; built += L.power; U += L.industry; industry += L.industry; gases *= 1 - L.climate / 100; farm *= 1 + L.farm / 100; farmed *= 1 + L.fish / 100;
          saveCare *= 1 - L.tech * Q.tech * ai / 100; saveHospital *= 1 - L.health * Q.health * ai / 100;
        }
        save = (saveCare + saveHospital) / 2;
        const M = set ? L.migration : 1, lives = people.lives[t], moves = people.moves[t], next = new Array(OLDEST + 1);
        let parents = 0;
        for (let a = 20; a < 45; a++) parents += p[a];
        next[0] = parents * people.births[t] * W.births; extra = 0;
        for (let a = 0; a < OLDEST; a++) { next[a + 1] = Math.max(0, p[a] * lives[a] + moves[a] * M); extra += moves[a] * (M - 1); }
        next[OLDEST] = (p[OLDEST - 1] + p[OLDEST]) * lives[OLDEST - 1];
        p = next; newcomers += extra; extra = Math.max(0, extra) / 1e3;
      }
      return out;
    }

    // --- the five goals the owner set on 26 December 2026, 0 to 100 each: half the average of the years from 2028, half where END lands ---
    // How much each thing counts is a choice and not a measurement, so the weights are among the assumptions.
    const needsOf = a => ({
      care: clip((A.goal_care_none - a.share + a.hands) / A.goal_care_span * 100 - A.goal_care_short * a.short), food: clip((a.food - A.goal_food_none) * A.goal_food_each), power: clip(A.goal_power_even + a.dry * A.goal_power_each),
      money: clip((a.room / room0 - A.goal_money_none) * A.goal_money_each - A.goal_money_later * a.shift), safety: clip(100 - a.dmgS * A.goal_safety_each),
    });
    const parts = (...held) => { let left = 1, sum = 0; for (const [score, part = left] of held) { sum += part * score; left -= part; } return sum; };   // the last one counts for what is left
    const GOALS = {
      needs: a => { const n = Object.values(needsOf(a)); return parts([Math.min(...n), A.goal_weakest], [mean(n)]); },   // a guarantee is no better than its weakest part
      resources: a => parts([clip(a.fundpp / A.goal_fund_full * 100 - A.goal_gap_each * Math.max(0, a.gap)), A.goal_fund_part], [50 * (Math.min(1, a.codS) + Math.min(1, a.herS))]),
      environment: a => parts([clip((a.cutEm - A.goal_cut_none) / A.goal_cut_span * 100), A.goal_cut_part], [clip(100 - a.built * A.goal_built_each - (a.fish - 1) * A.goal_farmed_each)]),
      trade: a => parts([clip((a.sellO / a.gdp * 100 - A.goal_sold_none) * A.goal_sold_each), A.goal_sold_part], [clip(100 - (1 - a.open) * A.goal_open_each), A.goal_open_part], [clip(a.aid * A.goal_aid_each)]),
      value: a => parts([clip((a.gdpc / each0 - A.goal_value_none) / A.goal_growth_span * 100), A.goal_growth_part], [clip((a.room / room0 - A.goal_value_none) / A.goal_room_span * 100)]),
    };
    const goals = path => Object.fromEntries(Object.entries(GOALS).map(([k, of]) => [k, parts([of(path[YEARS]), A.goal_end], [mean(path.slice(2).map(of))])]));

    // The state budget in one year of a path, billion kroner in 2027 money. 2026 and, on today's course, 2027 are the adopted budgets themselves. Each part follows what
    // drives it; what kommuner get is what is left, because growth in care and schools beyond the state's own services lands there.
    function budget(a) {
      const o = {}, d = a.drives, r = reference, price = V.prices_2027;
      if (a.y === START) return { ...Object.fromEntries(Object.entries(B).map(([k, v]) => [k, v[0]])), new: 0 };
      const g = d.gdp / r.gdp, more = (d.extra - r.extra) * price, taxes = TAXES.reduce((x, k) => x + B[k][1], 0);
      for (const k of TAXES) o[k] = B[k][1] * g + more * B[k][1] / taxes;
      o.fees += (d.duty - r.duty) * price; o.returns = B.returns[1] * g; o.other = B.other[1] * g; o.fund = a.deficit * price; o.oil = a.cash * price;
      for (const k of ["pens", "sick", "hosp", "edu"]) o[k] = B[k][1] * d[k] / r[k];
      for (const k of ["def", "road", "rest"]) o[k] = B[k][1] * d.pop / r.pop;
      o.new = Math.max(0, d.costs - r.costs) * price;
      o.kom = INCOME.reduce((x, k) => x + o[k], 0) - SPENDING.reduce((x, k) => x + (k === "kom" ? 0 : o[k]), 0);
      return o;
    }

    // Taxes are set once, so that today's course takes from the fund in 2027 what the adopted budget takes.
    const trial = run(base(), {}, 0);
    deficit0 += (B.fund[1] / V.prices_2027 - trial[1].deficit) * trial[0].gdp / trial[1].gdp;
    const course = run(base(), {}, 0);
    reference = course[1].drives; room0 = course[0].room; each0 = course[0].gdpc;
    return { run, base, today, WORLD, goals, needsOf, budget, atWork, careNeed, spawners, allowed };
  }
  return { make, START, END, YEARS, TERMS, LEVERS, INCOME, SPENDING, TAXES };
})();
