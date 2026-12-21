"use strict";

const token = document.querySelector('meta[name="countercurrent-token"]').content;
const startup = document.querySelector("#startup");
const panels = [...document.querySelectorAll("main > section")];
const tabs = [...document.querySelectorAll("[data-panel]")];
const title = value => value.replaceAll(/[_-]/g, " ").replace(/\b\w/g, char => char.toUpperCase());
const percent = value => value == null ? "—" : new Intl.NumberFormat(
  undefined, {style: "percent", maximumFractionDigits: 1}).format(value);

function node(tag, text) {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  return element;
}

function choices(select, items, placeholder) {
  select.replaceChildren();
  if (placeholder !== undefined) select.add(new Option(placeholder, ""));
  for (const [id, label] of items) select.add(new Option(label, id));
}

function showPanel(id) {
  for (const panel of panels) panel.hidden = panel.id !== id;
  for (const tab of tabs) tab.setAttribute("aria-pressed", String(tab.dataset.panel === id));
}

async function request(route, payload) {
  const headers = {"X-Countercurrent-Token": token};
  const options = {headers};
  if (payload !== undefined) {
    headers["Content-Type"] = "application/json";
    options.method = "POST";
    options.body = JSON.stringify(payload);
  }
  const response = await fetch(route, options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "The local request failed.");
  return result;
}

function controls(container) {
  return Object.fromEntries([...container.querySelectorAll("[name]")].map(field => [field.name, field]));
}

function movePicker(fields, species) {
  function refresh() {
    const pokemon = species.get(fields.species_id.value);
    choices(fields.fast_move, (pokemon?.fast || []).map(id => [id, title(id)]), "Choose a move");
    for (const charge of [fields.charge1, fields.charge2]) {
      choices(charge, (pokemon?.charged || []).map(id => [id, title(id)]), "Choose a move");
    }
    if (fields.mega_level) {
      const levels = pokemon?.mega_levels || [];
      fields.mega_level.disabled = levels.length === 0;
      fields.mega_level.closest("label").hidden = levels.length === 0;
      choices(fields.mega_level, levels.map(value => [value, value === 4 ? "4 (Super Max)" : value]),
        "Engine default");
    }
  }
  fields.species_id.addEventListener("change", refresh);
  refresh();
  return refresh;
}

