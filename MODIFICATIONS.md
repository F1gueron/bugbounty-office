# Modifications

This repository is a modified version of [Oddboro](https://github.com/New-Altitude/Oddboro), by New Altitude, Inc., under the Apache License 2.0. As section 4(b) of the license asks, this file lists every file that differs from Oddboro at commit [`d9551d3`](https://github.com/New-Altitude/Oddboro/commit/d9551d379f782b841b8a1e89b1365708ec427f5d): 52 added, 134 modified and 35 removed. It was generated from that diff when this tree was published, and a change that adds, modifies or removes a file updates it too. Each modified file also starts with a line that says so, except JSON files (they take no comment), images, the test snapshots (the test runner rewrites them whole) and `NOTICE` (it keeps Oddboro's text word for word, with this fork's addendum after it).

Every audio file in `apps/office/static/audio/` and `apps/site/static/audio/` is removed: `LICENSE-ASSETS` keeps those tracks out of the Apache license, and a fork may not ship them.

This fork has a name and a mark of its own, Bug Bounty Office and a gold beetle (`PRODUCT_NAME` in `packages/ledger/src/product.ts`, `packages/sprites/mark/office.px`), so the office names Oddboro only where it means Oddboro's own (its site, desktop app, music, release and sign-in apps, and the folders this fork shares with it) and in the identifiers that data and installs made earlier already carry, such as the `.oddboro` ending of a backup file, which `product.ts` lists. `apps/site`, Oddboro's own website, and `apps/desktop`, Oddboro's desktop app, stay Oddboro's, with Oddboro's name, mark and icons: this fork changes neither, but for the site's welcome song below, and builds and ships neither.

## Root

Added:

- `.npmrc`: turns off npm's weekly check for a newer npm, for every npm command run in the checkout
- `MODIFICATIONS.md`: this file
- `UPSTREAM-README.md`: Oddboro's README, under a note

Modified:

- `.gitignore`: ignores the two audio folders, where your own music goes
- `CLAUDE.md`: the layout lists bugbounty/ in place of the workflow files
- `CONTRIBUTING.md`: this fork's guide
- `NOTICE`: Oddboro's NOTICE, verbatim, plus an addendum for this fork
- `README.md`: this fork's README; Oddboro's is now UPSTREAM-README.md
- `SECURITY.md`: this fork's policy
- `turbo.json`: passes the kit's variables, and the two the Hack button hands Terminal, to npm run dev

## apps/office

Added:

- `apps/office/src/lib/floor/targets-capacity.test.ts`: skips, saying why, on a dormitory too small for its hunts
- `apps/office/src/lib/floor/targets.ts`
- `apps/office/src/lib/server/bb-config.test.ts`
- `apps/office/src/lib/server/bb-config.ts`
- `apps/office/src/lib/server/bb-guard.test.ts`
- `apps/office/src/lib/server/bb-guard.ts`
- `apps/office/src/lib/server/targets-hack.test.ts`
- `apps/office/src/lib/ui/Targets.svelte`
- `apps/office/src/lib/ui/tracks.test.ts`
- `apps/office/src/routes/api/targets/+server.ts`
- `apps/office/src/routes/api/targets/hack/+server.ts`
- `apps/office/src/routes/api/targets/live/+server.ts`

Modified:

- `apps/office/CLAUDE.md`
- `apps/office/src/app.d.ts`
- `apps/office/src/lib/bug-report.test.ts`
- `apps/office/src/lib/bug-report.ts`: a bug report goes to this fork's issues
- `apps/office/src/lib/diagnostics.ts`
- `apps/office/src/lib/floor/index.ts`
- `apps/office/src/lib/floor/staff.test.ts`
- `apps/office/src/lib/floor/staff.ts`
- `apps/office/src/lib/server/access.ts`
- `apps/office/src/lib/server/account.test.ts`
- `apps/office/src/lib/server/account.ts`
- `apps/office/src/lib/server/address.ts`
- `apps/office/src/lib/server/agent-sign-in.test.ts`
- `apps/office/src/lib/server/agent-sign-in.ts`
- `apps/office/src/lib/server/aws.ts`
- `apps/office/src/lib/server/bug-report.test.ts`
- `apps/office/src/lib/server/calendar-gateway.test.ts`
- `apps/office/src/lib/server/chat-run.ts`
- `apps/office/src/lib/server/codex.ts`
- `apps/office/src/lib/server/gateway.ts`
- `apps/office/src/lib/server/github-sign-in.test.ts`
- `apps/office/src/lib/server/google/calendar-write.ts`
- `apps/office/src/lib/server/google/calendar.test.ts`
- `apps/office/src/lib/server/google/calendar.ts`
- `apps/office/src/lib/server/google/gmail.test.ts`
- `apps/office/src/lib/server/google/gmail.ts`
- `apps/office/src/lib/server/grok.ts`
- `apps/office/src/lib/server/house.test.ts.snapshot`
- `apps/office/src/lib/server/house.ts`
- `apps/office/src/lib/server/looks.ts`
- `apps/office/src/lib/server/notify.test.ts`
- `apps/office/src/lib/server/notify.ts`
- `apps/office/src/lib/server/oauth.test.ts`
- `apps/office/src/lib/server/oauth.ts`
- `apps/office/src/lib/server/owner-actions.test.ts`: says why no driver sends the Hack route a launch
- `apps/office/src/lib/server/owner-actions.ts`: classes the Hack route, which changes no record
- `apps/office/src/lib/server/persona-run.test.ts`
- `apps/office/src/lib/server/persona-run.ts`
- `apps/office/src/lib/server/persona.test.ts`
- `apps/office/src/lib/server/postal-codes.test.ts`
- `apps/office/src/lib/server/postal-codes.ts`
- `apps/office/src/lib/server/project-sessions/advanced.test.ts`
- `apps/office/src/lib/server/project-sessions/claude-project.ts`
- `apps/office/src/lib/server/project-sessions/codex-rpc.ts`
- `apps/office/src/lib/server/prompts.test.ts.snapshot`
- `apps/office/src/lib/server/replies.test.ts`
- `apps/office/src/lib/server/resume.test.ts`
- `apps/office/src/lib/server/setup-words.test.ts`
- `apps/office/src/lib/server/sign-in-refusal.ts`
- `apps/office/src/lib/server/staff.ts`
- `apps/office/src/lib/server/support-report.js`
- `apps/office/src/lib/server/support-report.test.ts`
- `apps/office/src/lib/server/weather.test.ts`
- `apps/office/src/lib/server/weather.ts`
- `apps/office/src/lib/site.ts`
- `apps/office/src/lib/staff/roster.ts`
- `apps/office/src/lib/staff/work.ts`
- `apps/office/src/lib/ui/AccountSignIn.svelte`
- `apps/office/src/lib/ui/AdvancedSection.svelte`
- `apps/office/src/lib/ui/BackupSection.svelte`
- `apps/office/src/lib/ui/BugReport.svelte`
- `apps/office/src/lib/ui/CallbackCard.svelte`
- `apps/office/src/lib/ui/DeskDrawer.svelte`
- `apps/office/src/lib/ui/DiagnosticsSection.svelte`
- `apps/office/src/lib/ui/EventReview.svelte`
- `apps/office/src/lib/ui/FloorControls.svelte`
- `apps/office/src/lib/ui/UpdatesSection.svelte`
- `apps/office/src/lib/ui/WeatherSection.svelte`
- `apps/office/src/lib/ui/agent-tools.svelte.ts`
- `apps/office/src/lib/ui/music.svelte.ts`
- `apps/office/src/lib/ui/onboarding/Onboarding.svelte`
- `apps/office/src/lib/ui/onboarding/notify-help.test.ts`
- `apps/office/src/lib/ui/onboarding/notify-help.ts`
- `apps/office/src/lib/ui/onboarding/steps.test.ts`
- `apps/office/src/lib/ui/tracks.ts`
- `apps/office/src/lib/ui/windows.svelte.ts`
- `apps/office/src/routes/+page.svelte`
- `apps/office/src/routes/account/callback/+page.server.ts`
- `apps/office/src/routes/api/diagnostics/+server.ts`
- `apps/office/src/routes/api/setup/notify/+server.ts`
- `apps/office/src/routes/api/staff/[id]/bug-reports/+server.ts`
- `apps/office/src/routes/api/staff/draft/+server.ts`
- `apps/office/src/vite-config.test.ts`
- `apps/office/static/logo.png`: the office's icon: this fork's mark, drawn by packages/sprites/scripts/office-mark.ts
- `apps/office/vite.config.ts`

Removed:

- `apps/office/static/audio/around-the-block.m4a`
- `apps/office/static/audio/blinds-up.m4a`
- `apps/office/static/audio/early-bus.m4a`
- `apps/office/static/audio/filing-day.m4a`
- `apps/office/static/audio/first-coffee.m4a`
- `apps/office/static/audio/garden-path.m4a`
- `apps/office/static/audio/good-morning-neighbor.m4a`
- `apps/office/static/audio/kettle-on.m4a`
- `apps/office/static/audio/last-bus-home.m4a`
- `apps/office/static/audio/long-lunch.m4a`
- `apps/office/static/audio/long-way-round.m4a`
- `apps/office/static/audio/loose-ends.m4a`
- `apps/office/static/audio/lunch-walk.m4a`
- `apps/office/static/audio/nothing-urgent.m4a`
- `apps/office/static/audio/open-window.m4a`
- `apps/office/static/audio/porch-light.m4a`
- `apps/office/static/audio/puzzle-box.m4a`
- `apps/office/static/audio/quiet-floor.m4a`
- `apps/office/static/audio/running-late.m4a`
- `apps/office/static/audio/second-coffee.m4a`
- `apps/office/static/audio/sticky-notes.m4a`
- `apps/office/static/audio/swivel-chair.m4a`
- `apps/office/static/audio/two-oclock.m4a`
- `apps/office/static/audio/watering-the-ferns.m4a`
- `apps/office/static/audio/window-seat.m4a`

## apps/site

Modified:

- `apps/site/CLAUDE.md`: the paragraph on the welcome song
- `apps/site/src/lib/hero/Hero.svelte`: the welcome song and its Unmute button removed

Removed:

- `apps/site/static/audio/good-morning-neighbor.m4a`

## packages/world

Added:

- `packages/world/rooms/dormitory.json`: the dormitory wing, stamped by bugbounty/gen_dorm.py
- `packages/world/rooms/grounds-main-street-alt.json`: regenerated by bugbounty/gen_dorm.py
- `packages/world/rooms/nmi-office.json`
- `packages/world/scripts/dorm-check.ts`
- `packages/world/scripts/reach-check.ts`
- `packages/world/scripts/spot-census.ts`

Modified:

- `packages/world/CLAUDE.md`
- `packages/world/plans/main-street.json`: regenerated by bugbounty/gen_dorm.py, with the fewest wings on which targets-capacity.test.ts runs
- `packages/world/rooms/break-room.json`
- `packages/world/rooms/grounds-main-street.json`: regenerated by bugbounty/gen_dorm.py
- `packages/world/rooms/kitchen.json`
- `packages/world/rooms/library.json`
- `packages/world/rooms/lobby.json`
- `packages/world/rooms/mail-room.json`
- `packages/world/rooms/workspace-east.json`
- `packages/world/rooms/workspace.json`

## packages/sprites

Added:

- `packages/sprites/mark/office.px`: this fork's mark, a gold beetle
- `packages/sprites/scripts/office-mark.ts`: draws this fork's mark into the office's icon
- `packages/sprites/src/props/bed-blanket.px`
- `packages/sprites/src/props/bed.px`
- `packages/sprites/src/props/mail/mail-sort-island.px`
- `packages/sprites/src/props/team-desk-end.px`
- `packages/sprites/src/props/team-desk.px`

Modified:

- `packages/sprites/ART.md`
- `packages/sprites/CLAUDE.md`
- `packages/sprites/package.json`
- `packages/sprites/scripts/mark.ts`: draws Oddboro's mark into Oddboro's site and desktop app only
- `packages/sprites/src/props/lobby/lobby-sign.px`: this fork's name and mark in place of Oddboro's
- `packages/sprites/src/props/street/street-bus-shelter.px`: this fork's mark on the poster
- `packages/sprites/src/props/street/street-front-door.px`: this fork's name on the awning

## packages/ledger

Added:

- `packages/ledger/src/product.ts`: this fork's own name and its slug, repository and page, which every place the office names itself reads, and which identifiers keep Oddboro's name

Modified:

- `packages/ledger/CLAUDE.md`: says this fork runs no CI to end a test run that never exits
- `packages/ledger/FILES.md`
- `packages/ledger/package.json`
- `packages/ledger/src/access-words.ts`
- `packages/ledger/src/checks.ts`
- `packages/ledger/src/mail-footer.ts`
- `packages/ledger/src/managers.ts`
- `packages/ledger/src/mcp-mail.ts`
- `packages/ledger/src/mcp-people.ts`
- `packages/ledger/src/mcp-updates.ts`
- `packages/ledger/src/office-backup.ts`
- `packages/ledger/src/office-folders.ts`
- `packages/ledger/src/platform.ts`
- `packages/ledger/src/secrets.ts`
- `packages/ledger/src/setup.ts`
- `packages/ledger/src/tools.ts`
- `packages/ledger/test/mail-footer.test.ts`
- `packages/ledger/test/office-backup.test.ts`
- `packages/ledger/test/own-tools.test.ts`
- `packages/ledger/test/project-sessions.test.ts`
- `packages/ledger/test/replies.test.ts`

## bugbounty

Added:

- `bugbounty/.gitignore`
- `bugbounty/README.md`
- `bugbounty/base/grounds.base.json`
- `bugbounty/base/main-street.base.json`
- `bugbounty/config.example.json`
- `bugbounty/defaults.json`
- `bugbounty/example-workspace/stats/programs.csv`
- `bugbounty/example-workspace/stats/reports.csv`
- `bugbounty/example-workspace/targets/example-alpha/STATUS.md`
- `bugbounty/example-workspace/targets/example-alpha/reports/draft-report.md`
- `bugbounty/example-workspace/targets/example-alpha/reports/sent/first-report.md`
- `bugbounty/example-workspace/targets/example-bravo/STATUS.md`
- `bugbounty/example-workspace/targets/example-bravo/candidates/candidate-finding.md`
- `bugbounty/example-workspace/targets/example-charlie/STATUS.md`
- `bugbounty/example-workspace/targets/example-charlie/notes/README.md`
- `bugbounty/export.py`
- `bugbounty/export_selftest.py`
- `bugbounty/gen_dorm.py`
- `bugbounty/live.py`
- `bugbounty/live_selftest.py`
- `bugbounty/office_config.py`
- `bugbounty/start-office.sh`

## docs

Added:

- `docs/bugbounty-office.png`: rendered with npm run render -w @oddboro/world -- main-street

Modified:

- `docs/architecture.md`: its list of parts names bugbounty/ in place of the workflow files, and its entry for a table says this fork runs no CI to check migrations

## scripts

Modified:

- `scripts/outbound.ts`

## .github

Removed:

- `.github/pull_request_template.md`
- `.github/workflows/app-smoke.yml`
- `.github/workflows/author-replied.yml`
- `.github/workflows/ci.yml`
- `.github/workflows/codeql.yml`
- `.github/workflows/project-sessions.yml`
- `.github/workflows/release.yml`
- `.github/workflows/site.yml`
- `.github/workflows/waiting-on-author.yml`
