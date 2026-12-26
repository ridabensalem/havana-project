import { Translate } from '../beds/sentences';

/** The actions that the audit trail has words for. Anything newer is called "Something else". */
export const KNOWN_ACTIONS: readonly string[] = [
  'account_ended',
  'account_made',
  'arrivals_viewed',
  'bed_added',
  'bed_asked_for',
  'bed_closed',
  'bed_held',
  'bed_opened',
  'bed_ready',
  'bed_request_ended',
  'bed_request_refused',
  'board_viewed',
  'case_closed_early',
  'case_deleted',
  'case_not_found',
  'case_opened',
  'case_opened_with_reason',
  'case_started',
  'case_team_joined',
  'case_team_left',
  'checked_in',
  'checked_out',
  'food_needs_saved',
  'guest_completed',
  'guest_data_copied',
  'guest_deleted',
  'guest_deleted_on_request',
  'guest_moved',
  'guest_registered',
  'guest_viewed',
  'guests_merged',
  'hold_released',
  'keep_apart_ended',
  'keep_apart_set',
  'keeping_changed',
  'merge_undone',
  'note_added',
  'note_changed',
  'paper_added',
  'paper_deleted',
  'paper_opened',
  'password_chosen',
  'phone_removed',
  'plan_changed',
  'plan_step_done',
  'plan_step_undone',
  'referral_answered',
  'referral_made',
  'role_ended',
  'role_given',
  'room_added',
  'shelter_added',
  'sign_in_failed',
  'signed_in',
  'signed_out',
  'staff_created',
  'step_done',
  'step_undone',
  'suggestion_not_followed',
  'two_steps_set_up',
];

/** "role_given:case_worker" is "Role given: case worker". */
export function actionText(t: Translate, action: string): string {
  const [name, role] = action.split(':');
  const known = name && KNOWN_ACTIONS.includes(name) ? name : 'other';
  const text = t('audit.action.' + known);
  if (!role) return text;
  const job = t('role.' + role);
  return t('audit.withRole', { text, role: job.charAt(0).toLowerCase() + job.slice(1) });
}