function attach(id, route, pending, payload, render) {
  const panel = document.getElementById(id);
  const form = panel.querySelector("form");
  const message = panel.querySelector(".status");
  const results = panel.querySelector(".results");
  const button = form.querySelector('button[type="submit"]');
  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (button.disabled) return;
    button.disabled = true;
    results.replaceChildren();
    delete message.dataset.error;
    message.textContent = pending;
    try {
      const result = await request(route, await payload());
      render(results, result);
      message.textContent = "Complete.";
    } catch (error) {
      message.dataset.error = "true";
      message.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
  return form;
}

function disclosure(label, text) {
  const details = node("details");
  details.append(node("summary", label), node("pre", text));
  return details;
}

function showRecommendations(out, report) {
  out.append(node("p",
    `${report.shortlisted_forms} shortlisted forms · ${report.tested_orders} team orders · ${report.modeled_opponents} modeled opponents`));
  if (report.local_meta) {
    out.append(node("p", `Used ${report.local_meta.used_battles} local battles; historical panel share ${percent(report.historical_share)}.`));
  }
  if (!report.teams.length) out.append(node("p", "No shortlisted trio recovered from a modeled losing lead."));
  const grid = node("div");
  grid.className = "result-grid";
  for (const [index, row] of report.teams.entries()) {
    const article = node("article");
    const list = node("ol");
    for (const member of row.team) {
      list.append(node("li", `${title(member.species_id)} · ${[member.fast_move, ...member.charged_moves].map(title).join(" / ")}`));
    }
    article.append(node("h3", `Team ${index + 1}`), list,
      node("p", `Panel score ${percent(row.score)} · Losing-lead recovery ${percent(row.recovery_rate)} (${row.recovery_wins}/${row.lead_losses} weighted)`));
    grid.append(article);
  }
  out.append(grid, node("p", report.scope), disclosure("Full recommendation report", JSON.stringify(report, null, 2)));
}

function showIV(out, report) {
  const grid = node("div");
  grid.className = "result-grid";
  const rows = [["L50 ceiling", report.level_50.best, report.level_50]];
  if (report.level_51) rows.push(["L51 ceiling", report.level_51.best, report.level_51]);
  if (report.specimen) rows.push(["Your specimen", report.specimen]);
  for (const [heading, stats, rank] of rows) {
    const card = node("article");
    card.append(node("h3", heading));
    if (rank) card.append(node("p", rank.rank
      ? `Rank ${rank.rank} of ${rank.feasible_spreads} eligible spreads` : "This spread cannot fit under the cap."));
    if (stats) {
      card.append(node("p", `Level ${stats.level} · ${stats.cp} CP · ${stats.hp} HP`),
        node("p", `Attack ${stats.attack.toFixed(2)} · Defense ${stats.defense.toFixed(2)}`),
        node("p", `Stat product ${stats.stat_product.toLocaleString(undefined, {maximumFractionDigits: 2})}`));
      if (stats.base_form_cp !== undefined) card.append(node("p", `Base form: ${stats.base_form_cp} CP`));
      if (stats.base_form_warning) {
        const warning = node("p", stats.base_form_warning);
        warning.className = "warning";
        card.append(warning);
      }
      if (stats.exceeds_cp_cap) card.append(node("p", "Specimen exceeds the CP cap."));
    }
    grid.append(card);
  }
  out.append(node("h3", report.species_name), grid);
  const moves = report.move_access.requested;
  const elite = report.move_access.source_elite_moves;
  if (moves.length || elite.length) {
    const label = node("p", "Move access uses the pinned catalog. Current game access is unverified.");
    const list = node("ul");
    const selected = new Set(moves.map(move => move.move_id));
    for (const move of [...moves, ...elite.filter(row => !selected.has(row.move_id))]) {
      const access = move.elite_tm_required === null ? "Special or legacy access"
        : move.elite_tm_required ? `Elite ${title(move.elite_tm_type)} TM` : "Standard move pool";
      list.append(node("li", `${title(move.move_id)} · ${access}`));
    }
    out.append(label, list);
  }
  out.append(disclosure("Full IV report", JSON.stringify(report, null, 2)));
}

function showMatchup(out, report) {
  const result = report.result;
  const headline = result.status !== "resolved" ? `Simulation ${result.status}`
    : result.winner === "a" ? "Your team wins" : result.winner === "b" ? "Opponent wins" : "Tie";
  out.append(node("h3", headline), node("p",
    `${result.turns == null ? "" : result.turns + " turns · "}${title(result.reason)} · seed ${report.seed}`));
  if (result.remaining_hp) {
    const grid = node("div");
    grid.className = "result-grid";
    for (const [label, members, side] of [
      ["Your team", report.team, "a"], ["Opponent", report.opponent, "b"],
    ]) {
      const card = node("article");
      card.append(node("h3", label));
      const list = node("ol");
      members.forEach((member, index) => list.append(node("li",
        `${title(member.species_id)} · ${result.remaining_hp[side][index]} HP left`)));
      card.append(list);
      grid.append(card);
    }
    out.append(grid, disclosure("Battle timeline", result.events.join("\n")));
  }
  out.append(node("p", `${title(report.policy)} vs. ${title(report.opponent_policy)}. One modeled battle.`),
    disclosure("Full matchup report", JSON.stringify(report, null, 2)));
}

function teamFields(species) {
  const container = document.querySelector("#teams");
  return ["Your team", "Opponent"].map(label => {
    const group = node("div");
    group.append(node("h3", label));
    container.append(group);
    return ["Lead", "Second", "Third"].map(position => {
      const fieldset = document.querySelector("#member").content.firstElementChild.cloneNode(true);
      fieldset.querySelector("legend").textContent = position;
      group.append(fieldset);
      const fields = controls(fieldset);
      choices(fields.species_id, [...species.values()].map(p => [p.id, p.name]), "Choose a Pokémon");
      return {fields, refresh: movePicker(fields, species)};
    });
  });
}

function readTeam(team) {
  return team.map(({fields}) => {
    const member = {
      species_id: fields.species_id.value,
      fast_move: fields.fast_move.value,
      charged_moves: [fields.charge1.value, fields.charge2.value].filter(Boolean),
    };
    if (fields.ivs.value) member.ivs = fields.ivs.value.split("/").map(Number);
    if (fields.level.value) member.level = fields.level.valueAsNumber;
    if (fields.mega_level.value) member.mega_level = Number(fields.mega_level.value);
    return member;
  });
}

const example = [
  [["quagsire", "MUD_SHOT", "AQUA_TAIL", "STONE_EDGE"],
   ["melmetal", "THUNDER_SHOCK", "ROCK_SLIDE", "SUPER_POWER"],
   ["altaria", "DRAGON_BREATH", "SKY_ATTACK", "DRAGON_PULSE"]],
  [["feraligatr", "SHADOW_CLAW", "HYDRO_CANNON", "ICE_BEAM"],
   ["dunsparce", "ROLLOUT", "DRILL_RUN", "ROCK_SLIDE"],
   ["whimsicott", "FAIRY_WIND", "SEED_BOMB", "MOONBLAST"]],
];

async function load() {
  const data = await request("/api/options");
  const recommendFields = controls(document.querySelector("#recommend form"));
  choices(recommendFields.format, [...data.recommend_formats, ...data.cups].map(id => [id, title(id)]));
  recommendFields.format.value = "great";
  attach("recommend", "/api/recommend", "Screening your collection. This can take a few minutes.", async () => {
    const collection = recommendFields.csv.files[0];
    const log = recommendFields.battle_log.files[0];
    if (collection.size + (log?.size || 0) > 8 * 1024 * 1024) throw new Error("Files exceed 8 MiB combined.");
    return {format: recommendFields.format.value, csv: await collection.text(),
      ...(log ? {battle_log: await log.text()} : {})};
  }, showRecommendations);

  const iv = controls(document.querySelector("#iv form"));
  choices(iv.species_id, data.species.map(p => [p.id, p.name]));
  iv.species_id.value = "lickitung";
  choices(iv.league, [...data.iv_leagues.map(id => [id, title(id)]), ["custom", "Custom cap"]]);
  iv.league.value = "great";
  iv.league.addEventListener("change", () => {
    iv.cap.disabled = iv.league.value !== "custom";
    document.querySelector("#custom-cap").hidden = iv.cap.disabled;
  });
  movePicker(iv, new Map(data.species.map(p => [p.id, p])));
  attach("iv", "/api/iv-check", "Ranking IVs…", () => ({
    species_id: iv.species_id.value, ivs: [iv.atk, iv.def, iv.hp].map(field => field.valueAsNumber),
    ...(iv.cap.disabled ? {league: iv.league.value} : {cap: iv.cap.valueAsNumber}),
    ...(iv.level.value ? {level: iv.level.valueAsNumber} : {}),
    best_buddy: iv.best_buddy.checked,
    ...(iv.fast_move.value ? {fast_move: iv.fast_move.value} : {}),
    charged_moves: [iv.charge1.value, iv.charge2.value].filter(Boolean),
  }), showIV);

  const format = document.querySelector("#matchup [name=format]");
  choices(format, data.formats.map(id => [id, title(id)]));
  format.value = "great";
  const teams = teamFields(new Map(data.matchup_species.map(p => [p.id, p])));
  document.querySelector("#example").addEventListener("click", () => {
    format.value = "great";
    for (const [side, team] of teams.entries()) {
      for (const [index, {fields, refresh}] of team.entries()) {
        const [species, fast, charge1, charge2] = example[side][index];
        fields.species_id.value = species;
        refresh();
        fields.fast_move.value = fast;
        fields.charge1.value = charge1;
        fields.charge2.value = charge2;
        fields.ivs.value = "";
        fields.level.value = "";
      }
    }
  });
  attach("matchup", "/api/matchup", "Simulating matchup…", () => ({
    format: format.value, team: readTeam(teams[0]), opponent: readTeam(teams[1]),
  }), showMatchup);
  startup.hidden = true;
  showPanel("recommend");
  for (const tab of tabs) tab.addEventListener("click", () => showPanel(tab.dataset.panel));
}

load().catch(error => { startup.textContent = error.message; });
