# Review rules

This service moves money. When you review a change here:

- Follow every value that leaves the service to the function that receives it. Check the unit and the type it expects.
- When a change adds a status, a column or a table, search the whole repository for code that reads the old ones, not
  only the changed files.
- Ask what happens when two requests run at the same time, and when a step fails half way.
- Every endpoint checks who is asking.
- Every connection goes back to the pool on every path.
- Report a bug that was there before the change when it can lose or leak money.

Do not report style, naming or missing comments.
