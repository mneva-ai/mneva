---
# gstack: design-md-format=spec
name: mneva.org
description: A quiet, daylight page where one green signal means "the AI already knows you"; precise type, no decoration, the product shown working.
colors:
  ground: "#F3F4F1"
  surface: "#E8EBE5"
  raised: "#FFFFFF"
  text: "#0F1412"
  text-muted: "#56605A"
  line: "#CFD5CC"
  primary: "#0E7C4A"
  on-primary: "#FFFFFF"
  primary-on-tint: "#0B6B40"
  primary-tint: "#DCEFE3"
  success: "#0E7C4A"
  warning: "#8A5A00"
  warning-tint: "#F8EDD3"
  error: "#B42318"
  error-tint: "#FBE4E1"
  info: "#1F4E79"
  info-tint: "#E1EAF3"
typography:
  display:
    fontFamily: Bricolage Grotesque
    fontWeight: 800
    fontSize: clamp(44px, 6.2vw, 84px)
    lineHeight: 0.98
    letterSpacing: -0.025em
    fontVariation: '"wdth" 78, "opsz" 96'
  display-zh:
    fontFamily: Noto Sans SC
    fontWeight: 900
    fontSize: clamp(44px, 6.2vw, 84px)
    lineHeight: 1.12
    letterSpacing: 0em
  section:
    fontFamily: Bricolage Grotesque
    fontWeight: 700
    fontSize: clamp(32px, 3.6vw, 48px)
    lineHeight: 1.05
    letterSpacing: -0.015em
    fontVariation: '"wdth" 82'
  body:
    fontFamily: Source Sans 3
    fontWeight: 400
    fontSize: 18px
    lineHeight: 1.55
  lede:
    fontFamily: Source Sans 3
    fontWeight: 400
    fontSize: 21px
    lineHeight: 1.55
  label:
    fontFamily: Source Sans 3
    fontWeight: 600
    fontSize: 13px
    lineHeight: 1.2
  mono:
    fontFamily: JetBrains Mono
    fontWeight: 400
    fontSize: 15px
    lineHeight: 1.5
rounded:
  sm: 4px
  md: 8px
  lg: 14px
  full: 9999px
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
  2xl: 48px
  3xl: 56px
  section: 88px
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.md}"
    minHeight: 48px
  button-secondary:
    backgroundColor: transparent
    textColor: "{colors.text}"
    borderColor: "{colors.text}"
    rounded: "{rounded.md}"
  button-ghost:
    textColor: "{colors.primary}"
  command:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    fontFamily: "{typography.mono.fontFamily}"
    rounded: "{rounded.md}"
  input:
    backgroundColor: "{colors.raised}"
    borderColor: "{colors.line}"
    rounded: "{rounded.md}"
    minHeight: 44px
  panel:
    backgroundColor: "{colors.raised}"
    borderColor: "{colors.line}"
    rounded: "{rounded.lg}"
  chip:
    borderColor: "{colors.line}"
    rounded: "{rounded.full}"
    minHeight: 44px
---

# mneva.org

## Overview

**Creative North Star:** a daylight desk and one green light that means "it knows you". The page shows the product working (a new chat whose box fills with your profile) and keeps everything else quiet, so the one moment that matters is the loudest thing on screen.

**Product context:** mneva is a local, open-source AI memory: your profile is Markdown on your own computer, a browser extension puts it into new chats on ChatGPT, Claude, Gemini, Grok, DeepSeek, Kimi and Doubao, and an MCP server gives it to Claude Code and Codex. The site is the install entry for people around the world who use AI every day, most of them not developers. Spec: `.claude/specs/p1-public-beta.spec.md`.

**Mode per surface:** hero, steps, works-with: Persuade. "Your files", FAQ, "didn't work?": Read. Install group: Operate.

**Reference sites:** raycast.com, linear.app, obsidian.md (near-black, centered sans headline), warp.dev (light, mono-heavy). Researched 2026-11-28. mneva departs from all four: light ground by use scene, the product demo is the hero instead of a screenshot below it, and no navigation bar.

**Key characteristics:**
- The first thing you read is the outcome, in the largest type on the page, with its second half in the signal green.
- The right half of the first screen is a working demo you can type into.
- One accent color, used only where something is "known", "connected" or actionable.
- Type does the work; there are no cards for decoration, icons in circles, gradients or glows.

## Colors

