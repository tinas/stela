# End-to-end tests

- Find elements the way a user does: `getByRole`, `getByLabel`, `getByText`. Never by CSS class or XPath.
- Each test creates the data it needs through the API, and never depends on another test.
- Never wait a fixed time. Wait for what the user would see: `await expect(locator).toBeVisible()`.
