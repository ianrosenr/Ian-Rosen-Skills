## Question cards (section `cards`)
The cards teach architecture ideas that the reader can use again in other systems.
- One card for one general idea that the architecture uses (for example "check input at the trust boundary"). Never two cards for one idea.
- Question: a person who never saw the app can answer it. It has no app, file or class name. It asks "why", "when" or "what happens if", not only for a definition.
- Answer: the idea in plain words, when to use it, what it costs, then one short example from this app that agrees with the code.
- A first page has 6 cards, one for each main idea. Fewer only when the architecture has fewer ideas. A later full pass keeps the cards and adds one for each idea with no card.
- A card whose app example is false now -> correct it.
- The page has no cards section -> add it, with cards for the main ideas that the page has already.
- Markup and CSS: copy them from `index.html` in the page templates folder (the prompt gives its path): the section `<h2 id="cards">` with its cards, the `.quiz` and `.flip` CSS rules, and the `#cards` navigation link. Use no script: the page can run where scripts are blocked.
