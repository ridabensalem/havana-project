import { Api, Report, reports } from 'api';
import { Fetched } from '../fetched';

/** Invented, for the design check. In the demo nobody has moved into a home yet. */
export async function withHomes(api: Api, page: Fetched<Report>): Promise<void> {
  const data = await api.invoke(reports, { nights: 7 });
  const homes = { few_guests: false, moved_in: 14, still_home: 9, days: 74 };
  page.pose({ ...data, shelters: data.shelters.map((one) => ({ ...one, homes })) });
}
