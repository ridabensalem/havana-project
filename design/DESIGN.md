# Design guide

These are the approved screens. Follow them exactly.

## What is here

| Path | Use it for |
| --- | --- |
| `screens/*.html` | The source of truth. Open one in a browser: it works. Open it as text: every size and colour is in the markup |
| `shots/*.png` | The same screens as pictures, named `screen.state.size.png` |
| `tokens.css` | Every colour, font and corner radius, with a name |
| `fonts/` | The three font families |
| `demo-data.json` | Every fact shown on the screens |
| `check/` | Compares the running app with the design |

`screens/support.js` only makes the reference files work. Do not copy it, or the `sc-for` and `sc-if` markup, into the app.

## Screens

| File | Address in the app | Who | Needs step |
| --- | --- | --- | --- |
| `sign-in` | `/staff/sign-in` | Everyone | 2 |
| `bed-board` | `/staff/beds` | Intake worker, manager | 5 |
| `new-guest` | `/staff/guests/new` | Intake worker | 6 |
| `arrivals` | `/staff/arrivals` | Intake worker, manager | 7 |
| `case-plan` | `/staff/cases/:id` | Case worker | 8 |
| `kitchen` | `/staff/kitchen` | Kitchen lead, manager | 9 |
| `public-site` | `/` | Public | 10 |
| `outreach-tonight` | `/outreach/` | Outreach worker | 12 |
| `outreach-contact` | `/outreach/contacts/new` | Outreach worker | 12 |
| `outreach-contact-ar` | the same page in Arabic | Outreach worker | 13 |
| `cold-night` | `/staff/tonight` | Manager | 15 |
| `cold-night-turned-away`, `-closed-early`, `-no-plan` | the same page in other states | Manager | 15 |
| `cold-night-ride` | `/staff/tonight/ride` | Manager | 15 |
| `cold-night-extra-beds` | `/staff/tonight/extra-beds` | Manager | 15 |
| `homes`, `home-add` | `/staff/homes`, `/staff/homes/new` | Case worker | 16 |
| `home`, `home-visit`, `home-answer` | `/staff/homes/:id` in three states | Case worker | 16 |
| `home-move-in` | `/staff/homes/:id/move-in/:application` | Case worker | 16 |
| `home-tenancy` | `/staff/homes/lived-in/:id` | Case worker | 16 |
| `reports-homes` | `/staff/reports` when guests moved in | Manager | 16 |
| `donations`, `donation-goods` | `/staff/donations`, `/staff/donations/new` | Manager | 16 |
| `give-money`, `give-money-done` | `/give-money` | Public | 16 |
| `gift-partly`, `gift-goods` | `/` with other gifts | Public | 16 |

## The idea

The shelter is a house at night. **A lit yellow window means someone is warm.** Yellow (`--lit`) is therefore reserved for that meaning: an occupied bed, a confirmed bed, progress towards a home. It is also used for the no-connection bar and the public "Do you need a bed tonight?" bar. Never use it as decoration or for a normal button. The one yellow button is "See what is needed" on the public site.

**A dashed outline means not certain yet:** a held bed, a request that has not been sent, a day without a sponsor. A solid yellow box means confirmed. This difference is a safety rule, not decoration.

## Turning a reference screen into Angular

1. Open the HTML as text and find the repeated parts. Build those once in the `ui` library.
2. Move the inline styles into component CSS, using tokens for colours, fonts and corners. Keep every pixel value for size and spacing.
3. When one inline style sets the same property twice, the last one wins. For example, the "Rosa" heading is 36px, not 30px.
4. **Do not add a CSS reset.** The references only set `body { margin: 0 }`. A global `box-sizing: border-box` changes sizes, because some elements rely on the default. Copy `box-sizing` where the markup sets it.
5. An Angular component adds its own element to the page, which can break a flex or grid row. Put the layout styles on `:host`, or use `:host { display: contents }`.
6. Angular removes some spaces between inline elements. If text shifts by a few pixels, check that first.
7. Keep the semantic parts: headings, `nav`, `aside`, `role="group"`, `aria-pressed`, `aria-label`, `role="status"`, real `button` and `label` elements.
8. The logic in the `<script type="text/x-dc">` block shows how the screen should behave. Rebuild that behaviour with real data.

## Shared parts for the `ui` library

