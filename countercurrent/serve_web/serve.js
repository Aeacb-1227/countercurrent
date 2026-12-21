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

function shortcuts(select, cups = {}) {
  const bar = node("div");
  bar.className = "toolbar shortcuts";
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", "Quick format selection");
  const buttons = [];
  for (const id of ["great", "ultra", "master", ...Object.keys(cups)]) {
    if (![...select.options].some(option => option.value === id)) continue;
    const button = node("button", cups[id]?.split(":")[0] || title(id));
    button.type = "button";
    button.value = id;
    button.addEventListener("click", () => {
      select.value = id;
      select.dispatchEvent(new Event("change"));
    });
    buttons.push(button);
    bar.append(button);
  }
  function sync() {
    for (const button of buttons) button.setAttribute("aria-pressed", String(button.value === select.value));
  }
  select.addEventListener("change", sync);
  select.form.prepend(bar);
  sync();
}

function teamText(team, heading, markdown) {
  const lines = team.map((member, index) => {
    const role = ["Lead", "Second", "Third"][index];
    const moves = [member.fast_move, ...member.charged_moves].map(title).join(" / ");
    const parts = [title(member.species_id), moves];
    if (member.ivs) parts.push(member.ivs.join("/"));
    if (member.level != null) parts.push("Level " + member.level);
    if (member.mega_level != null) parts.push("Mega level " + member.mega_level);
    return (markdown ? "- **" + role + "** " : role + " · ") + parts.join(" · ");
  });
  return [(markdown ? "## " : "") + heading, "", ...lines, ""].join("\n");
}

function exportsFor(team, heading) {
  const bar = node("div");
  bar.className = "toolbar exports";
  for (const [label, ext, mime] of [["Markdown", "md", "markdown"], ["Text", "txt", "plain"]]) {
    const link = node("a", "↓ " + label);
    link.setAttribute("aria-label", "Download " + heading + " as " + label);
    link.download = "countercurrent-" + heading.toLowerCase().replace(/[^a-z0-9]+/g, "-") + "." + ext;
    link.href = "data:text/" + mime + ";charset=utf-8," + encodeURIComponent(teamText(team, heading, ext === "md"));
    bar.append(link);
  }
  return bar;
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
    article.append(exportsFor(row.team, title(report.cup || report.format) + " · Team " + (index + 1)));
    grid.append(article);
  }
  out.append(grid, node("p", report.scope), disclosure("Full recommendation report", JSON.stringify(report, null, 2)));
}

