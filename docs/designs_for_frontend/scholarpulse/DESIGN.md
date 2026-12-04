---
name: ScholarPulse
colors:
  surface: '#faf8ff'
  surface-dim: '#d2d9f4'
  surface-bright: '#faf8ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f2f3ff'
  surface-container: '#eaedff'
  surface-container-high: '#e2e7ff'
  surface-container-highest: '#dae2fd'
  on-surface: '#131b2e'
  on-surface-variant: '#45474c'
  inverse-surface: '#283044'
  inverse-on-surface: '#eef0ff'
  outline: '#75777d'
  outline-variant: '#c5c6cd'
  surface-tint: '#545f74'
  primary: '#091426'
  on-primary: '#ffffff'
  primary-container: '#1e293b'
  on-primary-container: '#8590a6'
  inverse-primary: '#bcc7df'
  secondary: '#1d4ed8'
  on-secondary: '#ffffff'
  secondary-container: '#4069f2'
  on-secondary-container: '#fffbff'
  tertiary: '#00190e'
  on-tertiary: '#ffffff'
  tertiary-container: '#002114'
  on-tertiary-container: '#069669'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d8e2fc'
  primary-fixed-dim: '#bcc7df'
  on-primary-fixed: '#111c2e'
  on-primary-fixed-variant: '#3d475b'
  secondary-fixed: '#dce1ff'
  secondary-fixed-dim: '#b7c4ff'
  on-secondary-fixed: '#001551'
  on-secondary-fixed-variant: '#0039b5'
  tertiary-fixed: '#85f8c4'
  tertiary-fixed-dim: '#68dba9'
  on-tertiary-fixed: '#002114'
  on-tertiary-fixed-variant: '#005137'
  background: '#faf8ff'
  on-background: '#131b2e'
  surface-variant: '#dae2fd'
typography:
  display-lg:
    fontFamily: Newsreader
    fontSize: 44px
    fontWeight: '500'
    lineHeight: 52px
    letterSpacing: -0.02em
  display-lg-mobile:
    fontFamily: Newsreader
    fontSize: 32px
    fontWeight: '500'
    lineHeight: 40px
    letterSpacing: -0.015em
  headline-lg:
    fontFamily: Newsreader
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
    letterSpacing: -0.015em
  headline-lg-mobile:
    fontFamily: Newsreader
    fontSize: 26px
    fontWeight: '600'
    lineHeight: 34px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Newsreader
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Newsreader
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
  body-editorial-lg:
    fontFamily: Newsreader
    fontSize: 18px
    fontWeight: '400'
    lineHeight: 28px
  body-lg:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  body-sm:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
  label-md:
    fontFamily: Inter
    fontSize: 13px
    fontWeight: '600'
    lineHeight: 18px
    letterSpacing: 0.01em
  label-sm:
    fontFamily: Inter
    fontSize: 11px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.03em
  mono-data:
    fontFamily: JetBrains Mono
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  gutter: 1.5rem
  gutter-sm: 1rem
  margin: 2rem
  margin-sm: 1rem
  space-xxs: 0.125rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2rem
  space-2xl: 3rem
---

## Brand & Style
ScholarPulse is an academic governance and high-level research operations platform designed for top-tier collegiate faculties, researchers, and doctoral candidates. 

The aesthetic is **Academic Editorial Modern**—blending traditional scholarly authority (Newsreader serifs, precise metadata tags, dignified restrained contrast) with contemporary software ergonomics (tactile containers, crisp data tables, and subtle glass headers). The visual identity evokes rigor, peer-reviewed clarity, and calm administrative control, avoiding flashy consumer trends in favor of disciplined typography, subdued slate neutrals, and functional status accents.

## Colors
The color hierarchy is anchored by deep midnight navy (`#091426`) for primary authority and headers, balanced by an academic cobalt blue (`#1d4ed8`) denoting navigation anchors, active states, and administrative focus. 

Cool tinted surfaces (`#faf8ff` base with layered containers stepping up to pure `#ffffff` cards) establish subtle structural planes without heavy line borders. Emerald and mint tones (`#85f8c4`, `#68dba9`) signify verified integrity, active semesters, and affirmative status indicators. Critical destructive actions utilize calibrated crimson (`#ba1a1a`) paired with soft tinted error containers.

