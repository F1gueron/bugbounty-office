// The bug-bounty routes serve the target list and who is hacking right now.
// Oddboro lets every read through (guardOffice's READS), and Vite's dev CORS
// echoes any localhost origin, so a page served on another local port could
// read both. A read from a browser must come from the office's own page. A
// request with no browser headers at all (curl, a script) is the owner on this
// computer, who can read the same files anyway, so it passes.

/** A 403 for a browser read that does not come from the office's own page, else null. */
export function refuseCrossSiteRead(request: Request): Response | null {
  const site = request.headers.get('sec-fetch-site');
  // 'none' is the owner typing the address; every other value but same-origin is another page.
  if (site !== null && site !== 'same-origin' && site !== 'none') return deny();
  const origin = request.headers.get('origin');
  if (origin !== null && URL.parse(origin)?.host !== request.headers.get('host')) return deny();
  return null;
}

const deny = () =>
  new Response("Only the office's own page can read this", {
    status: 403,
    headers: { 'content-type': 'text/plain; charset=utf-8' }
  });
