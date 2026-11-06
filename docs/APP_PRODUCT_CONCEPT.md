# Countercurrent as a phone/desktop application — product concept

This future product concept is secondary to the strategy/data priorities in
[CURRENT_PLAN](CURRENT_PLAN.md). Existing Python/CLI/HTTP delivery and durable
workspace features must be preserved; this proposal is not a native-app release.

**Status: design proposal, NOT a shipped Android/iOS/Linux application.**
The Python source-data and pure-query foundations exist, but a validated
2026 full battle strategy model and licensed, sufficiently sampled human
battle evidence still do not.

## Product promise

"Make an informed move without knowing their hidden third Pokémon."

The app should not sell unfounded "guaranteed wins" or a black-box best
team. It should explain where a candidate team's advantages/weaknesses
come from, make the limitations visible, and help a player learn why one
decision was justified or risky **at the time it was made**.

## Core app experiences

### 1. "What did I know?" decision replay (differentiating feature)

A chronological battle timeline with three visibility classes:

- **Known then**: seen opponents, their observed attacks, reported shields,
  own actively entered state and other reviewed observations
- **Estimated then**: inferred opponent energy as ranges, unrevealed
  backline threats expressed as conditional *possibilities*, not facts
- **Learned later**: a previously hidden Pokémon/moveset/reveal

The user selects the turn where they shielded, switched, caught a move or
decided to sacrifice a teammate. The coach may then analyze only information
available at that boundary. It must **never** penalize a player because
their unobserved third Pokémon turned out to be Skeledirge, Shadow Quagsire,
or something else the player could not yet know.

Once full 2026 mechanical parity and human-scenario validation are proven,
a "try another decision" control could compare *conditional outcomes*
across several plausible opponent backlines; it must show uncertainty
and worst-case paths rather than a fictional certain alternate victory.

### 2. Pokémon and moveset Trait Explorer

Users select mechanical requirements such as "cheap Charged Attack",
"resists Ghost", "Rock coverage", "avoids guaranteed self-Defense drops".
Return **all factual qualifying source options**, with paginated, source-
versioned, near-match results. Show tags separately as species-level,
exact-moveset, and unverified team-context traits.

The "What changes if...?" screen places two exact same-Pokémon loadouts
side by side: gained/lost traits, first Charged Attack timing, common
resistances and risks. No Elite TM or Stardust needs to be spent to
experiment with hypothetical configurations.

**Selection trap warning:** A one-trait search is not the objective team
optimizer. Players need an "Explore omitted counterexamples" pathway
so a potentially valuable off-meta choice is not lost only because of
the initial filter.

### 3. Team Stress Test

Submit lead, pivot and closer, with optionally locked moves/positions;
request "What if I lose the lead?", "What if my Fire counter faints?",
"What if they reveal a second Ground?", or "What if I must preserve one
shield?" Use full 3v3 paired opponent cases and nonclairvoyant tactical
policies **only after** independent live parity validation.

Show structurally exposed matchups, alignment recovery windows and exact
policy assumptions, plus tested near-match substitutions. Avoid claiming
3–2 guaranteed sets or matchmaking manipulation.

### 4. Account-readiness overlay, intentionally optional

Keep **zero preconfirmed ownership** until the player verifies it. A
personal roster is an optional layer *after* independent team discovery,
never a hidden ranking bias. Show buildable now, candidate for TM/level
investment, and ownership unknown. Import private screenshots/exports
locally only with user review; no unverified Pokémon GO account login.

### 5. Source freshness and format certainty

A visible panel lists official published schedule, separately confirmed
in-game league and CP rules, source Game Master checksum, last validation
date and open special-mechanics exceptions. If inputs disagree, disable
unsupported predictions instead of showing plausible stale rankings.

## Onboarding and 20-second mobile workflow

Open app -> current published format with uncertainty label -> choose:
"Explore Pokémon", "Compare moves", "Review my team", or "Log a battle".

For fast postbattle capture, prompt only for opponent lead, other **seen**
Pokémon, W/L and optional one pivotal decision. Unknown third remains
unknown. A user who wants deeper coaching can expand a timeline or upload
a *permissioned* personal recording later. Do not make recording or
personal roster import mandatory.

## Cross-platform implementation boundary

- **Core:** keep CP/IV math, source evidence, traits, privacy boundaries,
  future full-state simulator and validation as versioned testable modules.
- **Frontend:** reusable touch-first UI for Android and iOS; desktop/Linux
  implementation after mobile accessibility/privacy behavior is validated.
- **Storage:** encrypted-at-rest local data where platform primitives permit,
  scoped private file import, explicit export/delete, opt-in cloud sync at
  a later stage. Never silently push match history or roster to GitHub.
- **Offline-first:** run mechanical queries without network once source
  versions are locally available; network only for explicitly enabled
  patch/source updates, reviewed meta evidence and opted-in sync.
- **Privacy/safety:** no game API credentials, overlay/bot automation,
  gameplay interception, unlicensed video scraping, or hidden opponent
  information claims. Show uncertainty in neutral terms.

No screenshot/OCR analysis or automatic live gameplay assistant is claimed
as presently implemented. Mobile-store feasibility, platform permissions,
branding and commercial rights must be reviewed separately.

## Quality gates before a store release

1. Reviewed live-format/source updates and independently verified 2026
   mechanics, including zero-cost post-charge swaps and exceptional forms
2. Real-game 3v3 complete state matching with negative-control fixtures
3. Held-out evaluations comparing suggested policy outcomes and regret
   under realistic human counterplay, rather than just toy simulator wins
4. Testable UI queries and playback with preserved "known at the time"
   information; reject future-backline information leakage
5. Privacy deletion/export, encrypted local storage and accessibility tests
6. Public-facing uncertainty claims tested against source provenance

### Near-term buildable "developer preview"

Even without an optimizer, a *clearly labeled* offline prototype could offer
published format lookup (not live verification), species/loadout traits,
moveset tradeoff comparison, unranked team pressure and manual hindsight-
free timeline review. Production team recommendations must remain disabled
until the independent validation gates are passed.

This proposal does not assume any particular account has any Pokémon.
