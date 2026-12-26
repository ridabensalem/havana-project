# 10. Kitchen numbers when few guests stay, and the stock book

## Context

The kitchen gets numbers, never names. But if five guests stay and one needs food for diabetes, everyone at the table can guess who. The approved design shows "Soft food 1" with 22 guests, so small numbers alone cannot be the reason to hide something.

## Choice

- **With fewer than 10 people in or expected, the API sends no food-need numbers.** It says only that there are few guests, also when nobody has a need. The page shows one fixed list: no meat, no nuts, suitable for diabetes, some of it soft.
- **From 10 people on, the exact numbers show.** The kitchen must know that one person cannot eat nuts. Hiding or rounding small numbers could make someone ill.
- **A need counts only with the guest's yes.** The desk asks at arrival, and the box starts empty unless they agreed at registration. The yes ends at check-out.
- **When two records are linked, both lists of needs are kept.** Losing an allergy is worse than one need too many.
- **Stock is a book of lines.** The database refuses to change one, also for the system. A count, a delivery and a correction each add a line. The sum is never stored.
- **"Running low" is two days or less** for all batches of an item that are not past their date. **"Use first"** is a batch that ends within two days while there is more than we use until then. A batch past its date gets its own warning and does not count as stock.
- **Some addresses differ from ARCHITECTURE.md.** A day is `PATCH /sites/{slug}/meal-plans/{date}`, because a day nobody planned has no id. Instead of one `POST /stock-movements` there are deliveries, stock counts and taking back, because each has its own rules.
- **Spare portions are saved one second after the last press.** The large number changes at once. The sentence below it shows what is saved.

## Consequences

- If a number grows just as someone arrives, a cook who sees the door can still guess. Only showing no numbers at all would prevent that.
- A family with one booking counts for portions, but nobody can record its food needs. Only the demo has such families. The app registers each member.
- Stock does not go down by itself. Someone has to count it.
- One item has one amount for daily use. There is no page yet to change it.
