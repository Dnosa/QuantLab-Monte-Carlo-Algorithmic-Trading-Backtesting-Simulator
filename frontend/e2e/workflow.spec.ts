import { expect, test } from "@playwright/test";

/** Deterministic sine-wave candles - a test fixture, NOT market data. */
function fixtureCsv(n = 400): string {
  const rows = ["timestamp,open,high,low,close,volume"];
  const start = Date.UTC(2024, 0, 1);
  let prev = 100;
  for (let i = 0; i < n; i++) {
    const close = 100 + 10 * Math.sin(i / 6);
    const hi = Math.max(prev, close) + 0.5;
    const lo = Math.min(prev, close) - 0.5;
    rows.push(`${new Date(start + i * 3600_000).toISOString()},${prev},${hi},${lo},${close},1000`);
    prev = close;
  }
  return rows.join("\n");
}

test.describe("full stack: upload -> backtest -> Monte Carlo -> risk", () => {
  test.describe.configure({ mode: "serial" });

  test("a user can complete the whole research workflow", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop", "workflow is exercised once, on desktop");
    test.setTimeout(180_000);
    const email = `e2e-${Date.now()}@quantlab.io`;

    // 1. Private pages require an account.
    await page.goto("/backtesting");
    await expect(page.getByTestId("auth-form")).toBeVisible();

    // 2. Register through the UI.
    await page.getByRole("button", { name: "No account yet? Create one" }).click();
    await page.getByLabel("Display name").fill("E2E Trader");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill("CorrectHorse123!");
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page.getByTestId("signed-in-as")).toContainText(email);

    // 3. Upload a CSV; the validation report is shown and the dataset is listed.
    await page.goto("/market-data");
    await expect(page.getByText("No datasets uploaded yet")).toBeVisible();
    await page.getByTestId("file-input").setInputFiles({
      name: "fixture.csv",
      mimeType: "text/csv",
      buffer: Buffer.from(fixtureCsv()),
    });
    await expect(page.getByTestId("validation-report")).toContainText("valid");
    await expect(page.getByTestId("dataset-row")).toHaveCount(1);

    // 4. Run a backtest and inspect the real results.
    await page.goto("/backtesting");
    await expect(page.getByTestId("no-runs")).toBeVisible();
    await page.getByLabel("Fast SMA").fill("3");
    await page.getByLabel("Slow SMA").fill("8");
    await page.getByLabel("Allow short positions").check();
    await page.getByLabel("Commission").fill("0.05");
    await page.getByTestId("run-backtest").click();
    const result = page.getByTestId("backtest-result");
    await expect(result).toBeVisible({ timeout: 30_000 });
    await expect(page.getByTestId("metric-total-return")).toHaveText(/^-?\d+\.\d{2}%$/);
    await expect(page.getByTestId("metric-max-drawdown")).toHaveText(/^-?\d+\.\d{2}%$/);
    await expect(page.getByTestId("trade-table").locator("tbody tr").first()).toBeVisible();
    await expect(page.getByTestId("equity-chart").locator(".js-plotly-plot")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByTestId("run-table").locator("tbody tr")).toHaveCount(1);

    // 5. Monte Carlo on that run; a fixed seed makes it reproducible.
    await page.goto("/monte-carlo");
    await page.getByLabel("Simulations").fill("300");
    await page.getByLabel("Seed").fill("7");
    await page.getByTestId("run-mc").click();
    await expect(page.getByTestId("mc-result")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByTestId("mc-prob-profit")).toHaveText(/^\d+\.\d%$/);
    await expect(page.getByTestId("mc-fan").locator(".js-plotly-plot")).toBeVisible({ timeout: 30_000 });
    const median = await page.getByTestId("mc-median").innerText();
    await page.getByTestId("run-mc").click();
    await expect(page.getByTestId("mc-median")).toHaveText(median);
    await expect(page.getByTestId("mc-levels").locator("tbody tr")).toHaveCount(3);

    // 6. Risk analysis reads the same run.
    await page.goto("/risk-analysis");
    await expect(page.getByTestId("risk-result")).toBeVisible();
    await expect(page.getByTestId("var-table").locator("tbody tr")).toHaveCount(2);
    await expect(page.getByTestId("drawdown-chart").locator(".js-plotly-plot")).toBeVisible({ timeout: 30_000 });

    // 6b. Prop-firm challenge: user-defined rules replayed against the same backtest.
    await page.goto("/prop-firm");
    await expect(page.getByTestId("no-profiles")).toBeVisible();
    await page.getByRole("button", { name: /Fill a generic example/ }).click();
    await page.getByLabel("Profile name").fill("E2E rules");
    await page.getByTestId("save-profile").click();
    await expect(page.getByTestId("profile-row")).toHaveCount(1);
    await page.getByLabel("Simulations").fill("300");
    await page.getByLabel("Seed").fill("5");
    await page.getByTestId("run-prop-sim").click();
    await expect(page.getByTestId("prop-result")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByTestId("prop-replay-status")).toHaveText(
      /Passed|Incomplete|Daily loss limit breached|Total loss limit breached|Time limit expired/,
    );
    await expect(page.getByTestId("prop-pass-probability")).toHaveText(/^\d+\.\d%$/);
    const probability = await page.getByTestId("prop-pass-probability").innerText();
    await expect(page.getByTestId("prop-breakdown").locator(".js-plotly-plot")).toBeVisible({ timeout: 30_000 });
    await page.getByTestId("run-prop-sim").click(); // same seed -> same probability
    await expect(page.getByTestId("prop-pass-probability")).toHaveText(probability);

    // 6c. Reports page lists the run with PDF & Excel export buttons.
    await page.goto("/reports");
    await expect(page.getByTestId("reports-table").locator("tbody tr")).toHaveCount(1);
    const pdfBtn = page.getByRole("button", { name: "PDF" }).first();
    await expect(pdfBtn).toBeVisible();

    // 7. Signing out locks the private pages again.
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page.getByTestId("auth-form")).toBeVisible();
  });

  test("wrong credentials show an error and keep the user signed out", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop", "desktop only");
    await page.goto("/market-data");
    await page.getByLabel("Email").fill("nobody@quantlab.io");
    await page.getByLabel("Password").fill("not-a-real-password");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByTestId("auth-form").getByRole("alert")).toContainText(/incorrect email or password/i);
    await expect(page.getByTestId("auth-form")).toBeVisible();
  });
});


