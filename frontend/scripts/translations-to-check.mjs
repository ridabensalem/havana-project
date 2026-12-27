/*
 * Writes docs/TRANSLATIONS-TO-CHECK.md from the text files, so the list always shows what
 * the apps really say. "--check" only says whether the list is up to date.
 */
import { readFileSync, writeFileSync } from 'node:fs';

const FILE = new URL('../../docs/TRANSLATIONS-TO-CHECK.md', import.meta.url);

/** What goes wrong if the translation is wrong, and the sentences that could cause it. */
const RISKS = [
  {
    heading: 'A bed that is not confirmed',
    harm: 'Someone waits outside, or travels through the cold, for a bed that does not exist. "Asked for", "sent", "held" and "confirmed" must be four clearly different words.',
    outreach:
      'bar.offline bar.offline0 bar.sending box.bed-unsent box.sentText box.change-unsent box.confirmed box.heldText box.was-held box.lapsed box.declined box.declinedText contact.wantsBed contact.answerLater saved.bed saved.sentBed saved.waitText',
    staff:
      'beds.title.held beds.title.unanswered beds.text.held beds.text.heldHour beds.holdEnds beds.holdEndsHour beds.request.noBedFor newGuest.unanswered.title newGuest.beds.cleaning newGuest.saved.held newGuest.saved.heldMany arrivals.noBed arrivals.holdEnds arrivals.theHoldHasEnded arrivals.stillFree arrivals.notFree',
  },
  {
    heading: 'Finding help tonight',
    harm: 'Someone does not call, because they think they need papers or that the desk is closed.',
    public: 'bed.need bed.call bed.anyHour',
    outreach: 'pin.tryFirst box.callDesk tonight.plan tonight.planOnly',
    staff:
      'beds.coldNight beds.coldNightOnly tonight.heading tonight.plan tonight.gone tonight.remind tonight.promise tonight.notToldYet ride.asked ride.notHeld ride.heldAt ride.heldElsewhere ride.holdsNothing ride.notSavedYet extraBeds.notOnBoard extraBeds.onBoard extraBeds.until',
  },
  {
    heading: 'Records that get lost',
    harm: 'A worker deletes the only record of a person outside, or believes that something was saved.',
    outreach:
      'signOut.unsent signOut.lost signOut.lookFirst signOut.waitFirst signOut.delete signOut.text pin.forgetting pin.lost pin.startAgain pin.delete',
    staff:
      'arrivals.notSavedYet cases.notSavedYet cases.problem.changed_meanwhile cases.problem.refused',
  },
  {
    heading: 'Consent and who can read something',
    harm: 'A guest agrees to something they did not mean, or tells us something they would have kept to themselves. These sentences are read aloud. "No" must stay as easy as "yes".',
    staff:
      'newGuest.consent.heading newGuest.consent.hint newGuest.consent.what newGuest.consent.who newGuest.consent.notShared arrivals.food.agrees cases.onlyTeamReads cases.teamCanAlwaysRead cases.noteHint cases.agreesCopy cases.agreesShare cases.onlyWhatTheyNeed guestData.theirsHint guestData.file.consent guestData.file.yes guestData.file.no guestData.file.notHere',
    public: 'form.privacy gift.text mine.key given.keep giveMoney.number',
  },
  {
    heading: 'Food that can make someone ill',
    harm: 'The kitchen cooks the wrong meal. The words for nuts and for diabetes matter most.',
    staff: 'foodNeed kitchen.few arrivals.food.what',
  },
  {
    heading: 'A secret address',
    harm: 'Someone writes down where a protected shelter is.',
    staff:
      'beds.protected shelters.secret shelters.isSecret tonight.shelter.protected ride.protected shelters.isSecretHint shelters.noAddress shelters.notPublic volunteers.protected volunteers.publicHint',
  },
  {
    heading: 'Two people, or one',
    harm: 'Two guests are linked as one, or a record is deleted for good.',
    staff:
      'newGuest.match newGuest.saved.done newGuest.saved.refused guestData.deleteQuestion guestData.deleteWhat guestData.noUndo cases.deleteHint cases.deleteForGood',
    outreach: 'compare',
  },
  {
    heading: 'A home, and who pays the rent',
    harm: 'A guest believes that a home is theirs when nobody said yes, or that we pay longer than we do.',
    staff:
      'homes.decidesHint homes.line homes.yesHint homes.problem.not_accepted homes.otherSent moveIn.pays moveIn.paysAll moveIn.onlyYesHint moveIn.bed atHome.hint atHome.wePay atHome.helpFrom guestData.file.home guestData.file.homeHelp',
  },
  {
    heading: 'Money that people give',
    harm: 'Someone thinks that they gave real money, or that the receipt counts for their taxes.',
    public: 'giveMoney.test giveMoney.testHint giveMoney.pay given.proof gift.left gift.partOf',
  },
  {
    heading: 'Emergency access',
    harm: 'Someone opens a private case without understanding that the reason is recorded and the manager is told.',
    staff:
      'cases.needsReason cases.recorded cases.recordedHint cases.openForHour cases.emergency.reason',
  },
];

