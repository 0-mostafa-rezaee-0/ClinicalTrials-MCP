# static

[`index.html`](index.html) is the whole front end: plain HTML, CSS and a few lines of JavaScript, no build step.

- A question box with example chips.
- The answer, with NCT citations turned into links to the registry (only links that match the `https://clinicaltrials.gov/study/NCT########` pattern are made clickable).
- A list of every MCP tool call the agent made, with its arguments and result, so you can see how the answer was built.

It is served by [`web.py`](../web.py) at `/`.
