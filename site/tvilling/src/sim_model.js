/* SIM Norge's model, from site/portal/src/sim_model.js, unchanged apart from left-out comments */
const simModel = (() => {
  const START = 2026,
    END = 2060,
    YEARS = END - START,
    OLDEST = 105,
    FISH_AGES = 13;
  const TERMS = [2027, 2030, 2034, 2038, 2042, 2046, 2050, 2054]; // the first full budget after each Storting election; the first is now
  const STEPS = {
    oil: 0.25,
    power: 0.2,
    industry: 0.2,
    climate: 0.1,
    farm: 0.25,
    fish: 0.5,
    catch: 0.05,
    tollFood: 1,
    tollGoods: 1,
    tollInput: 1,
    protect: 0.5,
    tax: 0.5,
    pension: 0.5,
    tech: 0.1,
    migration: 0.1,
    robot: 0.1,
    auto: 0.5,
    office: 0.25,
    open: 1,
    aid: 0.1,
    own: 0.1,
    health: 0.1,
    school: 0.1,
  };
  const EVENTS = { robots: "robot", office: "office", energy: "power", medicine: "health", school: "school", prices: null };
  const STRENGTH = { min: 0.5, max: 1.5, step: 0.25 },
    SPREAD = { min: 1, max: 20, step: 1 },
    FIRST_EVENT = 2028;
  const WORLDS = {
    ai_none: { ai: "world_ai_none" },
    ai_much: { ai: "world_ai_much" },
    oil_low: { oilPrice: "world_oil_low" },
    trade_war: { trade: "world_war_toll", growth: "world_war_growth" },
    warmer: { heat: "world_heat" },
  };
  const TAXES = ["vat", "tax_people", "employers", "social_security", "tax_companies", "fees"];
  const INCOME = [...TAXES, "returns", "other", "fund", "over", "unpaid"],
    SPENDING = ["kom", "hosp", "pens", "sick", "def", "edu", "road", "rest", "new"];
  const clip = (x) => Math.max(0, Math.min(100, x)),
    mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
  const strict = (held, what) =>
    new Proxy(held, {
      get(o, k) {
        if (typeof k === "string" && !Number.isFinite(o[k])) throw new Error(`SIM Norge mangler ${what} «${k}»`);
        return o[k];
      },
    });
  const dice = (seed) => {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };

  function make(data) {
    const V = strict(Object.fromEntries(data.figures.map((f) => [f.key, f.value])), "tallet"),
      A = strict(Object.fromEntries(data.assumptions.flatMap((a) => a.values.map((v) => [v.key, v.value]))), "antakelsen");
    const { ages: people, weather, fish } = data,
      B = Object.fromEntries(data.budget.groups.map((g) => [g.id, [g.before, g.now]]));
    const WORLD = {
      oilPrice: A.oil_price_later,
      ret: A.fund_return,
      growth: V.growth_per_hour,
      trade: 0,
      heat: 1,
      births: 1,
      ai: A.ai_delivers,
      events: {},
    };
    const worlds = Object.fromEntries(
      Object.entries(WORLDS).map(([id, moves]) => [id, Object.fromEntries(Object.entries(moves).map(([k, key]) => [k, A[key]]))]),
    );
    const LEVERS = Object.fromEntries(
      Object.entries(STEPS).map(([k, step]) => [k, { min: A["least_" + k], max: A["most_" + k], step, most: A["term_" + k] }]),
    );
    const today = Object.fromEntries(Object.keys(LEVERS).map((k) => [k, A["start_" + k]]));
    const base = () => TERMS.map((y) => ({ ...today, ...(y >= A.later_from ? { power: A.later_power, industry: A.later_industry } : {}) }));
    const shape = (a) => (a < 62 ? A.work_55 : a < 67 ? A.work_62 - A.work_fall * (a - 62) : a < 70 ? A.work_67 : A.work_70);
    const scaled = (from, to, share) => {
      let n = 0,
        w = 0;
      for (let a = from; a <= to; a++) {
        n += people.start[a];
        w += people.start[a] * shape(a);
      }
      return (share * n) / w / 100;
    };
    const older = scaled(55, 66, V["at_work_55-66"]),
      oldest = scaled(67, 74, V["at_work_67-74"]);
    const atWork = (age, later = 0) => {
      const a = age - (age >= 60 ? Math.min(later, age - 60) : 0);
      if (a < 15 || a >= 75) return 0;
      if (a < 20) return V["at_work_15-19"] / 100;
      if (a < 25) return V["at_work_20-24"] / 100;
      if (a < 40) return V["at_work_25-39"] / 100;
      if (a < 55) return V["at_work_40-54"] / 100;
      return shape(a) * (a < 67 ? older : oldest);
    };
    const careNeed = (age) => (age < 67 ? 1 : age < 80 ? A.care_67 : A.care_80);
    const spawners = (n, s) => {
      let b = 0;
      for (let i = 0; i < FISH_AGES; i++) b += n[i] * s.weight[i] * s.mature[i];
      return b;
    };
    const allowed = (b, s) => {
      const r = s.rule;
      if (b >= s.safe)
        return (
          r.pressure +
          (r.rises_to > r.rises_from
            ? (r.highest - r.pressure) * Math.max(0, Math.min(1, (b / s.safe - r.rises_from) / (r.rises_to - r.rises_from)))
            : 0)
        );
      return r.lowest ? r.lowest + (r.pressure - r.lowest) * Math.max(0, (b - s.danger) / (s.safe - s.danger)) : (r.pressure * b) / s.safe;
    };
    function sea(k, n, b, press, young) {
      const s = fish[k],
        F = Math.min(A.fish_press_most, allowed(b, s) * press),
        next = new Array(FISH_AGES).fill(0);
      let landed = 0;
      for (let i = 0; i < FISH_AGES; i++) {
        const f = F * s.caught[i],
          z = f + s.death,
          left = Math.exp(-z);
        landed += ((n[i] * s.weight[i] * f) / z) * (1 - left);
        next[Math.min(FISH_AGES - 1, i + 1)] += n[i] * left;
      }
      next[0] = young * Math.min(1, b / s.danger);
      return [next, landed];
    }
    const agreed = Object.fromEntries(
      Object.entries(fish).map(([k, s]) => {
        let n = s.start;
        return [
          k,
          s.quotas.map((quota, t) => {
            const b = spawners(n, s);
            let low = 0,
              high = 5;
            for (let i = 0; i < 30; i++) {
              const m = (low + high) / 2;
              if (sea(k, n, b, m, 0)[1] < quota) low = m;
              else high = m;
            }
            n = sea(k, n, b, low, s.young_next[t])[0];
            return low;
          }),
        ];
      }),
    );
    function luck(seed) {
      const tool = A.luck_most / 2;
      if (!seed)
        return {
          years: Array.from({ length: YEARS }, () => ({ oil: 0, fund: 0, water: 1, growth: 0, grain: 1, damage: 1, cod: -1, her: -1 })),
          tech: tool,
          drift: 0,
          sea: 0,
          robot: tool,
          auto: tool,
          office: tool,
          open: (A.luck_most - A.luck_harm) / 2,
          health: tool,
          own: tool,
          school: (A.luck_school - A.luck_harm) / 2,
        };
      const r = dice(seed * 7919 + 13),
        normal = () => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
      const pick = (list) => Math.floor(r() * list.length),
        years = [];
      const nc = fish.cod.young,
        nh = fish.her.young;
      let oil = 0,
        spread = 0,
        i = pick(weather.water),
        a = pick(nc),
        b = pick(nh);
      for (let t = 0; t < YEARS; t++) {
        oil = A.oil_memory * oil + A.oil_swing * normal();
        spread = A.oil_memory ** 2 * spread + A.oil_swing ** 2;
        i = r() < A.weather_break ? pick(weather.water) : (i + 1) % weather.water.length; // the same real year for rivers and grain
        a = r() < A.fish_break ? pick(nc) : (a + 1) % nc.length;
        b = r() < A.fish_break ? pick(nh) : (b + 1) % nh.length;
        years.push({
          oil: t ? oil - spread / 2 : 0,
          fund: (normal() * V.fund_swing) / 100,
          water: weather.water[i],
          growth: (normal() * A.growth_swing) / 100,
          grain: weather.grain[i],
          damage: Math.exp(A.damage_swing * normal() - A.damage_swing ** 2 / 2),
          cod: a,
          her: b,
        });
      }
      return {
        years,
        tech: A.luck_most * r(),
        drift: normal() * A.growth_drift,
        sea: normal() * A.fish_warming,
        robot: A.luck_most * r(),
        auto: A.luck_most * r(),
        office: A.luck_most * r(),
        open: (A.luck_most + A.luck_harm) * r() - A.luck_harm,
        health: A.luck_most * r(),
        own: A.luck_most * r(),
        school: (A.luck_school + A.luck_harm) * r() - A.luck_harm,
      };
    }
    const drilled = (t) =>
      t < data.oil.forecast.length ? data.oil.forecast[t] : data.oil.forecast.at(-1) * Math.exp(-fall * (t - data.oil.forecast.length + 1));
    const ends = 2050 - START - data.oil.forecast.length + 1,
      fall = Math.log(data.oil.forecast.at(-1) / (V.oil_2025 * V.oil_middle_2050)) / ends;
    const wait = Math.round(A.field_wait),
      down = Math.log(V.oil_middle_2050 / V.oil_low_2050) / (2050 - 2027),
      up = Math.log(V.oil_high_2050 / V.oil_middle_2050) / Math.max(1, 2050 - TERMS[0] - wait);
    const between = (h, low, middle, high) => (h < 1 ? low + (middle - low) * h : middle + (high - middle) * (h - 1)); // low, middle and high world emissions

    let deficit0 = B.fund[1] / V.prices_2027,
      reference = null,
      room0 = 1,
      each0 = 1;
    const come = (e, key, y) =>
      !e || y < e.year
        ? 0
        : key === "prices"
          ? y < e.year + e.spread
            ? e.strength
            : 0
          : e.strength * Math.min(1, (y - e.year + 1) / e.spread);
    const ready = (key, L) =>
      A.event_unready + (1 - A.event_unready) * Math.min(1, L[EVENTS[key]] / (A.event_ready * LEVERS[EVENTS[key]].max));
    function run(plan, world, seed) {
      const W = { ...WORLD, ...world },
        Q = luck(seed),
        out = [],
        learnt = [],
        first = {};
      let p = people.start.slice(),
        fund = V.fund,
        each = 1,
        more = 1,
        S = V.power_made,
        U = V.power_used,
        farm = 1,
        farmed = 1,
        gases = V.gases_rest,
        save = 1,
        built = 0,
        atSea = 0,
        industry = 0,
        shift = 0;
      let extra = 0,
        newcomers = 0,
        wall = 0,
        hands = 0,
        done = 0,
        moved = 0,
        saveCare = 1,
        saveHospital = 1,
        own = 0;
      let cutting = 0,
        it = A.it_bill,
        triedCare = 1,
        triedHospital = 1,
        machines = 0; // what cuts beyond today's pace cost a year, the bill for IT, the work left if every tool did as chosen, and the machines for Norwegian AI
      const sought = [];
      let extraPower = 0; // power an energy breakthrough has given so far, TWh a year
      const stock = { cod: fish.cod.start.slice(), her: fish.her.start.slice() };
      for (let t = 0; t <= YEARS; t++) {
        const y = START + t,
          q = Q.years[Math.min(t, YEARS - 1)],
          term = TERMS.reduce((n, from, i) => (y >= from ? i : n), -1),
          set = term >= 0,
          L = set ? plan[term] : today;
        let all = 0,
          work = 0,
          care = 0,
          old = 0,
          young = 0,
          grown = 0,
          v80 = 0;
        if (t) shift += Math.max(-A.pension_pace, Math.min(A.pension_pace, L.pension - shift));
        for (let a = 0; a <= OLDEST; a++) {
          const n = p[a];
          all += n;
          work += n * atWork(a, shift);
          care += n * careNeed(a);
          if (a >= 67) old += n;
          if (a >= 80) v80 += n;
          if (a < 20) young += n;
          if (a >= 20 && a < 67) grown += n;
        }
        if (newcomers > 0) work -= A.newcomers_out * newcomers;
        if (!t) Object.assign(first, { all, work, care, old, young, grown });
        const tax = set ? L.tax : 0,
          tF = set ? L.tollFood / 100 : 0,
          tG = set ? L.tollGoods / 100 : 0,
          tI = set ? L.tollInput / 100 : 0;
        const hit = Object.fromEntries(Object.keys(EVENTS).map((k) => [k, come(W.events[k], k, y)])),
          got = Object.fromEntries(Object.entries(hit).map(([k, n]) => [k, EVENTS[k] && n ? n * ready(k, L) : n]));
        const cheaper = A.event_power_price * hit.energy,
          dearer0 = A.event_rate * hit.prices,
          lifted = (A.event_robot_value / 100) * got.robots;
        const more0 = A.event_power * got.energy - extraPower;
        extraPower += more0;
        S += more0;
        U += more0 * A.event_power_used;
        industry += more0 * A.event_power_used;
        const pay = each * (1 + A.event_robot_pay * lifted),
          offices = done + (1 - done) * Math.min(1, (A.event_office / 100) * got.office); // wages follow only a part of what the machines make
        const kept0 = save * (1 - Math.min(1, (A.event_robot_care / 100) * got.robots));
        const drugs =
          got.medicine *
            A.event_drugs *
            (W.events.medicine && W.events.medicine.patented && y < W.events.medicine.year + A.event_patent
              ? 1
              : 1 - A.event_open_cut / 100) +
          (W.events.medicine && !W.events.medicine.patented ? A.event_trials * hit.medicine : 0);
        const labour = (work / first.work) * (1 - (A.work_tax * tax) / A.work_tax_keep),
          short = Math.max(0, U - S);
        const warm = (t / A.climate_years) * between(W.heat, V.warming_low, V.warming_middle, V.warming_high); // degrees warmer than in 2026
        const now = {};
        for (const k of ["cod", "her"]) {
          const s = fish[k],
            b = spawners(stock[k], s),
            arrive = (s.young_next[t] || (q[k] < 0 ? s.usual : s.young[q[k]])) * Math.max(A.fish_young_least, 1 + Q.sea * warm);
          const [next, landed] = sea(k, stock[k], b, agreed[k][t] || (set ? L.catch : today.catch), arrive);
          stock[k] = next;
          now[k] = { b, landed, worth: (landed / s.landed_2025) ** A.fish_price };
        }
        const wild = V.wild + V.cod * (now.cod.worth - 1) + V.herring * (now.her.worth - 1);
        const answer = (tG * V.bought_goods + tI * V.bought_input) / (V.bought_goods + V.bought_input),
          against = (set ? W.trade / 100 : 0) + answer;
        const keep = Math.exp(-A.duty_theirs * against),
          keepFish = Math.exp(-A.duty_theirs * (against + A.duty_fish * tF)),
          bought = (x) => Math.exp(-A.duty_ours * x);
        const dearer =
          (A.duty_ours / 2) * (tF * tF * V.bought_food + tG * tG * V.bought_goods + A.duty_input * tI * tI * V.bought_input) +
          A.duty_food_cost * tF;
        const lost = (A.sale_lost * (V.sold_land * (1 - keep) + (V.sold_farmed + V.sold_wild) * (1 - keepFish)) + dearer) / V.value_2026;
        const sea0 = A.farmed_value * (farmed - 1);
        const gdp =
          V.value_2026 * labour * each * (1 + lifted) * (1 - (A.event_rate_gdp / 100) * dearer0) * (1 - lost - A.short_cost * short) +
          industry * A.industry_value +
          sea0 +
          wild -
          V.wild;
        const pop = all / first.all,
          careNow = (care / first.care) * kept0 * (1 - Math.min(1, (A.event_health / 100) * got.medicine));
        const pens = ((V.spent_pensions * old) / first.old) * pay ** A.pension_wages * A.pension_age ** t * (1 - A.pension_later * shift);
        const spend =
          pens +
          ((V.spent_sickness * grown) / first.grown) * pay +
          ((V.spent_young * young) / first.young) * pay +
          V.spent_care * careNow * pay +
          V.spent_rest * pop * pay;
        if (!t) first.tax = (spend - deficit0) / gdp;
        const grow = gdp / V.value_2026;
        const damage =
          V.damage *
          (set ? q.damage : 1) *
          each ** A.damage_wealth *
          (1 + A.damage_warm * warm) *
          (1 - A.protect_most * (1 - Math.exp(-wall / V.protect_all)));
        const tools = set
            ? (A.tool_care * 100 * (2 - triedCare - triedHospital) +
                A.tool_office * offices +
                A.tool_office_start * L.office ** 2 +
                A.tool_school * L.school ** 2) *
              (1 - A.own_tools * own)
            : 0,
          bill = it + tools;
        const openCut = A.open_cut * moved * Q.open * bill,
          openPay = set ? ((A.open_move * L.open) / 100) * it : 0,
          freedPay = A.office_leaves * A.office_work * offices * pop * pay;
        const costs = set
          ? A.tonne_public * cutting +
            tools -
            openCut +
            openPay -
            freedPay +
            A.robot_cost * L.robot ** 2 +
            (L.own - today.own) +
            L.auto +
            V.aid * (L.aid - 1) * grow +
            A.farm_cost * Math.max(0, farm - 1) +
            extra * A.newcomer_cost +
            L.protect +
            damage -
            V.damage +
            drugs +
            A.event_robot_cost * got.robots +
            A.event_school_cost * got.school +
            A.event_power_public * cheaper * S +
            A.sea_power * atSea
          : 0;
        const duty = (V.bought_food * tF * bought(tF) + V.bought_goods * tG * bought(tG) + V.bought_input * tI * bought(tI)) * grow,
          sale = A.power_sale * (S - V.power_made);
        const deficit = t ? spend + costs - (first.tax + tax / 100) * gdp - duty - sale : B.fund[0] / V.prices_2026;
        const oil = drilled(t) * more,
          price =
            (t < 3
              ? V["oil_price_" + y]
              : (W.oilPrice - Math.max(0, W.oilPrice - A.event_oil_price) * Math.min(1, hit.energy)) * A.dollar) * Math.exp(q.oil);
        const flow = (n, kr) => Math.max(0, ((n * A.oil_income) / 1000) * (kr - A.oil_floor));
        const cash = !t
          ? V.oil_cash_2026 / V.prices_2026
          : t === 1
            ? ((B.oil[1] / V.prices_2027) * flow(oil, price)) / flow(drilled(1), V.oil_price_2027)
            : flow(oil, price);
        const supply = S + V.power_water * (q.water - 1),
          bal = S - U,
          dry = bal - V.power_water * A.dry_year;
        const off = q.grain - 1,
          harvest = 1 + off * (off < 0 ? 1 + A.harvest_warm * warm : 1);
        const food =
          (V.food * farm * (1 + A.harvest_food * (harvest - 1))) / pop + A.duty_food_most * (1 - Math.exp(-tF / A.duty_food_half));
        const air =
          V.gases_oil * (oil / V.oil_2025) ** A.gases_oil_follow +
          V.gases_farms * (1 - A.gases_farm_follow + A.gases_farm_follow * farm) * A.gases_farm_fall ** t +
          gases;
        const share = ((V.care_work_years * careNow) / (V.work_years * labour)) * 100,
          most = A.care_most + A.care_most_rise * t; // the share of all work that care takes
        const unpaid = Math.max(0, deficit - cash - fund); // an empty fund means cuts that people feel
        const room =
          ((gdp * (1 - first.tax - tax / 100) - duty - unpaid - (1 - A.tonne_public) * cutting - (damage - V.damage) + cheaper * U) *
            (1 - (A.event_squeeze / 100) * hit.prices)) /
          pop;
        const xOil = (V.sold_oil * oil * price) / (V.oil_2025 * V.oil_price_2025),
          xFish = (V.sold_farmed * farmed + (V.sold_wild * wild) / V.wild) * keepFish;
        const xLand = (V.sold_land * grow + industry * A.industry_sold) * keep,
          xPow = (V.sold_power * Math.max(0, bal)) / (V.power_made - V.power_used),
          sell = xOil + xFish + xLand + xPow;
        const buy = (V.bought_food * bought(tF) + V.bought_goods * bought(tG) + V.bought_input * bought(tI) + V.bought_other) * grow;
        out.push({
          y,
          ages: p, // how many there are of each age, for the picture of people in the services (sim_people.js)
          pop: all,
          old,
          v80,
          wa: grown,
          per80: grown / v80,
          gdp,
          gdpc: (gdp * 1e6) / all,
          room: (room * 1e6) / first.all,
          fund,
          fundpp: (fund * 1e3) / all,
          deficit,
          cash,
          draw: fund ? (deficit / fund) * 100 : null, // null: the fund is empty

          gap: ((deficit - (A.fund_return / 100) * fund) / gdp) * 100,
          unpaid: (unpaid / gdp) * 100,
          oil,
          oilP: price,
          S,
          U,
          bal,
          supply: supply - U,
          dry,
          em: air,
          cutEm: (1 - air / V.gases_1990) * 100,
          food,
          harv: harvest,
          share,
          short: Math.max(0, share - hands - most),
          hands,
          shift,
          careFte: V.care_work_years * careNow,
          tech: save,
          freed: ((V.care_work_years * care) / first.care) * (1 - kept0) + A.office_jobs * offices * pop,
          interest: (A.event_debt * dearer0) / 100,
          own,
          dig: bill - openCut + openPay,
          cod: now.cod.b / 1e3,
          codC: now.cod.landed / 1e3,
          codS: now.cod.b / fish.cod.safe,
          her: now.her.b / 1e3,
          herC: now.her.landed / 1e3,
          herS: now.her.b / fish.her.safe,
          wild,
          farm,
          fish: farmed,
          built,
          warm,
          dmg: damage,
          dmgS: (damage / gdp) * 1e3,
          sell,
          buy,
          trade: sell - buy,
          sellO: sell - xOil,
          xOil,
          xFish,
          xLand,
          xPow,
          duties: duty,
          open: 1 / (1 + against + tF * A.duty_closed),
          aid: set ? L.aid : 1,
          drives: {
            pens,
            sick: grown * pay,
            hosp: careNow * pay,
            edu: young * pay,
            pop: pop * pay,
            gdp,
            costs,
            duty,
            extra: (tax / 100) * gdp + sale,
          },
        });
        if (t === YEARS) break;
        const rain = ((V.power_water / 100) * between(W.heat, V.water_low, V.water_middle, V.water_high)) / A.climate_years; // more water in the rivers each year, TWh
        fund = Math.max(0, fund * (1 + W.ret / 100 + q.fund) + cash - deficit);
        each *=
          1 +
          (W.growth +
            Q.drift +
            (W.ai - A.ai_delivers) * A.ai_growth +
            (set
              ? A.auto_growth * (1 - Math.exp(-L.auto / A.auto_money)) * Q.auto * (1 + A.own_lift * own * Q.own) +
                (learnt[t - A.school_wait] || 0) +
                A.event_adults * got.school
              : 0)) /
            100 +
          q.growth;
        const ai = W.ai / A.ai_delivers,
          run = set ? L : today;
        it *= 1 + (t < A.it_fast ? A.it_growth : W.growth / 100);
        triedCare *= 1 - run.tech / 100;
        triedHospital *= 1 - run.health / 100;
        if (set) {
          sought.push(Math.max(0, L.oil - 1));
          more *= Math.exp((sought[sought.length - 1 - wait] || 0) * up - Math.max(0, 1 - L.oil) * down); // a new field takes years, and letting one go takes none
          S += L.power + rain;
          built += L.power;
          atSea += Math.max(0, L.power - A.power_land);
          wall += L.protect;
          industry += L.industry; // what does not fit on land is built at sea
          cutting +=
            ((Math.max(0, L.climate - today.climate) * gases) / 100) *
            Math.min(
              A.tonne_most,
              A.tonne_price *
                (1 - Math.min(1, (A.event_tonne / 100) * got.energy)) *
                (1 + Math.max(0, L.climate - today.climate) / A.tonne_faster) *
                (V.gases_rest / gases) ** A.tonne_dearer,
            );
          const kept = machines * (1 - 1 / A.own_life) + L.own - today.own; // machines wear out, so the power they use levels off
          U +=
            L.industry +
            ((Math.max(0, L.climate - today.climate) * gases) / 100) * A.tonne_power +
            A.auto_power * L.auto +
            A.own_power * (kept - machines);
          machines = kept;
          farm = Math.min(A.farm_most, farm * (1 + L.farm / 100));
          farmed *= 1 + L.fish / 100;
          gases *= 1 - L.climate / 100;
          own += A.own_pace * (Math.max(0, 1 - Math.exp(-(L.own - today.own) / A.own_money)) - own); // shared models take years to build and to spread
          const lift = 1 + A.own_lift * own * Q.own;
          learnt[t] = (learnt[t - 1] || 0) + A.school_growth * L.school * Q.school + A.event_pupils * got.school; // felt later, when the pupils are at work
          saveCare *= 1 - (L.tech * Q.tech * ai * lift * (1 - saveCare > V.care_known / 100 ? W.ai : 1)) / 100; // past what known tools can do, it takes tools nobody has yet
          saveHospital *= 1 - (L.health * Q.health * ai * lift) / 100;
          hands = Math.min(A.robot_most, hands + A.robot_hands * L.robot * Q.robot);
          done = Math.min(A.office_most, done + (L.office * Q.office * ai * lift) / 100);
          moved = Math.min(A.open_most, moved + L.open / 100);
        } else {
          S += L.power + rain;
          built += L.power;
          U += L.industry;
          industry += L.industry;
          gases *= 1 - L.climate / 100;
          farm *= 1 + L.farm / 100;
          farmed *= 1 + L.fish / 100;
          saveCare *= 1 - (L.tech * Q.tech * ai) / 100;
          saveHospital *= 1 - (L.health * Q.health * ai) / 100;
        }
        save = 1 - A.hospital_part * (1 - saveHospital) - A.care_part * (1 - saveCare); // hospitals and the kommuner's care are two parts of the work; no tool is put to use in the rest
        const M = set ? L.migration : 1,
          lives = people.lives[t],
          moves = people.moves[t],
          next = new Array(OLDEST + 1);
        const lived = (a) => 1 - (1 - lives[a]) * (1 - Math.min(1, (A.event_deaths / 100) * got.medicine));
        let parents = 0;
        for (let a = 20; a < 45; a++) parents += p[a]; // the same ages as the births in the data are counted by (simulator.of), so this is form and not a guess
        next[0] = parents * people.births[t] * W.births;
        extra = 0;
        for (let a = 0; a < OLDEST; a++) {
          next[a + 1] = Math.max(0, p[a] * lived(a) + moves[a] * M);
          extra += moves[a] * (M - 1);
        }
        next[OLDEST] = (p[OLDEST - 1] + p[OLDEST]) * lived(OLDEST - 1);
        p = next;
        newcomers += extra;
        extra = Math.max(0, extra) / 1e3;
      }
      return out;
    }
    const needsOf = (a) => ({
      care: clip(((A.goal_care_none - a.share + a.hands) / A.goal_care_span) * 100 - A.goal_care_short * a.short),
      food: clip((a.food - A.goal_food_none) * A.goal_food_each),
      power: clip(A.goal_power_even + a.dry * A.goal_power_each),
      money: clip((a.room / room0 - A.goal_money_none) * A.goal_money_each - A.goal_money_later * a.shift),
      safety: clip(100 - a.dmgS * A.goal_safety_each),
    });
    const parts = (...held) => {
      let left = 1,
        sum = 0;
      for (const [score, part = left] of held) {
        sum += part * score;
        left -= part;
      }
      return sum;
    }; // the last one counts for what is left
    const GOALS = {
      needs: (a) => {
        const n = Object.values(needsOf(a));
        return parts([Math.min(...n), A.goal_weakest], [mean(n)]);
      }, // a guarantee is no better than its weakest part
      resources: (a) =>
        parts(
          [clip((a.fundpp / A.goal_fund_full) * 100 - A.goal_gap_each * Math.max(0, a.gap)), A.goal_fund_part],
          [50 * (Math.min(1, a.codS) + Math.min(1, a.herS))],
        ),
      environment: (a) =>
        parts(
          [clip(((a.cutEm - A.goal_cut_none) / A.goal_cut_span) * 100), A.goal_cut_part],
          [clip(100 - a.built * A.goal_built_each - (a.fish - 1) * A.goal_farmed_each)],
        ),
      trade: (a) =>
        parts(
          [clip(((a.sellO / a.gdp) * 100 - A.goal_sold_none) * A.goal_sold_each), A.goal_sold_part],
          [clip(100 - (1 - a.open) * A.goal_open_each), A.goal_open_part],
          [clip(a.aid * A.goal_aid_each)],
        ),
      value: (a) =>
        parts(
          [clip(((a.gdpc / each0 - A.goal_value_none) / A.goal_growth_span) * 100), A.goal_growth_part],
          [clip(((a.room / room0 - A.goal_value_none) / A.goal_room_span) * 100)],
        ),
    };
    const goals = (path) =>
      Object.fromEntries(Object.entries(GOALS).map(([k, of]) => [k, parts([of(path[YEARS]), A.goal_end], [mean(path.slice(2).map(of))])]));
    function budget(a) {
      const o = {},
        d = a.drives,
        r = reference,
        price = V.prices_2027;
      if (a.y === START) return { ...Object.fromEntries(Object.entries(B).map(([k, v]) => [k, v[0]])), new: 0, over: 0, unpaid: 0 };
      const g = d.gdp / r.gdp,
        more = (d.extra - r.extra) * price,
        taxes = TAXES.reduce((x, k) => x + B[k][1], 0);
      for (const k of TAXES) o[k] = B[k][1] * g + (more * B[k][1]) / taxes;
      o.fees += (d.duty - r.duty) * price;
      o.returns = B.returns[1] * g;
      o.other = B.other[1] * g;
      o.oil = a.cash * price;
      o.unpaid = (a.unpaid / 100) * d.gdp * price;
      o.over = Math.max(0, (a.gap / 100) * d.gdp * price - o.unpaid);
      o.fund = a.deficit * price - o.unpaid - o.over;
      if (Math.abs(o.fund) < 1e-6) o.fund = 0; // rounding is not money
      for (const k of ["pens", "sick", "hosp", "edu"]) o[k] = (B[k][1] * d[k]) / r[k];
      for (const k of ["def", "road", "rest"]) o[k] = (B[k][1] * d.pop) / r.pop;
      o.new = Math.max(0, d.costs - r.costs) * price;
      o.kom = INCOME.reduce((x, k) => x + o[k], 0) - SPENDING.reduce((x, k) => x + (k === "kom" ? 0 : o[k]), 0);
      return o;
    }
    const trial = run(base(), {}, 0);
    deficit0 += ((B.fund[1] / V.prices_2027 - trial[1].deficit) * trial[0].gdp) / trial[1].gdp;
    const course = run(base(), {}, 0);
    reference = course[1].drives;
    room0 = course[0].room;
    each0 = course[0].gdpc;
    const same = (x, y) => Math.abs(x - y) < 1e-9;
    function reach(plan, term, key) {
      const L = LEVERS[key],
        from = term ? plan[term - 1][key] : today[key];
      return [Math.max(L.min, from - L.most), Math.min(L.max, from + L.most)].map((x) => +x.toFixed(2));
    }
    function codeOf(plan) {
      const start = base(),
        parts = Object.keys(LEVERS)
          .filter((k) => plan.some((t, i) => !same(t[k], start[i][k])))
          .map(
            (k) => k + "=" + (plan.every((t) => same(t[k], plan[0][k])) ? [plan[0]] : plan).map((t) => String(+t[k].toFixed(2))).join("_"),
          );
      return "n1:" + parts.join(",");
    }
    function planOf(code) {
      const found = /^n1:([A-Za-z0-9=._,-]*)$/.exec(String(code || "").trim());
      if (!found) return null;
      const plan = base();
      for (const part of found[1].split(",").filter(Boolean)) {
        const [key, said] = part.split("="),
          n = (said || "").split("_");
        if (!Object.hasOwn(LEVERS, key) || (n.length !== 1 && n.length !== TERMS.length) || n.some((x) => !/^-?\d+(\.\d+)?$/.test(x)))
          return null;
        plan.forEach((t, i) => {
          t[key] = Number(n.length === 1 ? n[0] : n[i]);
        });
        plan.forEach((t, i) => {
          const [low, high] = reach(plan, i, key);
          t[key] = Math.max(low, Math.min(high, t[key]));
        });
      }
      return plan;
    }
    const eventsCode = (events) =>
      Object.keys(EVENTS)
        .filter((k) => events[k])
        .map((k) => {
          const e = events[k];
          return k + "=" + [e.year, e.strength, e.spread, ...(e.patented ? [1] : [])].join("_");
        })
        .join(",");
    function eventsOf(code) {
      const found = {},
        within = (n, { min, max, step }) => Math.max(min, Math.min(max, Math.round(n / step) * step));
      for (const part of String(code || "")
        .replace(/^e:/, "")
        .split(",")
        .filter(Boolean)) {
        const m = /^([a-z]+)=(\d{4})_(\d(?:\.\d+)?)_(\d{1,2})(_1)?$/.exec(part);
        if (!m || !Object.hasOwn(EVENTS, m[1])) return null;
        found[m[1]] = {
          year: Math.max(FIRST_EVENT, Math.min(END - 1, +m[2])),
          strength: within(+m[3], STRENGTH),
          spread: within(+m[4], SPREAD),
          ...(m[5] && m[1] === "medicine" ? { patented: true } : {}),
        };
      }
      return found;
    }
    function prepared(plan, key) {
      const lever = EVENTS[key],
        next = plan.map((t) => ({ ...t }));
      if (lever)
        next.forEach((t, i) => {
          const [low, high] = reach(next, i, lever);
          t[lever] = Math.max(low, Math.min(high, Math.max(t[lever], +(A.event_ready * LEVERS[lever].max).toFixed(2))));
        });
      return next;
    }

    const nominal = (y) => (1 + A.price_growth / 100) ** (y - 2027); // what one krone in 2027 money is called in a later year
    return {
      LEVERS,
      nominal,
      eventsCode,
      eventsOf,
      prepared,
      run,
      base,
      today,
      WORLD,
      worlds,
      goals,
      needsOf,
      budget,
      atWork,
      careNeed,
      spawners,
      allowed,
      reach,
      codeOf,
      planOf,
    };
  }
  return {
    make,
    EVENTS,
    WORLDS,
    STRENGTH,
    SPREAD,
    FIRST_EVENT,
    START,
    END,
    YEARS,
    TERMS,
    CHOICES: Object.keys(STEPS),
    INCOME,
    SPENDING,
    TAXES,
  };
})();
