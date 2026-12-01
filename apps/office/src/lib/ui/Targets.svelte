<!--
  The Targets tab: every bug-bounty program in the workspace, and what each one
  needs next. Added for the bug-bounty office (bugbounty/README.md).

  Every target is also a figure on the floor, asleep in the dormitory until a
  real hunt on it runs (lib/floor/targets.ts). Tapping a figure opens its card
  here (`ask`). Who is hacking comes from the page (`hunting`), which asks once
  for the floor and this tab, so a card and its figure agree while the detector
  answers. When it keeps failing, the tab shows nobody hacking after a minute
  and holds the Hack buttons, and the figures stay where they were until it
  answers again. A target is never an Odd: an Odd is a Claude run, and Odds
  cannot hunt.

  A program can have several jobs open at once, such as a finding to check
  again and a report to send. The jobs come from files on disk, and the row
  names the main one. The card lists every one, keyed by its place in the
  list, not its room: two jobs can share a room (a config with no room for
  either kind files both in SEARCH), and Svelte throws on a key held twice.

  The keys of a target (name, jobs, pays...) are the targets file's own, as
  bugbounty/README.md lists them ("The targets file"): the tab reads the file
  as it is.

  Hack starts the real hunt OUTSIDE the office, in Terminal.app, as a process of
  its own that outlives an office restart (POST /api/targets/hack). The office
  only launches it: no request to a target ever leaves from here.
-->
<script module lang="ts">
  /**
   * The last ask acted on. It lives outside the component: folding the pane
   * away unmounts the tab, and coming back must not reopen an old card.
   */
  let lastAsk = 0;
</script>

