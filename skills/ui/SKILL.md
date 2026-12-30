---
name: ui
description: 'Finds and fixes weird interactions, spacing and formatting faults of a web page on phone and desktop. args: "[page, file or fault]"'
disable-model-invocation: true
metadata:
  version: "1.0.1"
---

# UI fixes

Fork of Vercel's Web Interface Guidelines (MIT, see LICENSE), `command.md` at commit 434b7f9. Changed: it fixes and does not only review, `Screens`, `Layout and spacing` and `Generated look` are new, and rules for frameworks are shorter. The agents of shipit get the section `Rules` too: after a change there, run `python3 rules/join.py`.

Scope: $ARGUMENTS. No scope given -> ask which page.

## Steps
1. Run the app. Take a screenshot of each page and state in scope at 360x640, 390x844 and 1440x900. No browser -> say so, and work from the code. Run every browser check headless, unless the owner explicitly asks for a window.
2. Use each control in scope: tap, keyboard, Escape, back, reload, long text, empty list. Write down what goes wrong.
3. Check the code against the rules below. A rule that the app breaks on purpose is not a fault.
4. Fix each fault at its cause, with the tokens and the style of the app. Do not change the look, the navigation or the features: list such ideas for the owner.
5. Take the same screenshots again and look at each one. A fix at one width can break another width.
6. Run the tests of the app. Report each fault in one line: what a person saw, `file:line`, fixed or not. Say what you did not check.

## Rules

### Screens
- The main buttons of a page fit on 360x640, above the tab bar
- A toast, banner or sticky bar never covers a control
- The close and the confirm button of a sheet or dialog stay visible while it scrolls
- Desktop: bars and banners line up with the content column; a mouse can reach what a phone reaches by swipe
- No sideways scroll of the page. Fix the cause, never hide it with `overflow-x: hidden`
- Full-bleed layouts use `env(safe-area-inset-*)`; full-height phone layouts use `svh` or `dvh`, not `vh`

### Layout and spacing
- The gap between groups is at least 2x the gap in a group
- Align to a few shared edges; use the spacing steps of the app
- Flex and grid children with text: `min-width: 0` or `minmax(0, 1fr)`. Icons and round buttons: `flex-shrink: 0`
- Text boxes: `min-height`, not `height`. Long text wraps, clamps or truncates; test short and very long text
- A row of controls that wraps fills its rows
- Nested corners: outer radius = inner radius + padding

### Touch and interaction
- Tap area at least 44px (40px in a dense row), and tap areas never overlap
- `touch-action: manipulation` on controls; `-webkit-tap-highlight-color` set on purpose
- Hover styles only in `@media (hover: hover)`: on a phone they stick after a tap
- `overscroll-behavior: contain` in modals, drawers and sheets
- Swipe and drag also have a button and a key. No text selection during a drag
- Autofocus only with a mouse, on one main input: on a phone the keyboard covers the page
- Delete or remove: Undo or a confirm step, never immediate

### State and navigation
- A tab or list keeps its scroll place when a person comes back
- Close and back stay in the app, also after a direct link or a reload
- The URL holds the page, tab and filters that a person can share
- A render again keeps the focus, the scroll place and the loaded images
- What slides in also slides out

### Accessibility
- `<button>` for actions, `<a>` for links, no click on a bare `<div>`. A custom control has a role, `tabindex` and Enter/Space
- Icon buttons have `aria-label`; decorative icons `aria-hidden="true"`; images `alt`; fields a label
- Focus is visible (`:focus-visible`); never `outline: none` alone
- A dialog takes the focus, closes with Escape, gives the focus back, and makes the page behind it `inert`
- Async messages use `aria-live="polite"`. Headings go in order
- Text contrast at least 4.5:1, large text and control edges 3:1. Never disable zoom

### Forms
- Correct `type`, `inputmode`, `autocomplete` and `name`. Never block paste
- Label and checkbox are one tap area
- Submit stays on until the request starts, then shows progress. Errors are next to the field; focus the first one
- A placeholder is a short example that fits at 360px and ends with `…`

### Motion
- Honor `prefers-reduced-motion`
- Animate `transform` and `opacity` only; never `transition: all`. A person can interrupt it

### Text and images
- `…` not `...`, curly quotes, `tabular-nums` for numbers in columns, `text-wrap: balance` on headings
- Buttons say what they do ("Save recipe", not "Continue"). Errors say how to fix it. Empty lists say what to do next
- Dates and numbers through `Intl`
- Images have a width and height or a fixed box; `loading="lazy"` below the fold. Lists over 50 items load in parts
- `color-scheme` and `theme-color` match the page

### Generated look
Signs that a page looks machine-made. Add none of them. A page has them already -> name them, and change them only when the owner asks.
- Gradients or emoji as decoration; an icon in a tinted square on every row
- The same rounded card, shadow and radius on everything
- A small capitals label above each heading; a pill or dot beside each label
- Text that sells or explains what the page already shows
