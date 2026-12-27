import {
  Api,
  casePlan as getPlan,
  CasePlan,
  Referral,
  myCases,
  MyCases,
  note as getNote,
  Notice,
  NoteVersions,
  papers as getPapers,
  Papers,
  referrals,
  reminders as getReminders,
  Reminders,
} from 'api';
import { Fetched } from '../fetched';

/**
 * `?draft=demo&state=...`: states that are hard to reach on purpose, for the design check.
 * They start from the real demo evening and work only in demo mode.
 */
export const REASON = 'The clinic is on the phone and nobody from the team is here.';
export const NOTE_ON_ITS_WAY = 'Rosa would like to see Mill Lane 4 in the morning.';
export const NOTICE: Notice = {
  id: 'example',
  staff: 'Amira S.',
  guest: 'Ada',
  at: '2026-12-25T18:40:00Z',
  timezone: 'UTC',
  reason: REASON,
};

export async function caseList(api: Api, page: Fetched<MyCases>, state: string | null) {
  const data = await api.invoke(myCases);
  page.pose(state === 'none' ? { ...data, cases: [] } : data);
}

export async function casePlan(
  api: Api,
  page: Fetched<CasePlan>,
  state: string | null,
  tick: (step: string) => void,
) {
  if (state === 'load-failed') {
    page.pose(null);
    return;
  }
  const plan = await api.invoke(getPlan, { case_ref: 'rosa' });
  const next = plan.goals[0]?.steps.find((step) => !step.done_on);
  if (state === 'no-connection' && next) tick(next.id);
  page.pose(state === 'emergency' ? ada(plan) : plan, state === 'no-connection');
}

function ada(plan: CasePlan): CasePlan {
  const step = (id: string, text: string, due: string | null, done_on: string | null) => ({
    id,
    text,
    due,
    done_on,
    home: false,
  });
  const steps = {
    papers: [step('a', 'Write to the office', null, '2026-12-22')],
    family: [step('b', 'Call the family', '2026-12-30', null)],
  };
  return {
    ...plan,
    guest: 'Ada',
    speaks: '',
    stay: { bed: '2-08', since: '2026-12-24T18:00:00Z', until: null },
    day: 2,
    goals: [
      { area: 'papers', text: 'Get a copy of the birth certificate', steps: steps.papers },
      { area: 'family', text: 'Stay with family', steps: steps.family },
    ],
    notes: [
      {
        id: 'example',
        by: 'Jonas',
        mine: false,
        written_at: '2026-12-23T17:30:00Z',
        text: 'Ada wants to stay with family for a while and will call from there.',
        version: 1,
      },
    ],
    opened_by: [
      { name: 'Amira S.', how: 'with_reason', at: '2026-12-25T18:40:00Z' },
      { name: 'Jonas', how: 'team', at: '2026-12-25T15:20:00Z' },
    ],
    reading_until: '2026-12-25T19:40:00Z',
  };
}

export async function changedNote(api: Api, page: Fetched<NoteVersions>, id: string) {
  const data = await api.invoke(getNote, { note_id: id });
  const older = {
    number: 1,
    text: 'Rosa slept well and wants to work mornings.',
    saved_at: '2026-12-24T16:05:00Z',
  };
  page.pose({ ...data, version: 2, older: [older] });
}

export async function papers(api: Api, page: Fetched<Papers>, ref: string) {
  const data = await api.invoke(getPapers, { case_ref: ref });
  page.pose({
    ...data,
    papers: [{ id: 'example', kind: 'letter', by: 'Jonas', added_at: '2026-12-22T17:30:00Z' }],
  });
}

export async function savedReferral(api: Api, page: Fetched<Referral>, ref: string) {
  const data = await api.invoke(referrals, { case_ref: ref });
  page.pose({
    id: 'example',
    case: data.case,
    to: 'the partner clinic',
    made_at: data.case.now,
    answer: 'none',
    text: 'Rosa has had a cough for two weeks and would like to see a doctor. A Spanish speaker would help.',
    by: 'Amira S.',
    phone: '',
    remind_on: '2026-12-29',
  });
}

export async function reminders(api: Api, page: Fetched<Reminders>, state: string | null) {
  const data = await api.invoke(getReminders);
  const [first, ...rest] = data.reminders;
  if (state === 'none') page.pose({ ...data, reminders: [] });
  else if (state === 'late' && first)
    page.pose({ ...data, reminders: [{ ...first, due: '2026-12-24' }, ...rest] });
  else page.pose(data);
}