| Part | Seen on | Details that are easy to miss |
| --- | --- | --- |
| App shell with side menu | All staff screens | Menu `flex: 1 1 220px`, content `flex: 999 1 560px` with `min-width: 0`. On a narrow screen the menu stacks above the content. The menu items depend on the role |
| Logo | Everywhere | One of four windows is lit |
| Icon | Everywhere | 24 unit box, 2px round lines, `currentColor`. Copy the paths from the references |
| Page heading | All staff screens | 30px, weight 700, line height 1.15, letter spacing -0.01em |
| Section heading | Cards | 19px, weight 700, line height 1.25 |
| Card | Everywhere | White, 1px `--line`, radius 14px, padding 22px. Some cards differ, so copy each |
| Primary button | Everywhere | 48px high, 2px border, padding 0 20px. 58px high in the outreach app |
| Secondary button | Everywhere | 48px high, 2px `--line-button`, padding 0 18px |
| Text field | Forms | Label above, 15px bold, 6px gap. Field 48px high, 1px `--line-input`. 50px high in the outreach app |
| Checkbox | Forms, lists | Browser checkbox with `accent-color: var(--action)`. 22, 24 or 26px depending on the screen |
| Chip | New guest, outreach | 44px high, radius 22px, `aria-pressed`. 46px and 23px in the outreach app |
| Choice card | Bed board, new guest, arrivals | 2px outline. Chosen: `--action` outline on `--action-soft` |
| Bed tile | Bed board | 62px high. Five looks, below |
| Switch | Arrivals | Two buttons in a `--switch` box |
| Status badge | Kitchen | Always an icon and a word, never colour alone |
| State box | Outreach | Dashed: not sent. Pale blue: shelter is looking. Solid yellow: confirmed |
| House drawing | Sign in, public site | 6 by 5 windows on sign in, 5 by 4 on the public site |

**Bed tile looks**

| State | Background | Outline | Label |
| --- | --- | --- | --- |
| Occupied | `--lit` | 2px solid `--lit` | Nickname |
| Free | `--surface` | 2px solid `--surface` | Free |
| Held | `--held-stripes` | 2px dashed `--lit-frame` | Name, held. A name over 6 letters shows "Family, held" |
| Cleaning | `--night-soft` | 2px dashed `--night-dashed` | Cleaning |
| Closed | `--night-deep` | 2px solid `--night-line` | Closed |

The selected bed has two rings: 3px `--night`, then 3px `--selected-ring`. A filter fades other beds to 22% and keeps them in place.

## Example data and real behaviour

- The references show the demo evening: Friday 25 December 2026, 18:40. Seed exactly the facts in `demo-data.json`.
- Values already filled in on the new guest and new contact forms are examples. A new form starts empty, with no consent ticked. `?draft=demo` opens the filled version.
- `[SHELTER PHONE]` is a placeholder. Read it from settings.
- In the references, one screen does not remember what you did on another. In the app it must: holding a bed on the board appears under Arrivals.
- The "Family, held" rule in the reference depends on the length of the name. Use real household data instead. The result for the demo is the same.

## Shown but not drawn

These controls appear in the design and lead somewhere that has no design:

- **Sign in:** the code step after "Continue"
- **New guest:** "Link a family member"
- **Arrivals:** "Choose another bed"
- **Case plan:** "All my cases", "Homes", "Reminders", "Make a referral", "Add a note", emergency access
- **Kitchen:** "Count stock", "Record a delivery", "Deliveries"
- **Public site:** "Promise some", "Take this shift", the result of "Show my gift", the Arabic version
- **Outreach:** sign in, the shift PIN and the online state of both screens

These whole screens are also missing: admin, auditor, a volunteer's own shifts, reports, housing, and empty, loading and error states.

For each one: build a static version from the shared parts above, save a screenshot, show the user and wait for a yes. After approval, save the static page as `screens/<name>.html` in plain HTML with `data-ready="true"` on `<html>`, add it to `check/screens.json`, and run `npm run shots -- <name>`. From then on it is part of the approved design. This is the only reason to add files to `design/`.

## The check

```
cd design/check
npm install
npx playwright install chromium        # once
npm run check -- bed-board             # one screen
npm run check -- bed-board/held        # one state
APP_URL=http://localhost:4200 npm run check -- bed-board
```

It opens the reference and the app in the same browser at the same size, makes the same clicks, and compares pictures and visible text. A screen passes when at most 0.5% of pixels differ, the page size is identical and the text is the same. It needs `DEMO_MODE=1` and `DEMO_CLOCK=frozen`.

It does not check hover, keyboard focus, sizes between phone and desktop, or behaviour. Compare those by hand with the reference open beside the app.
