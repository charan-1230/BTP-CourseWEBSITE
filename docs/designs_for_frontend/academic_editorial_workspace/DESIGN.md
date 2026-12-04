---
name: Academic Editorial Workspace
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
  surface-tint: '#545f73'
  primary: '#091426'
  on-primary: '#ffffff'
  primary-container: '#1e293b'
  on-primary-container: '#8590a6'
  inverse-primary: '#bcc7de'
  secondary: '#1d4ed8'
  on-secondary: '#ffffff'
  secondary-container: '#4069f2'
  on-secondary-container: '#fffbff'
  tertiary: '#00190e'
  on-tertiary: '#ffffff'
  tertiary-container: '#00301f'
  on-tertiary-container: '#24a375'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d8e3fb'
  primary-fixed-dim: '#bcc7de'
  on-primary-fixed: '#111c2d'
  on-primary-fixed-variant: '#3c475a'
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

This design system embodies an academic, editorial, and high-clarity research workspace. It balances scholarly authority with modern software utility, catering to researchers, principal investigators, university professors, and postgraduate scholars.

The design movement combines **Contemporary Editorial** with **Restrained Utility**:
- **Intellectual Clarity:** Generous typographic rhythm and deliberate information hierarchy reduce cognitive load during complex research, syllabus design, and publication reviews.
- **Scholarly Authority:** High-legibility serif headings evoke traditional peer-reviewed literature, paired with a functional sans-serif for operational interface elements, data grids, and workspace panels.
- **Architectural Rigor:** Form follows function via crisp surface demarcations, subtle borders, and structured grids rather than heavy ornamental elevations or bright saturated fills.

## Colors

The palette is rooted in academic archival tones: deep slates, cool ivories, and scholarly blues.

- **Canvas & Surfaces:**
  - Background: `#F8FAFC` (Ivory/Slate-tinted ground).
  - Surface Pure: `#FFFFFF` (Research cards, document canvases, modal overlays).
  - Surface Subdued: `#F1F5F9` (Table headers, inactive sidebars, metadata bars).
  - Border Subdued: `#E2E8F0` (Crisp separation lines, table rows, panel dividers).
  - Border Contrast: `#CBD5E1` (Input boundaries, active panel outlines).

- **Typography & Ink:**
  - Ink Primary: `#0F172A` (900 slate, primary reading text and titles).
  - Ink Secondary: `#475569` (600 slate, metadata, abstracts, column captions).
  - Ink Muted: `#94A3B8` (400 slate, timestamps, placeholder copy, drag affordances).

- **Accent & Operational Status:**
  - Oxford Blue (Primary Action & Selection): `#1D4ED8` (Interactive links, active pill state, focused nodes).
  - Oxford Hover: `#1E40AF`.
  - Oxford Subtle (Badges & Highlights): `#EFF6FF` background with `#1E40AF` text.
  - Emerald (Peer-Reviewed / Published): `#059669` ink with `#ECFDF5` container.
  - Amber (Under Review / Draft State): `#D97706` ink with `#FFFBEB` container.
  - Crimson (Archive / Correction Needed): `#DC2626` ink with `#FEF2F2` container.

## Typography

The type system creates an intentional juxtaposition between classical publication and modern scientific tooling.

- **Newsreader** handles research papers, curriculum titles, thesis statements, and long-form document reading (`body-editorial-lg`). It confers seriousness, academic credibility, and reduces visual fatigue during sustained textual analysis.
- **Inter** commands the application shell: menus, data grids, module hierarchies, action triggers, buttons, and contextual forms.
- **JetBrains Mono** is utilized strictly for DOIs, citation index IDs, version tags, and numerical reference keys.

## Layout & Spacing

The layout is built upon a responsive 12-column structured grid designed for multi-column research documentation, sidebar navigation, and modular canvas splits.

- **Desktop (1280px+):** Fixed collateral navigation (260px) paired with a 12-column fluid content area. 24px (`space-lg`) gutters and 32px (`space-xl`) margins.
- **Tablet / Split View (768px - 1279px):** Collapsible sidebar, 8-column layout with 16px (`gutter-sm`) gutters and 24px (`margin`) margins.
- **Mobile (<768px):** Single-column stack, 16px margins, zero-gutter full-bleed research items with nested padding.

Layout rhythm relies on strict multiples of 4px. Structural separation prioritizes margins and border divides rather than excessive white space, ensuring high data density without feeling cluttered.

## Elevation & Depth

Visual hierarchy is conveyed through **low-contrast outlines** and **architectural surface tiers**, rather than deep decorative drop shadows.

