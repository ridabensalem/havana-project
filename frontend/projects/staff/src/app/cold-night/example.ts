import { ColdNight, TeamRidePlan } from 'api';

const on = (time: string) => `2026-12-25T${time}:00Z`;

/** A night that never gets cold enough. */
const MILD = [
  -1, -1.6, -2.2, -2.6, -2.9, -3.2, -3.5, -3.8, -4, -3.8, -3.5, -3.1, -2.6, -1.9, -1.1, -0.3,
];

/** Invented. Only for the design check, and only in demo mode. */
export function pose(night: ColdNight, state: string | null): ColdNight {
  const plan = night.plan;
  switch (state) {
    case 'turned-away':
      return {
        ...night,
        promise: {
          ...{ asked: 10, have_bed: 7, on_the_way: 1, turned_away: 1, waiting: 1 },
          gone: [
            {
              name: 'Man, green coat',
              place: 'the bus station',
              refused_at: on('18:32'),
              team: 'Team Station',
            },
          ],
        },
      };
    case 'closed-early':
      return {
        ...night,
        plan: plan && {
          ...plan,
          is_open: false,
          closed_at: on('18:40'),
          closed_by: 'Helena M.',
          close_reason: 'The forecast was wrong.',
        },
      };
    case 'no-plan':
      return {
        ...night,
        plan: null,
        readings: night.readings.map((hour, place) => ({
          ...hour,
          temperature: MILD[place] ?? 0,
        })),
        shelters: night.shelters.map((shelter) => ({
          ...shelter,
          extra: shelter.extra && { ...shelter.extra, ready: 0 },
        })),
      };
    default:
      return night;
  }
}

export function poseRide(ride: TeamRidePlan): TeamRidePlan {
  const person = { bed_held: false, held_at: null, ride_with: null, ride_at: null };
  return {
    ...ride,
    people: [
      ...ride.people.filter((one) => one.name === 'Emre'),
      {
        ...person,
        ...{ id: 'green', name: 'Man, green coat', place: 'Bus station', asked_at: on('18:31') },
        comes_along: true,
      },
      {
        ...person,
        ...{ id: 'blue', name: 'Woman, blue bag', place: 'River path', asked_at: on('18:35') },
        ...{ comes_along: false, bed_held: true, held_at: 'Linden House' },
      },
    ],
  };
}
