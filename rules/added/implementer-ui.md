## UI rules
A file name shows that this item changes a page. Follow these rules for the part of the page that the item adds or changes.
- The task file, AGENTS.md and the style of the app win over a rule here.
- Another part of the page breaks a rule -> do not change it. Name it in `notes` in one line.
- You cannot see the page. Check each rule in the code. The reviewer opens the page in a browser.
- The item adds or changes what the page does (a click, a key, a filter, a state that stays after a reload) -> one test runs that behavior, with the test tools of the repo: in a browser, or it runs the script of the page. A test that reads only the markup or the data of the page does not prove it.

{{skill:ui}}