**Strategy:** Restrained. One accent (`primary`, signal green) plus green-leaning cool neutrals. Green is the same meaning everywhere: the extension popup says "Connected", the hero says "It already knows you", the primary button adds the extension from the store (and, lower down, copies the program's install command). It never decorates.

**Light or dark:** light. The visitor is at a desk or laptop in daytime, often at work, arriving from a social post. Dark is not offered on the site; the preview's dark mode was for comparison only.

Neutrals derive from the green: `ground`, `surface` and `line` all lean slightly toward it, so the page reads as one material. Text on a tinted alert uses the matching dark tone; green text on `primary-tint` uses `primary-on-tint`, because `primary` on that tint measures 4.37:1. Measured contrast: text on ground 16.85:1, text-muted on ground 5.91:1 and on surface 5.42:1, primary on ground 4.75:1, on-primary on primary 5.25:1, primary-on-tint on primary-tint 5.48:1, error 5.41:1, warning 5.09:1, info 7.12:1 on their tints.

## Typography

Faces and sources (all self-hosted as subset woff2 from mneva.org; nothing loads from Google or any other host blocked in mainland China):
- **Bricolage Grotesque** (OFL 1.1), variable width and optical size. Display and section headings, Latin only. Set condensed (`wdth` 78 to 82) at large sizes so headlines run long without wrapping into a column.
- **Noto Sans SC** (OFL 1.1), weight 900. Chinese display and section headings only, subset to the glyphs the zh page uses (rebuild the subset whenever zh headline copy changes).
- **Source Sans 3** (OFL 1.1), 400 and 600. Body, lede, labels, buttons. Chinese body text falls back to system faces: PingFang SC, Microsoft YaHei, Noto Sans CJK SC. No CJK body webfont (the full font runs to megabytes).
- **JetBrains Mono** (OFL 1.1), 400. Install commands, file paths, the profile text in the demo, the file preview. ASCII subset.

Scale: display 44 to 84px, section 32 to 48px, step headings 22px, lede 21px, body 18px, label 13px, mono 14 to 16px. Levels differ by size first, then weight; display never exceeds 84px.

Font budget: about 80 KB of woff2 total; the page's first load stays under 200 KB. Measured 2026-11-29: 69 KB of fonts on `/en/` (Bricolage 32, mneva Text 19, JetBrains Mono 18), 83 KB on `/zh/` (plus the Chinese headline subset, 14); first load about 102 KB and 117 KB. To fit, the Bricolage subset fixes `opsz` at 96, keeps `wght` 700 to 800 and `wdth` 75 to 90, and covers ASCII only (it sets fixed headline copy); JetBrains Mono is 400 only.

Licences, checked 2026-11-28 against each project's own licence file: Bricolage Grotesque (`ateliertriay/bricolage` OFL.txt) and JetBrains Mono (`JetBrains/JetBrainsMono` OFL.txt) declare no Reserved Font Name, so subsets may keep their names. Source Sans 3 (`adobe-fonts/source-sans` LICENSE.md) reserves the name "Source": a subset is a Modified Version under OFL 1.1, so the subset file's internal family name must be changed (use `mneva Text`), and the CSS `font-family` uses that name. Correction 2026-11-29: the Noto Sans SC files actually used (`google/fonts` ofl/notosanssc) also reserve "Source", inherited from Source Han Sans; the name "Noto Sans SC" does not contain it, so the subset keeps its name, and `site/tools/build_fonts.py` fails if any family-name record of the renamed Source Sans subset still says "Source". The fonts are built by `site/tools/build_fonts.py` into `site/src/fonts/`, with each family's OFL.txt beside them.

## Layout

- Max width 1180px with 24px side margins.
- Hero: two columns at 900px and up (1.05fr text, 1fr demo, 56px gap), one column below.
- Bands separated by a 1px `line` rule and `spacing.section` (88px) above and below. The design-system break uses a 6px `text` rule.
- Steps: a three-column numbered sequence under a 2px `text` rule, columns divided by 1px `line`; stacks below 900px.
- Hero: the first action is the browser store (two store buttons); the program's install command sits in its own band below the checks, for Claude Code and Codex users (2026-12-25, extension-first).
- Phone (under 560px): the store buttons and the install command are replaced by "mneva works in Chrome and Edge on a computer" plus a copy-link button; the demo stays.
- Text is left-aligned throughout. Nothing is centered except the send icon.

## Elevation & Depth

One shadow in the system, on the demo chat window only: `0 24px 48px -28px rgba(15,20,18,.35)` (offset and soft blur, so it reads as an object on the desk). Everything else is flat, separated by `line` borders and `surface` tints. No glows, halos or frosted glass.

## Shapes

`sm` 4px for inline code, `md` 8px for buttons, inputs and commands, `lg` 14px for the demo chat, install panel and file preview, `full` for chips. Nested elements use the outer radius minus the gap (the composer inside the chat uses `lg` because it sits inside 22px padding).

## Components

- **button-primary:** hover brightens by 8%; focus-visible shows a 3px `primary` outline offset 3px; disabled uses `surface` with `text-muted`. Label names the outcome ("Copy", "Add to Chrome", "添加到 Edge"), never "Get started".
- **button-secondary:** the second store button: transparent with a 1px `text` border, `surface` on hover. A store link styled as a button opens in a new tab, so mneva.org stays open.
- **command:** selectable text (`user-select: all`), horizontally scrollable, never wraps. Paired with a copy button; on clipboard failure the text is selected and the status says "Press Ctrl+C". Status is announced through `aria-live="polite"` and clears after 2 s.
- **OS tabs:** `role="tablist"`; selected tab on `surface`; default from the visitor's OS, Windows when unknown; with no JavaScript all three commands are shown.
- **demo chat:** a real-looking new chat with the site name in its bar (chatgpt.com on `/en/`, www.doubao.com on `/zh/`), a composer outlined in `primary`, and three inputs below (name, work, how you like answers). Typing updates the composer at once; the file preview below the fold updates with it. A note under it says it is a demo that runs only in the page.
- **chip:** language switch only. `aria-pressed` reflects the current language.
- **alerts:** tinted background plus a bold first line in the tint's dark tone; success, error, warning, info. Used in "didn't work?" and in the extension's look.
- **links:** underline offset 3px; visited links turn `text-muted`; hover changes the underline to `primary`.
- **browser surfaces:** selection uses `primary` with `on-primary`; focus ring `primary`; caret in inputs `primary`.

## Do's and Don'ts

- Do show the product working (the demo, a real file, real commands) before explaining it.
- Do use `primary` only for "known / connected / do this" and nowhere else.
- Do write the zh copy separately rather than translating the en copy line by line.
- Do keep every interactive target at least 44px and body text at least 16px.
- Do keep the page working with JavaScript off (all commands visible, language links).
- Don't add a nav bar, logo wall, testimonial row, stat counters or a three-card feature grid.
- Don't add a second accent color, gradients, glows, blobs or icons in circles.
- Don't use cream, serif display or the Claude/Anthropic palette; mneva is not an Anthropic product.
- Don't load fonts, scripts or video from Google or other hosts blocked in mainland China.
- Don't animate anything except the one moment below.

## Motion

- **Approach:** minimal-functional, with one authored moment.
- **Easing:** enter `cubic-bezier(.16,1,.3,1)`; no bounce.
- **Duration:** micro 100ms (button state), short 200ms (tab switch), the typing moment about 1.5 s.
- **The one authored moment:** on first load the composer fills with the sample profile two characters at a time, with a green caret, once. Typing into the inputs replaces the text instantly. `prefers-reduced-motion` shows the final text with no animation.

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-11-28 | Initial design system created | /design-consultation after the /autoplan gate; competitive screenshots of Raycast, Linear, Obsidian, Warp; independent Claude subagent proposal (its Syne display face and system-ui body were rejected as overused; its "cool ground, product as the fold" ideas were kept) |
| 2026-11-28 | Light only | Use scene: daytime desk; dark would match the four reference sites and the near-black AI look |
| 2026-11-28 | Signal green as the only accent | Same meaning as the extension's "Connected"; avoids purple/blue AI defaults and the Claude palette |
| 2026-11-28 | Bricolage Grotesque, Source Sans 3, JetBrains Mono, Noto Sans SC (all OFL) | Self-hostable without a separate web licence; Cabinet Grotesk dropped (self-hosting terms unverified), MiSans dropped (its licence forbids modification, and subsetting may count) |
| 2026-11-28 | Demo you can type into as the hero | Founder's memorable thing: "I open a new chat and the AI already knows me" |
| 2026-11-28 | `primary-on-tint` #0B6B40 added | `primary` on `primary-tint` measured 4.37:1, below 4.5:1 |
| 2026-11-28 | Global audience, English default, zh second | Founder: the site is for AI users worldwide, not only mainland China and not only developers |
| 2026-11-29 | Site built (PR C): hand-written `/en/` and `/zh/` pages, `/` chooses by browser language | Pages carry their full text so they work with JavaScript off; `/` picks the first of the browser's languages that is en or zh |
