# Goldline design system

Goldline is used on tablets in a control room, at a hospital emergency desk and in a moving ambulance, and on relatives' phones. It has to be readable at a glance, in daylight, and in three scripts.

## Idea

The **gold line** is the golden hour: one heartbeat drawn across the home screen, and the marker under whichever screen is open. Gold is used only for the brand and for "you are here". Everything else stays calm, so status colours stand out when they matter.

## Colour

| Token | Hex | Use |
|---|---|---|
| `ink` | `#13203A` | Text, top bar, home hero |
| `slate-50` | `#F2F5F8` | Page background (cool, not cream) |
| white | `#FFFFFF` | Panels and cards |
| `blue-700` | `#1D3FAF` | Actions, selected items, routes on the map |
| `gold` | `#F5B700` | Brand mark, active-screen marker, home pulse; nothing else |
| green / red / amber | Tailwind 800/50 pairs | Status only, always together with an icon and a word |

Tailwind's `slate` and `black` are remapped to ink-tinted greys in `frontend/src/index.css`, so older screens pick up the palette without per-screen changes. Text pairs meet WCAG AA.

## Type

- **Anek Latin + Anek Devanagari** (Ek Type, an Indian foundry): one design for English, Hindi and Marathi, with a width axis.
- Headings use the narrow width (`font-stretch: 75–87.5%`) at weight 700. Body text is weight 450 at a 17 px base.
- Numbers and case tokens use tabular figures (the `nums` and `token` utilities) instead of a monospace face.

## Layout

- Navy top bar. On phones the screen links scroll sideways in one row, and the controls shrink to icons that keep their accessible names.
- Home: a full-bleed navy hero (name, promise, three live numbers), then a role grid where the Dispatcher tile is the largest.
- Work screens stay simple: a white panel on a cool grey page, with touch targets of at least 48 px.

## Motion

There is one orchestrated moment: on the home screen the pulse draws once (1.6 s), the name rises, and the role tiles follow 60 ms apart. Other motion responds to what the user does. Everything turns off under `prefers-reduced-motion`.