<script lang="ts">
  import { tick, untrack } from 'svelte';
  import { call } from './api.ts';
  import type { Hunting, TargetAsk } from './windows.svelte.ts';

  /** One open job: its room's name, the plan room it stands for, who works it, and what it is. */
  type Job = { planRoom: string; room: string; agent: string; summary: string };
  type Target = {
    handle: string;
    name: string;
    blocked: boolean;
    blockedReason?: string | null;
    /** Days since the program's STATUS.md changed, null without one. */
    statusAgeDays?: number | null;
    nextStep?: string | null;
    title?: string | null;
    /** Whether it pays bounties, null when the exporter's program list does not name it. */
    pays?: boolean | null;
    /** `open` or `paused`. */
    submissionState?: string | null;
    reports: number;
    openReports: number;
    resolvedReports: number;
    duplicateReports: number;
    /** What it paid, in dollars. */
    bountyTotal: number;
    /** Something waiting on you for this program, from the exporter; null for nothing. */
    task?: string | null;
    /** Bug classes the exporter suggests for it, shown on its card. */
    vulnClasses: string[];
    jobs: Job[];
    mainJob: Job;
  };
  type Doc = {
    generated?: string;
    programCount?: number;
    jobCount?: number;
    bountyTotal?: number;
    openReports?: number;
    reports?: number;
    targets: Target[];
    error?: string;
    hint?: string;
    path?: string;
    /** The office config's rooms: name to plan room, the dormitory among them. */
    rooms?: Record<string, string>;
  };
  /**
   * The office's answer to a Hack. A refusal throws with the office's own words
   * (`call`). `run` is the whole line to start the hunt by hand, given when the
   * office opens no Terminal (`launch.terminal` off in its config).
   */
  type Launch = { launched?: boolean; command?: string; script?: string; run?: string };

  let {
    ask,
    hunting
  }: {
    /** A figure tapped on the floor: its card opens here. `n` bumps on every tap. */
    ask: TargetAsk;
    /** Who is hacking now, as the page last heard it. */
    hunting: Hunting;
  } = $props();
  /**
   * A launch holds its button this long: a new hunt takes a while to show as
   * live, and a second click would start a second session on the same program.
   */
  const HOLD_MS = 10 * 60_000;
  const LAUNCHED_KEY = 'oddboro.targets.launched';

  let doc = $state<Doc | null>(null);
  let loading = $state(true);
  let query = $state('');
  let onlyBlocked = $state(false);
  let onlyTask = $state(false);
  let onlyOpen = $state(false);
  let onlyLive = $state(false);
  let roomFilter = $state('');
  let openHandle = $state<string | null>(null);
  let notice = $state<string | null>(null);
  /** The clock the Hack buttons wait on, moved by each answer on who is hacking. */
  let clock = $state(Date.now());
  /** When this viewer last launched each target, kept so a reload still holds the button. */
  let launched = $state<Record<string, number>>(readLaunched());
  /** The target whose Hack is on its way to the office. */
  let launching = $state<string | null>(null);
  /** The office's last word on a Hack, shown on that target's card. */
  let outcome = $state<{ handle: string; ok: boolean; text: string; command?: string } | null>(
    null
  );
  let listBox = $state<HTMLElement>();

  /**
   * The tab's own words: the room chips it shows first, in this order, the
   * card's labels for the targets file's fields, and how a `task` reads.
   */
  const ROOM_ORDER = ['SEARCH', 'VERIFY', 'REPORTS', 'NEEDS MORE INFO'];
  const LABEL = {
    status: 'Program status',
    open: 'Open reports',
    bounties: 'Bounties',
    classes: 'Bug classes',
    unlisted: 'not in the programs CSV'
  };
  const taskText = (task: string) => task;
  /**
   * A chip per room of the office config: the ones above in their order, then
   * any other room it names. The dormitory is where nobody works, so no chip.
   */
  const roomChips = $derived.by(() => {
    const rooms = doc?.rooms;
    if (!rooms) return ROOM_ORDER;
    const names = Object.keys(rooms).filter((n) => n !== 'DORMITORY');
    return [
      ...ROOM_ORDER.filter((s) => names.includes(s)),
      ...names.filter((n) => !ROOM_ORDER.includes(n))
    ];
  });

  async function load() {
    loading = true;
    try {
      doc = await call<Doc>('/api/targets');
    } catch (e) {
      doc = { targets: [], error: e instanceof Error ? e.message : String(e) };
    }
    loading = false;
  }
  load();

  // The clock moves with each answer, so a held button frees itself with no timer of its own.
  $effect(() => {
    void hunting;
    clock = Date.now();
  });

  /**
   * The hunt on this target now, if one runs. Own keys only: a handle such as
   * "constructor" finds nothing of Object's.
   */
  const liveOf = (handle: string) =>
    Object.hasOwn(hunting.live, handle) ? hunting.live[handle] : undefined;

  // A figure tapped on the floor: every filter off, so its card shows, open and in view.
  $effect(() => {
    const n = ask.n;
    const want = ask.handle;
    // Until the list has loaded there is no card to show: this runs again then.
    if (!want || n === lastAsk || loading) return;
    lastAsk = n;
    untrack(() => {
      query = '';
      onlyBlocked = onlyTask = onlyOpen = onlyLive = false;
      roomFilter = '';
      openHandle = want;
      notice = doc?.targets.some((t) => t.handle === want)
        ? null
        : `${want} is not in the targets file.`;
    });
    void tick().then(() => reveal(want));
  });

  /**
   * Scroll the list so the target's row sits at its top, with the open card
   * below it. At once, not smoothly: on a long list a smooth scroll takes a
   * second, and the tap on the floor asked for this card now.
   */
  function reveal(handle: string) {
    const row = listBox?.querySelector<HTMLElement>(`[data-handle="${CSS.escape(handle)}"]`);
    if (!listBox || !row) return;
    listBox.scrollTop += row.getBoundingClientRect().top - listBox.getBoundingClientRect().top;
  }

  function readLaunched(): Record<string, number> {
    try {
      const kept = JSON.parse(localStorage.getItem(LAUNCHED_KEY) ?? '{}') as Record<
        string,
        unknown
      >;
      const now = Date.now();
      return Object.fromEntries(
        Object.entries(kept).filter(
          (e): e is [string, number] => typeof e[1] === 'number' && now - e[1] < HOLD_MS
        )
      );
    } catch {
      // Private window, or nothing kept yet.
      return {};
    }
  }

  function remember(handle: string) {
    launched = { ...launched, [handle]: Date.now() };
    try {
      localStorage.setItem(LAUNCHED_KEY, JSON.stringify(launched));
    } catch {
      // Private window: the button holds for this visit only.
    }
  }

  /**
   * Launch the real hunt on this target, in Terminal.app, outside the office.
   * The office refuses a second one on a target already being hacked or just
   * launched (409), a handle it does not know (400), and a launch when it
   * cannot tell who is hacking (503): its words show here.
   */
  async function hack(t: Target) {
    launching = t.handle;
    outcome = null;
    try {
      const b = await call<Launch>('/api/targets/hack', { handle: t.handle, launch: true });
      if (b.launched) {
        remember(t.handle);
        outcome = { handle: t.handle, ok: true, text: 'Launched in Terminal.', command: b.command };
      } else
        outcome = {
          handle: t.handle,
          ok: false,
          // The whole line, never the bare command: run elsewhere, a hunt would miss the
          // workspace's rules, the detector would not see it, and no lock would hold the program.
          text: b.run
            ? 'The office opened no Terminal. Run this exactly as shown, in a terminal:'
            : 'The office opened no Terminal.',
          command: b.run
        };
    } catch (e) {
      const text = e instanceof Error ? e.message : String(e);
      // A page in place of the office's words, as from a proxy in front of it: not worth showing.
      outcome = {
        handle: t.handle,
        ok: false,
        text: text.trimStart().startsWith('<') ? 'The office refused with an error page.' : text
      };
    }
    launching = null;
  }

  /** Whether the exporter gives any program a task: the "needs you" filter and the card's row show only then. */
  const anyTask = $derived((doc?.targets ?? []).some((t) => t.task));
  const shown = $derived(
    (doc?.targets ?? []).filter((t) => {
      if (onlyBlocked && !t.blocked) return false;
      if (onlyTask && anyTask && !t.task) return false;
      if (onlyOpen && !t.openReports) return false;
      if (onlyLive && !liveOf(t.handle)) return false;
      if (roomFilter && t.mainJob.room !== roomFilter) return false;
      const q = query.trim().toLowerCase();
      return !q || (t.handle + ' ' + t.name).toLowerCase().includes(q);
    })
  );
  /** How many people each room would hold if every target were hunted at once: one per target. */
  const byRoom = $derived.by(() => {
    const n = new Map<string, number>();
    for (const t of doc?.targets ?? []) n.set(t.mainJob.room, (n.get(t.mainJob.room) ?? 0) + 1);
    return n;
  });
  /** How many targets in the list are being hacked now. */
  const liveCount = $derived((doc?.targets ?? []).filter((t) => liveOf(t.handle)).length);

  function lastLooked(d?: number | null) {
    if (d == null) return 'no STATUS yet';
    return d === 0 ? 'today' : d === 1 ? 'yesterday' : `${d} days ago`;
  }
  function payStatus(t: Target) {
    if (t.pays == null) return LABEL.unlisted;
    if (!t.pays) return 'does not pay';
    if (t.submissionState === 'paused') return 'pays · submissions PAUSED';
    return 'live · pays';
  }
  function resolvedRate(t: Target) {
    const c = t.resolvedReports + t.duplicateReports;
    return c ? Math.round((100 * t.resolvedReports) / c) : null;
  }
  function ago(when: number) {
    const min = Math.floor((clock - when) / 60_000);
    return min < 1 ? 'just now' : `${min} min ago`;
  }
