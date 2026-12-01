<!-- Modified for bugbounty-office: see MODIFICATIONS.md. -->

# Contributing

Thanks for helping. This fork of Oddboro is licensed Apache-2.0 (`LICENSE`), and anything you
contribute comes in under that license.

## Sign off every commit

Every commit in a pull request carries a sign-off under the
[Developer Certificate of Origin](https://developercertificate.org/), as in Oddboro. It says you
wrote the change, or have the right to submit it, under the project's license.

1. Make sure git knows the name and email you want on your commits:
   `git config user.name` and `git config user.email`.
2. Commit with `-s`: `git commit -s -m "Count the Targets tab's open reports"`.
3. Check the commit ends with a line like `Signed-off-by: Your Name <you@example.com>`.

Forgot one? `git commit --amend -s` fixes the last commit, and `git rebase --signoff main` fixes
every commit on your branch.

## Keep your hunting out of it

This repository is a tool. Your workspace is yours, and none of it belongs in a pull request:

- no program handles or names, no targets file, no notes, reports or request logs;
- no screenshot of your office that shows hover tags, the Targets tab or the dormitory full;
- no home folder paths, account names or email addresses;
- no dormitory sized for your programs. `bugbounty/gen_dorm.py` (and `start-office.sh`, which runs
  it) rewrites the plan and both grounds files (and `dormitory.json` when the wing shape changes),
  all tracked by git, and their wings tell how many programs you hunt. Stop the
  office, then put them back before you commit:
  `git checkout -- packages/world/plans/main-street.json packages/world/rooms/dormitory.json packages/world/rooms/grounds-main-street.json packages/world/rooms/grounds-main-street-alt.json`;
- no music: git ignores `apps/office/static/audio/` and `apps/site/static/audio/`, and Oddboro's
  tracks may not be shared at all (`LICENSE-ASSETS`).

Create `data/private-words.txt` once, with one word per line: your names, your account names, and
the handles of the programs you hunt. Git ignores `data/`, and `npm run lint:guards` checks every
tracked file against that list, so none of those words slips into a commit.

## Before you open a pull request

Run the checks from the repository root, with Node 24 (`.nvmrc`) and a Rust toolchain:
`npm run lint`, `npm run check-types` and `npm test` also check `apps/desktop`, Oddboro's desktop
app, with `cargo clippy`, `cargo fmt`, `cargo check` and `cargo test`, and the first run downloads
its crates. Each must report zero problems:

```sh
npm run lint
npm run check-types
npm run format:check
npm test
python3 bugbounty/export_selftest.py
python3 bugbounty/live_selftest.py
```

Without Rust, `npm run check-types -w @oddboro/office` and `npm test -w @oddboro/office` run the
office's own type check and tests; say in the pull request which checks you ran.

On a newer Node, the three tests in `packages/ledger/test/env.test.ts` fail: Node's own `.env`
parser there returns an object with no prototype, which they do not expect. Those tests and
`packages/ledger/src/env.ts` are Oddboro's, unchanged here, and they fail in Oddboro too. The
rules behind the checks are in `CLAUDE.md`, and the kit's are in `bugbounty/README.md`.

A change that adds, modifies or removes a file also updates `MODIFICATIONS.md`, which lists every
file that differs from Oddboro, as section 4(b) of the Apache License asks. A file of Oddboro's
that this fork changed starts with a line that says so, in the comment its kind takes (`#` in a
`.px` sprite), except JSON files, images, test snapshots (the test runner rewrites them whole) and
`NOTICE`; `MODIFICATIONS.md` names them all. Keep that line, and add one to any file of Oddboro's
you change for the first time, but for those four kinds.

## The name

The license covers the code, not the Oddboro name, so this fork has its own: Bug Bounty Office, with
a gold beetle for its mark. A fork of it needs a name and a mark of its own too:

1. The name is `PRODUCT_NAME` in `packages/ledger/src/product.ts`, which every place the office
   names itself reads, as `PRODUCT_SLUG` where a name takes no spaces. `PRODUCT_REPO` beside it is
   where the office files a bug report.
2. The mark is `packages/sprites/mark/office.px`. `npm run office-mark -w @oddboro/sprites` redraws
   the office's icon from it.
3. On the floor, the lobby's sign, the front door's awning and the bus stop's poster carry them
   (`packages/sprites/ART.md`, "The name in the art"). `npm run sprites` compiles them.

Leave Oddboro's name where the office means Oddboro's own: its site's guides, its desktop app, its
search model's release and its sign-in apps. Leave it too in the identifiers that data and installs
made earlier carry, which `product.ts` lists, such as the backup format and a project session's
Claude Code plugin: a new name would orphan what was saved under the old one.