## Typography
ScholarPulse employs a deliberate tripartite type system:
1. **Editorial Serifs (Newsreader):** Used for primary section titles, entity names, and explanatory subheaders, lending high scholarly prestige and readability.
2. **Workhorse Sans (Inter):** System interfaces, form controls, primary body copy, and UI badges.
3. **Technical Monospace (JetBrains Mono):** Reserved for institutional identifiers (GTID numbers), system metadata (terms, timestamps, build versions), and specific technical domains/proof logs.

## Layout & Spacing
The layout follows a 12-column responsive grid centered within a fixed `max-w-7xl` container.

- **Desktop (1024px+):** Asymmetrical split with 8 columns devoted to the primary records stream / list view and 4 columns dedicated to sticky governance actions, forms, and compliance reminders. Gutters remain fixed at `1.5rem` (`gutter`).
- **Tablet / Mobile (&lt;1024px):** Columns collapse into a stacked 1-column layout with the primary directory leading and secondary management panels flowing beneath. Margins adjust down from `2rem` to `1rem`.
- **Vertical Rhythm:** Structured 8pt base unit with incremental padding blocks (`space-sm` for inline badges, `space-md` for standard card interiors, and `space-xl` between thematic layout blocks).

## Elevation & Depth
Elevation is realized through clean tonal planes accented by ultra-subtle atmospheric shadows rather than heavy structural borders:

- **Level 0 (Base Canvas):** Light lilac-tinted cool background (`#faf8ff`).
- **Level 1 (Structural Cards & Modules):** Pure white `#ffffff` (`surface-container-lowest`) with `shadow-sm` (`0 1px 2px 0 rgba(0,0,0,0.05)`). Interactive roster cards transition to `shadow-md` on hover.
- **Level 2 (Sticky Headers & Navigation):** `bg-surface/90` with heavy `backdrop-blur-xl` and a refined border-bottom (`border-outline-variant/40`), elevated with an ambient shadow (`0 1px 8px rgba(0,0,0,0.03)`).
- **Level 3 (Modal Dialogs & Context Overlays):** Deep navy translucent scrim (`#091426` at 40% opacity with `backdrop-blur-sm`), suspending centered elevated containers with `shadow-xl`.

## Shapes
Geometry is disciplined, crisp, and softly engineered:
- Base components (inputs, small chips, buttons, breadcrumbs) use `0.25rem`–`0.5rem` (`rounded-lg`).
- Major content canvases, rosters, and form modules use `0.75rem` (`rounded-xl`).
- Status pills, avatar tokens, and view switchers use full pill rounding (`rounded-full`).

## Components

### Buttons
- **Primary Action:** Solid slate navy (`bg-primary-container`), pure white typography, 13px bold font, `space-md` horizontal padding, paired with leading Material Symbol icons.
- **Secondary / Submit Action:** Rich academic cobalt (`bg-secondary`), white text, transitioning to `bg-secondary-container` on hover.
- **Tertiary / Utility Action:** Transparent or tinted low-contrast neutral surface (`bg-surface-container`), muted on-surface text, used for form resets and dismissals.
- **Destructive Action:** Text-only or ghost button with crimson hue (`text-error`), activating a soft tinted background (`hover:bg-error-container/40`) upon hover.

### Badges & Status Chips
- Pill or small squircle (`rounded` or `rounded-full`) tags with uppercase 10px–11px type in `font-label-sm` or `font-mono-data`.
- Status indicators combine an emerald green dot (`bg-tertiary-fixed`) with muted containers (`bg-surface-container`) and secondary/primary label colors.

### Cards & Articles
- Base container in pure white (`surface-container-lowest`), enclosed by subtle borders (`border-outline-variant/30`).
- Divided internally into an upper credential summary (avatar, title, role, institutional email) and an inset bottom strip (`bg-surface-container-low/50`) highlighting technical competencies and scheduled availability.

### Form Inputs & Selects
- Framed in soft white/low-surface containers with subtle inset contrast (`shadow-inner`).
- Typography in `font-body-md` (or `font-mono-data` for identification fields).
- Active focus state applies a crisp 1px ring utilizing `ring-secondary`.

### Modal Dialogs
- Centered 28rem (`max-w-md`) modals featuring a soft header icon badge in `error-container`, bold Newsreader title, contextual confirmation copy, and an inset lower button bar (`bg-surface-container-low/40`).