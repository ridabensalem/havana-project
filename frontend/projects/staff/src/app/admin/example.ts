import { AccountChange, AuditEvent } from 'api';

/** Invented. Only for the design check, and only in demo mode. */
export const NEW_PERSON = {
  name: 'Nadia W.',
  email: 'nadia@example.org',
  role: 'intake_worker',
  site: 'harbour-street',
  until: '',
} as const;

export const NEW_SECRET = {
  name: 'Nadia W.',
  email: 'nadia@example.org',
  password: 'maple-river-candle-47',
};

const row = (
  time: string,
  action: string,
  staff: string,
  guest: string | null,
  more: Partial<AuditEvent> = {},
): AuditEvent => ({
  id: time,
  at: `2026-12-25T${time}:00Z`,
  action,
  staff,
  guest,
  about: null,
  reason: '',
  site: 'Harbour Street',
  ...more,
});

/** Edits by visitors of the demo stay for ever, so the real list looks different each evening. */
export const CHANGES: readonly AccountChange[] = [
  { action: 'role_given:intake_worker', by: 'Vera L.', at: '2026-09-01T00:01:00Z' },
  { action: 'account_made', by: 'Vera L.', at: '2026-09-01T00:00:00Z' },
];

export const TRAIL: readonly AuditEvent[] = [
  row('18:36', 'bed_held', 'Dana K.', 'G-7Q2F4M'),
  row('18:32', 'bed_held', 'Dana K.', 'G-M4KDX9'),
  row('17:12', 'case_opened', 'Amira S.', 'G-R7WAC3'),
  row('16:48', 'case_opened_with_reason', 'Dana K.', 'G-R7WAC3', {
    reason: 'Guest is ill and asked us to call their sister',
  }),
  row('15:05', 'checked_out', 'Dana K.', 'G-3HTCNE'),
  row('11:20', 'guests_merged', 'Dana K.', 'G-Y4PNRU'),
  row('09:02', 'signed_in', 'Tomas R.', null, { site: null }),
  row('08:15', 'role_given:case_worker', 'Vera L.', null, { about: 'Jonas' }),
];
