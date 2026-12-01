// This fork's own name, and where it lives. Oddboro is New Altitude's name:
// its license covers the code, not the name, and a fork needs a name of its
// own. Every place the office names itself reads PRODUCT_NAME, or PRODUCT_SLUG
// where a name takes no spaces: its pages, notifications, backups, emails and
// events, and the client and server names in its MCP and Codex handshakes. A
// place that names Oddboro's site, app, release, sign-in or other services
// keeps Oddboro's name, since those stay Oddboro's. So do the identifiers that
// data and installs made earlier already carry, which a new name would orphan
// or break: the folders, files, variables and keychain entries this fork
// shares with Oddboro (~/.oddboro, ODDBORO_*), the login service
// (com.oddboro.office), the backup format (.oddboro files), the browser's
// storage keys, the plugin a project session installs in Claude Code
// (oddboro-project-<id>, which Claude Code keys by name) and its
// oddboro_project tools, and the gateway's oddboro_title and oddboro_why
// arguments. So do names only the code reads, such as the @oddboro/ packages.
// No imports, so the page reads it too.

/** What the office calls itself: its tab title, its panel, its notifications and its files. */
export const PRODUCT_NAME = 'Bug Bounty Office';

/**
 * PRODUCT_NAME in lowercase, with a hyphen for each space, where a name takes
 * no spaces: the client and server names the office gives other software in
 * an MCP or Codex App Server handshake, and its support report's file name.
 */
export const PRODUCT_SLUG = PRODUCT_NAME.toLowerCase().replaceAll(' ', '-');

/** This fork on GitHub, as owner and name: where the office files a bug report. */
export const PRODUCT_REPO = 'F1gueron/bugbounty-office';

/** This fork's page, for what names it to others: an email's last line, an event's, a user agent. */
export const PRODUCT_SITE = `https://github.com/${PRODUCT_REPO}`;