</script>

<div class="flex h-full min-h-0 flex-col">
  <div class="shrink-0 border-b border-hairline p-3">
    <div class="flex flex-wrap items-baseline gap-x-4 gap-y-1">
      <h2 class="text-base font-semibold text-ink">Targets</h2>
      {#if doc && !doc.error}
        <p class="text-xs text-muted">
          {doc.programCount} programs · {doc.jobCount} jobs · ${(
            doc.bountyTotal ?? 0
          ).toLocaleString('en-US')} earned · {doc.reports} reports ·
          {doc.openReports} waiting on H1
        </p>
      {/if}
      <button
        class="ms-auto rounded-full bg-raise px-3 py-1 text-xs hover:bg-sea/20"
        onclick={load}
      >
        Reload
      </button>
    </div>

    <div class="mt-2 flex flex-wrap items-center gap-1.5">
      <input
        id="bb-target-search"
        class="min-w-36 flex-1 rounded-full bg-raise px-3 py-1 text-sm text-ink"
        placeholder="search a target…"
        bind:value={query}
      />
      <button
        class="rounded-full px-2.5 py-1 text-xs {onlyLive
          ? 'bg-sea/30 text-ink'
          : 'bg-raise text-muted'}"
        aria-pressed={onlyLive}
        onclick={() => (onlyLive = !onlyLive)}>hacking now{liveCount ? ` ${liveCount}` : ''}</button
      >
      <button
        class="rounded-full px-2.5 py-1 text-xs {onlyBlocked
          ? 'bg-sea/30 text-ink'
          : 'bg-raise text-muted'}"
        aria-pressed={onlyBlocked}
        onclick={() => (onlyBlocked = !onlyBlocked)}>blocked</button
      >
      {#if anyTask}
        <button
          class="rounded-full px-2.5 py-1 text-xs {onlyTask
            ? 'bg-sea/30 text-ink'
            : 'bg-raise text-muted'}"
          aria-pressed={onlyTask}
          onclick={() => (onlyTask = !onlyTask)}>needs you</button
        >
      {/if}
      <button
        class="rounded-full px-2.5 py-1 text-xs {onlyOpen
          ? 'bg-sea/30 text-ink'
          : 'bg-raise text-muted'}"
        aria-pressed={onlyOpen}
        onclick={() => (onlyOpen = !onlyOpen)}>open report</button
      >
    </div>

    <div class="mt-1.5 flex flex-wrap gap-1">
      {#each roomChips as s (s)}
        {@const n = byRoom.get(s) ?? 0}
        <button
          class="rounded-full px-2 py-0.5 text-[10px] {roomFilter === s
            ? 'bg-sea/30 text-ink'
            : 'bg-raise text-muted'}"
          aria-pressed={roomFilter === s}
          onclick={() => (roomFilter = roomFilter === s ? '' : s)}>{s} {n}</button
        >
      {/each}
    </div>

    {#if notice}
      <p class="mt-2 rounded-lg bg-sea/15 px-3 py-1.5 text-xs text-ink">{notice}</p>
    {/if}
    {#if !hunting.known && hunting.why}
      <p class="mt-2 text-xs text-coral">Cannot tell who is hacking now: {hunting.why}</p>
    {/if}
  </div>

  <div class="min-h-0 flex-1 overflow-y-auto" bind:this={listBox}>
    {#if loading}
      <p class="p-4 text-sm text-muted">Reading the workspace…</p>
    {:else if doc?.error}
      <div class="p-4 text-sm">
        <p class="text-ink">{doc.error}</p>
        {#if doc.hint}
          <p class="mt-2 text-muted">What writes it:</p>
          <pre class="mt-1 overflow-x-auto rounded-lg bg-raise p-2 text-xs">{doc.hint}</pre>
        {/if}
      </div>
    {:else}
      <ul class="divide-y divide-hairline">
        {#each shown as t (t.handle)}
          {@const isOpen = openHandle === t.handle}
          {@const hunt = liveOf(t.handle)}
          <li data-handle={t.handle}>
            <button
              class="flex w-full items-center gap-2 px-3 py-2 text-start hover:bg-raise/60"
              onclick={() => (openHandle = isOpen ? null : t.handle)}
            >
              <span class="min-w-0 flex-1">
                <span class="block truncate text-sm text-ink">{t.handle}</span>
                <span class="block truncate text-xs text-muted">
                  {t.mainJob.room}{t.jobs.length > 1 ? ` (+${t.jobs.length - 1})` : ''} ·
                  {lastLooked(t.statusAgeDays)}{t.bountyTotal ? ` · $${t.bountyTotal}` : ''}
                </span>
              </span>
              {#if hunt}
                <span
                  class="shrink-0 rounded-full bg-sea/30 px-2 py-0.5 text-[10px] whitespace-nowrap text-ink"
                  >hacking now · {hunt.room}</span
                >
              {/if}
              {#if t.jobs.length > 1}
                <span class="rounded-full bg-raise px-2 py-0.5 text-[10px] text-muted"
                  >{t.jobs.length} jobs</span
                >
              {/if}
              {#if t.openReports}
                <span class="rounded-full bg-raise px-2 py-0.5 text-[10px] text-muted"
                  >{t.openReports} open</span
                >
              {/if}
              {#if t.blocked}<span class="text-xs" title="blocked">🔒</span>{/if}
            </button>

            {#if isOpen}
              {@const rate = resolvedRate(t)}
              {@const recent = clock - (launched[t.handle] ?? -Infinity) < HOLD_MS}
              <div class="bg-raise/40 px-3 pt-1 pb-3 text-xs">
                <p class="mb-2 text-sm text-ink">{t.name}</p>
                <dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
                  <dt class="text-muted">Last looked at</dt>
                  <dd class="text-ink">{lastLooked(t.statusAgeDays)}</dd>
                  <dt class="text-muted">{LABEL.status}</dt>
                  <dd class="text-ink">{payStatus(t)}</dd>
                  <dt class="text-muted">{LABEL.open}</dt>
                  <dd class="text-ink">
                    {t.openReports ? `${t.openReports} waiting on HackerOne` : 'none'}
                  </dd>
                  {#if anyTask}
                    <dt class="text-muted">Your task</dt>
                    <dd class="text-ink">{t.task ? taskText(t.task) : 'none'}</dd>
                  {/if}
                  <dt class="text-muted">{LABEL.bounties}</dt>
                  <dd class="text-ink">${t.bountyTotal.toLocaleString('en-US')}</dd>
                  <dt class="text-muted">Reports</dt>
                  <dd class="text-ink">
                    {t.reports} sent{rate !== null
                      ? ` · ${rate}% resolved (${t.resolvedReports}/${t.resolvedReports + t.duplicateReports})`
                      : ''}
                  </dd>
                  {#if t.vulnClasses.length}
                    <dt class="text-muted">{LABEL.classes}</dt>
                    <dd class="text-ink">{t.vulnClasses.join(' · ')}</dd>
                  {/if}
                </dl>

                <p class="mt-2 text-muted">
                  {t.jobs.length === 1 ? 'One job' : `${t.jobs.length} jobs at once`}
                </p>
                <ul class="mt-1 space-y-1">
                  {#each t.jobs as j, i (i)}
                    <li class="flex gap-2">
                      <span class="shrink-0 rounded-full bg-raise px-2 py-0.5 text-[10px] text-ink"
                        >{j.room}</span
                      >
                      <span class="min-w-0 text-muted"
                        >{j.summary} <span class="opacity-70">· {j.agent}</span></span
                      >
                    </li>
                  {/each}
                </ul>

                {#if t.nextStep}
                  <p class="mt-2 text-muted">Next step</p>
                  <p class="mt-0.5 text-ink">{t.nextStep}</p>
                {/if}
                {#if t.blocked && t.blockedReason}
                  <p class="mt-2 text-muted">What is blocking it</p>
                  <p class="mt-0.5 text-ink">{t.blockedReason}…</p>
                {/if}

                <button
                  class="mt-3 w-full rounded-full bg-sea/30 px-3 py-1.5 text-xs text-ink hover:bg-sea/50 disabled:opacity-50"
                  disabled={!hunting.known || !!hunt || launching === t.handle || recent}
                  title="Starts the hunt in Terminal.app, outside the office"
                  onclick={() => hack(t)}
                >
                  {launching === t.handle
                    ? 'Launching…'
                    : hunt
                      ? `Hacking now · ${hunt.room}`
                      : !hunting.known
                        ? 'Checking who is hacking…'
                        : recent
                          ? `Launched ${ago(launched[t.handle])} · free again after 10 min`
                          : 'Hack in Terminal'}
                </button>
                {#if outcome?.handle === t.handle}
                  <p class="mt-2 {outcome.ok ? 'text-ink' : 'text-coral'}">{outcome.text}</p>
                  {#if outcome.command}
                    <pre
                      class="mt-1 rounded-lg bg-raise p-2 text-[10px] break-all whitespace-pre-wrap text-ink">{outcome.command}</pre>
                  {/if}
                {/if}
              </div>
            {/if}
          </li>
        {:else}
          <li class="p-4 text-sm text-muted">No target matches that filter.</li>
        {/each}
      </ul>
    {/if}
  </div>
</div>