function ivCard(label, stats, rank) {
  const card = node("article");
  card.append(node("h3", label));
  if (rank) card.append(node("p", rank.rank
    ? `Rank ${rank.rank} of ${rank.feasible_spreads} eligible spreads` : "This spread cannot fit under the cap."));
  if (stats) {
    card.append(node("strong", stats.unfloored_hp.toFixed(4) + " unfloored HP"));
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
  return card;
}

function showIV(out, {reports}) {
  const [report] = reports;
  const cap = report.cp_cap == null ? "Uncapped" : report.cp_cap + " CP cap";
  out.append(node("h3", report.species_name + " · " + cap));
  for (const [key, heading] of [["level_50", "L50 ceiling"], ["level_51", "L51 ceiling"],
                                ["specimen", "At specimen level"]]) {
    if (!report[key]) continue;
    const grid = node("div");
    grid.className = "comparison";
    reports.forEach((row, index) => {
      const rank = key === "specimen" ? null : row[key];
      const label = (index ? "B · " : "A · ") + row.ivs.join("/");
      grid.append(ivCard(label, rank ? rank.best : row.specimen, rank));
    });
    out.append(node("h3", heading), grid);
  }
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
  out.append(disclosure("Full IV report", JSON.stringify(reports, null, 2)));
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
      card.append(list, exportsFor(members, title(report.format) + " · " + label));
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

function showBattles(out, report) {
  const kind = report.losses_only ? "reviewed losses" : "battles";
  out.append(node("h3", report.battles + " battles · " + report.wins + " W / " +
    report.losses + " L / " + report.ties + " T"));
  if (report.skipped) out.append(node("p", "Unreadable files or rows skipped · " + report.skipped));
  if (!report.recent.length) {
    out.append(node("p", "No " + kind + " to show."));
    return;
  }
  out.append(node("p", "Latest " + report.recent.length + " " + kind + " · newest first"));
  const list = node("ol");
  list.className = "battles";
  for (const row of report.recent) {
    const item = node("li");
    const date = row.dates || (row.reported && "Reported " + row.reported);
    const context = [date, row.league, row.cup, row.lead && "Your lead · " + row.lead,
      row.status && title(row.status)].filter(Boolean);
    const result = node("strong", {W: "Win", L: "Loss", T: "Tie"}[row.result]);
    result.className = row.result;
    const detail = node("div", row.opponents.map(name => name || "Unknown").join(" / "));
    if (context.length) detail.append(node("small", context.join(" · ")));
    item.append(result, detail);
    list.append(item);
  }
  out.append(list);
}

function showSnapshots(out, report) {
  if (!report.snapshots.length) {
    out.append(node("p", report.unavailable ? "Local cache unavailable." : "No local sync snapshots found."));
    return;
  }
  const grid = node("div");
  grid.className = "result-grid";
  for (const row of report.snapshots) {
    const card = node("article");
    card.append(node("h3", [title(row.source), row.league && title(row.league),
      row.season && "Season " + row.season].filter(Boolean).join(" · ")));
    if (row.status === "validated") {
      card.append(node("strong", "Validated"),
        node("p", Object.entries(row.counts).map(([key, count]) => count + " " + title(key)).join(" · ")),
        node("p", "Modified " + new Date(row.modified).toLocaleString()), disclosure("SHA-256", row.sha256));
    } else {
      const warning = node("strong", "Invalid or unreadable snapshot");
      warning.className = "warning";
      card.append(warning);
    }
    grid.append(card);
  }
  out.append(grid);
}

function readOnlyPanel(id, render) {
  const panel = document.getElementById(id);
  const status = panel.querySelector(".status");
  const out = panel.querySelector(".results");
  const form = panel.querySelector("form");
  const buttons = panel.querySelectorAll("button");
  async function read(file) {
    for (const button of buttons) button.disabled = true;
    out.replaceChildren();
    delete status.dataset.error;
    status.textContent = "Reading local data…";
    try {
      if (file && file.size > 8 * 1024 * 1024) throw new Error("File exceeds 8 MiB.");
      const report = await request("/api/" + id, file ? {log: await file.text()} : undefined);
      render(out, report);
      status.textContent = file ? file.name : form ? "Local battle records" : "Local check complete.";
    } catch (error) {
      status.dataset.error = "true";
      status.textContent = error.message;
    } finally {
      for (const button of buttons) button.disabled = false;
    }
  }
  form?.addEventListener("submit", event => {
    event.preventDefault();
    read(form.querySelector("input").files[0]);
  });
  panel.querySelector(".reload").addEventListener("click", () => read());
  document.querySelector('[data-panel="' + id + '"]').addEventListener("click", () => read(), {once: true});
}

async function load() {
  readOnlyPanel("review-log", showBattles);
  readOnlyPanel("sync-status", showSnapshots);
  const data = await request("/api/options");
  const recommendFields = controls(document.querySelector("#recommend form"));
  choices(recommendFields.format, [...data.recommend_formats, ...data.cups].map(id => [id, data.cup_titles[id] || title(id)]));
  recommendFields.format.value = "great";
  shortcuts(recommendFields.format, data.cup_titles);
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
  shortcuts(iv.league);
  movePicker(iv, new Map(data.species.map(p => [p.id, p])));
  attach("iv", "/api/iv-compare", "Ranking IVs…", () => ({
    species_id: iv.species_id.value,
    spreads: ["", "b_"].map(prefix => ["atk", "def", "hp"].map(key => iv[prefix + key].valueAsNumber)),
    ...(iv.cap.disabled ? {league: iv.league.value} : {cap: iv.cap.valueAsNumber}),
    ...(iv.level.value ? {level: iv.level.valueAsNumber} : {}),
    best_buddy: iv.best_buddy.checked,
    ...(iv.fast_move.value ? {fast_move: iv.fast_move.value} : {}),
    charged_moves: [iv.charge1.value, iv.charge2.value].filter(Boolean),
  }), showIV);

  const format = document.querySelector("#matchup [name=format]");
  choices(format, data.formats.map(id => [id, title(id)]));
  format.value = "great";
  shortcuts(format);
  const teams = teamFields(new Map(data.matchup_species.map(p => [p.id, p])));
  document.querySelector("#example").addEventListener("click", () => {
    format.value = "great";
    format.dispatchEvent(new Event("change"));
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
