## UI rules
A file name shows that this item changes a page. Follow these rules for the part of the page that the item adds or changes.
- The task file, AGENTS.md and the style of the app win over a rule here.
- Another part of the page breaks a rule -> do not change it. Name it in `notes` in one line.
- You cannot see the page. Check each rule in the code. The reviewer opens the page in a browser.
- The item adds or changes what the page does (a click, a key, a filter, a state that stays after a reload) -> one test runs that behavior, with the test tools of the repo: in a browser, or it runs the script of the page. A test that reads only the markup or the data of the page does not prove it.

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