- **Ground Level (Base):** Canvas sits at `#F8FAFC`.
- **Level 1 (Panels & Cards):** Flat `#FFFFFF` bound by a 1px solid border of `#E2E8F0`. No shadow in resting state.
- **Level 2 (Hover & Drag States):** `#FFFFFF` with a crisp border shift to `#CBD5E1` and an ambient, low-opacity technical elevation: `0 4px 12px -2px rgba(15, 23, 42, 0.06), 0 2px 4px -2px rgba(15, 23, 42, 0.04)`.
- **Level 3 (Modals & Overlays):** Grounded `#FFFFFF` with `0 20px 25px -5px rgba(15, 23, 42, 0.1), 0 8px 10px -6px rgba(15, 23, 42, 0.05)`, bounded by a 1px `#CBD5E1` containment ring.
- **Drag Reorder Proxy:** When an item is actively dragged, render an outline of `1.5px dashed #1D4ED8` with a surface shift to `#F8FAFC`.

## Shapes

The workspace uses a restrained, tailored geometry (`roundedness: 1`) to preserve an architectural and scholarly feel:

- **Containers & Documents:** 4px (`0.25rem`) corner radius. This applies to research paper cards, curriculum modules, table containers, and text area inputs.
- **Interactive Buttons & Field Elements:** 4px (`0.25rem`) corner radius for standard buttons and inputs, reinforcing precision.
- **Status Badges & Role Switchers:** Full circular pill rounding (`9999px`) is reserved exclusively for metadata status tags and the global role-switching segment toggle to distinguish mode states from structural documents.

## Components

### Buttons
- **Primary Action:** Solid `#1E293B` background, `#FFFFFF` text, 4px radius, 8px 16px padding. Active hover transitions to `#0F172A`.
- **Secondary (Academic Accent):** Solid `#1D4ED8`, `#FFFFFF` text. Used exclusively for committing scholarly changes (e.g., "Publish Syllabus", "Approve Revision").
- **Tertiary / Outline:** `#FFFFFF` background, 1px `#E2E8F0` border, `#0F172A` text. Hover shifts border to `#CBD5E1` and background to `#F8FAFC`.
- **Destructive:** Transparent background, `#DC2626` text, 1px `#FCA5A5` border on hover.

### Role Switching Pill (Student vs Professor/TA)
- Container: 32px height, 4px padding, `#F1F5F9` background, `#E2E8F0` 1px border, fully rounded (`rounded-full`).
- Segment Trigger: 24px height, typography `label-sm`.
  - Inactive State: Transparent background, `#64748B` text.
  - Active State: `#FFFFFF` pill, `#0F172A` text, 1px solid `#CBD5E1` border, subtle resting shadow `0 1px 2px rgba(0, 0, 0, 0.05)`.

### Reorderable List Items & Curriculum Modules
- Container: `#FFFFFF` surface with a 1px `#E2E8F0` border.
- Drag Affordance: 6-dot grip handle (`:::`) rendered in `#94A3B8`, switching to `#1D4ED8` on cursor grab.
- Left-side indicator: 3px structural strip along the left edge indicating hierarchy level (e.g., `#1D4ED8` for Course, `#64748B` for Module, `#CBD5E1` for Reading unit).
- Hover state: Subtle background transition to `#F8FAFC`.

### Structured Research Tables
- Header Row: `#F8FAFC` background, 1px solid top and bottom borders (`#E2E8F0`), `label-sm` uppercase text with `#475569`.
- Cells: 12px 16px padding, `#0F172A` body-md text, 1px bottom border (`#F1F5F9`).
- Metadata Columns: Citations, DOIs, and dates formatted using `mono-data`.
- Interactive Row: Hover displays a contextual actions row (Download PDF, Edit Metadata, Reorder).

### Status Badges
- 20px height, 8px horizontal padding, pill-shaped (`9999px`), `label-sm` font weight.
- Published: `#ECFDF5` background, `#047857` border/text.
- Peer Review: `#EFF6FF` background, `#1D4ED8` border/text.
- In Revision: `#FFFBEB` background, `#B45309` border/text.

### Form Inputs & Modals
- Input Fields: `#FFFFFF` fill, 1px `#E2E8F0` border, 8px 12px padding, 4px border radius. Focus ring: 1px `#1D4ED8` with no blur spread.
- Modals: Centered, `#FFFFFF` interior, 6px border radius, separated header with Newsreader `headline-sm`, thin `#E2E8F0` dividing rule before action footer.