function flat(value, path = '', all = new Map()) {
  for (const [key, inner] of Object.entries(value)) {
    if (typeof inner === 'string') all.set(path + key, inner);
    else flat(inner, `${path}${key}.`, all);
  }
  return all;
}

const cell = (text) => text.replaceAll('|', '\\|').replaceAll('\n', ' ').trim();

function rows(app, wanted) {
  const [en, ar, fr] = ['en', 'ar', 'fr'].map((language) => {
    const file = new URL(`../projects/${app}/src/i18n/${language}.json`, import.meta.url);
    return flat(JSON.parse(readFileSync(file, 'utf8')));
  });
  return wanted.split(' ').flatMap((name) => {
    const keys = [...en.keys()].filter((key) => key === name || key.startsWith(name + '.'));
    if (!keys.length) throw new Error(`${app} has no text "${name}"`);
    return keys.map((key) => {
      const texts = [en, ar, fr].map((language) => cell(language.get(key) ?? ''));
      return `| \`${app}: ${key}\` | ${texts.join(' | ')} | |`;
    });
  });
}

const parts = RISKS.map(({ heading, harm, ...apps }) => {
  const table = Object.entries(apps).flatMap(([app, wanted]) => rows(app, wanted));
  return `## ${heading}\n\n${harm}\n\n| Where | English | Arabic | French | Correct? |\n| --- | --- | --- | --- | --- |\n${table.join('\n')}\n`;
});

const text = `<!-- Written by frontend/scripts/translations-to-check.mjs. Change the text files, not this list. -->

# Translations to check

**All Arabic and French texts are drafts made by a machine.** Only the Arabic outreach page that was drawn in the design was approved, and that too as a drawing. A native speaker must read at least the sentences below before anybody uses the system in these languages. A mistake in them could harm a guest.

How to correct a text: change it in \`frontend/projects/<app>/src/i18n/ar.json\` or \`fr.json\`, then run \`npm run translations\` in \`frontend\`. Remove the \`$draft\` line at the top of a file when all of it has been read.

What the signs mean: \`{{name}}\` is filled in by the app and must stay. \`{n, plural, one {…} other {…}}\` holds one text for each kind of number. Arabic has six: zero, one, two, few (3 to 10), many (11 to 99) and other.

Questions for the reader:

- Arabic speaks to one man and calls a guest "he", as the approved page does. Is there a better way that is still short?
- Is "نوبة" the right word for a volunteer's shift, and "حجز" for a bed that is held for 15 minutes?
- French says "la personne" for a guest in most places. Does it sound respectful?
- The chart in the reports writes the days without their article ("خميس"), because the full names do not fit on a phone.
- The emails to volunteers are in \`backend/modules/volunteers/emails.py\`. The first one must say that the shift is not theirs yet. The one that asks for help at night must say that only the first person who presses the link gets the shift.

${parts.join('\n')}`;

if (!process.argv.includes('--check')) {
  writeFileSync(FILE, text);
  console.log('Wrote docs/TRANSLATIONS-TO-CHECK.md.');
} else if (readFileSync(FILE, 'utf8') !== text) {
  console.error('docs/TRANSLATIONS-TO-CHECK.md is out of date. Run "npm run translations".');
  process.exit(1);
}
