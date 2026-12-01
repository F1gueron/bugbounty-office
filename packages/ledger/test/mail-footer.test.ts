// Modified for bugbounty-office: see MODIFICATIONS.md.
// The footer every email the office writes ends with: plain words where the
// owner edits, a link only as the email goes. Run with `npm test -w @oddboro/ledger`.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { linkFooter, MAIL_FOOTER, withFooter } from '../src/mail-footer.ts';
import { PRODUCT_NAME, PRODUCT_SITE } from '../src/product.ts';

const linked = `Sent from [${PRODUCT_NAME}](${PRODUCT_SITE})`;

test('the footer is plain words that name this office, added once', () => {
  assert.equal(MAIL_FOOTER, 'Sent from Bug Bounty Office');
  assert.equal(withFooter('Friday works.\n\n'), `Friday works.\n\n${MAIL_FOOTER}`);
  assert.equal(withFooter(`Hi.\n\n${MAIL_FOOTER}`), `Hi.\n\n${MAIL_FOOTER}`);
  assert.equal(withFooter(`Hi.\n\n${linked}`), `Hi.\n\n${linked}`);
  // Oddboro's own line, from before this fork named itself, counts too.
  assert.equal(withFooter('Hi.\n\nSent from Oddboro'), 'Hi.\n\nSent from Oddboro');
  assert.equal(
    withFooter('Hi.\n\nSent from [Oddboro](https://oddboro.com)'),
    'Hi.\n\nSent from [Oddboro](https://oddboro.com)'
  );
});

test('only a last line that is the footer links, as the email goes', () => {
  assert.equal(linkFooter(`Hi.\n\n${MAIL_FOOTER}\n`), `Hi.\n\n${linked}`);
  // The owner deleted it, or wrote the words elsewhere: nothing changes.
  assert.equal(linkFooter('Hi.'), 'Hi.');
  assert.equal(linkFooter(`${MAIL_FOOTER}\n\nThanks`), `${MAIL_FOOTER}\n\nThanks`);
});
