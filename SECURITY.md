<!-- Modified for bugbounty-office: see MODIFICATIONS.md. -->

# Security

## Report a vulnerability

Report it privately on GitHub: open this repository's **Security** tab and press **Report a
vulnerability**. Only the maintainers see it. Please don't open a public issue or pull request for a
security problem. If that button is not there, open an issue that only asks for a private way to
report, and leave every detail of the problem out of it.

A good report says:

1. What the problem is, and what someone could do with it.
2. How to reproduce it, step by step.
3. The commit you found it in.

We confirm we have your report, look into it, and keep you posted while we fix it. When the fix is
in, we publish an advisory and credit you, unless you would rather not be named.

## Supported versions

Only the latest commit on `main`. There are no releases to patch.

## Scope

In scope, what this fork adds or changes (`MODIFICATIONS.md` lists every file):

- The bug-bounty routes of the office (`apps/office/src/routes/api/targets/`), above all the Hack
  button's checks and the script it writes.
- The kit in `bugbounty/`: the config, the exporter, the detector and the dormitory generator.
- Anything else this fork changed that lets another page, user or process read your program list or
  start a hunt.

Out of scope:

- Oddboro itself, where this fork did not change it. Report those to New Altitude, as
  [Oddboro's security policy](https://github.com/New-Altitude/Oddboro/security/policy) says.
- Claude Code. Report those to Anthropic.
- A vulnerability you found in a bug-bounty program's assets while hunting. Report it to that
  program, under its rules, never here.
