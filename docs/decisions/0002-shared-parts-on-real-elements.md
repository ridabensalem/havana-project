# 2. Shared parts are attributes on real elements

## Context

An Angular component normally adds its own element to the page. That can break the flex and grid rows in the approved screens, and a wrapped input needs extra code to work with forms, labels and autofill.

## Choice

- Buttons, fields, headings, cards, chips and choice cards are attributes: `<button hhButton="primary">`, `<input hhInput>`. The page keeps the same elements as the reference screen.
- Only parts that draw something have their own element: `hh-logo`, `hh-house` and `hh-shell`.
- The `ui` library contains no sentences. Pages pass text in, already translated.
- `tokens.css` and the fonts are copied into the library. `npm run lint` fails if a copy differs from `design/`, or if a component contains a raw colour.

## Consequences

- Forms, keyboard use and screen readers get normal browser behaviour.
- The page must choose the right element. The selectors refuse the wrong ones where it matters, so `hhButton` works only on buttons and links.
- A page can adjust a part with its own class, such as the gap inside a card. Keep that to spacing that differs in the design.
