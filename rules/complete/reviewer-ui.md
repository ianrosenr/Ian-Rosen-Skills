## Browser (it belongs to the section Proof)
A person can see the effect of a Done-when item on a page, also when the item changes only the code behind the page -> prove it with `run` in a real browser, and add a screenshot.
1. Build the front end. Start the app on a free localhost port with a temporary database. The app needs another service -> start a small fake one on localhost.
2. Run a Playwright script in Python with `browser.py` (the prompt gives its path). Its docstring has the command. It uses headless Chrome with an empty profile, and opens localhost only.
   - Run every browser check headless. Open a visible window only when the owner explicitly asks for it.
3. Do what the owner would do (click, type). Wait for the result text, never for a fixed time. Print that text: it is the `output`.
4. Save the screenshot as `<R>/proof-<n>.png`, with R as an absolute path. Give the path in `screenshot`.
5. Read each screenshot. It must show the result, with no secret or personal data.

Max 4 screenshots in a review. Chrome does not start -> use kind `test`, and put the reason in `why`.
