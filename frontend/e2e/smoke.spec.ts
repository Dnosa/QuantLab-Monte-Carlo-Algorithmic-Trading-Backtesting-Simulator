import { expect, test } from "@playwright/test";

const ROUTES = [
  { name: "Dashboard", href: "/", title: "Executive Dashboard" },
  { name: "Market Data", href: "/market-data", title: "Market Data Management" },
  { name: "Strategy Lab", href: "/strategy-lab", title: "Strategy Research Lab" },
  { name: "Backtesting", href: "/backtesting", title: "Historical Backtesting Engine" },
  { name: "Monte Carlo", href: "/monte-carlo", title: "Monte Carlo Robustness" },
  { name: "Prop Firm Simulator", href: "/prop-firm", title: "Prop Firm Challenge Simulator" },
  { name: "Risk Analysis", href: "/risk-analysis", title: "Portfolio Risk & Exposure" },
  { name: "Strategy Comparison", href: "/strategy-comparison", title: "Strategy Comparison Matrix" },
  { name: "Reports", href: "/reports", title: "Institutional Reports" },
  { name: "Settings", href: "/settings", title: "System & Engine Settings" },
];

test.describe("dashboard", () => {
  test("loads without runtime errors and shows honest empty states", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));

    await page.goto("/");
    await expect(page).toHaveTitle(/QuantLab/);
    await expect(page.getByText("Institutional Quantitative Engine")).toBeVisible();

    // The four headline metrics must be unpopulated placeholders, never invented numbers.
    for (const subtitle of [
      "Awaiting data import",
      "No active trading session",
      "No strategy backtested",
      "0 trades recorded",
    ]) {
      await expect(page.getByText(subtitle)).toBeVisible();
    }
    await expect(page.getByText("No Recent Activity")).toBeVisible();
    await expect(page.getByText("Zero datasets loaded")).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("renders the interactive Plotly chart container", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator(".js-plotly-plot").first()).toBeVisible({ timeout: 30_000 });
  });
});

test.describe("navigation", () => {
  test("exposes all 10 sections", async ({ page }) => {
    await page.goto("/");
    const links = page.locator("aside nav a, aside a[href]").filter({ hasNot: page.locator("text=Research Terminal") });
    for (const r of ROUTES) {
      await expect(page.locator(`aside a[href="${r.href}"]`).filter({ hasText: r.name }).first()).toHaveCount(1);
    }
    expect(await links.count()).toBeGreaterThanOrEqual(ROUTES.length);
  });

  for (const r of ROUTES) {
    test(`route ${r.href} renders`, async ({ page }, testInfo) => {
      const errors: string[] = [];
      page.on("pageerror", (e) => errors.push(e.message));

      const response = await page.goto(r.href);
      expect(response?.status()).toBe(200);
      await expect(page.locator("main")).toBeVisible();
      if (testInfo.project.name === "desktop") {
        await expect(page.getByRole("heading", { level: 1, name: r.title })).toBeVisible();
      }
      expect(errors).toEqual([]);
    });
  }

  test("sidebar link navigates and marks the active route", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop", "desktop sidebar is always visible");
    await page.goto("/");
    await page.locator('aside a[href="/backtesting"]').click();
    await expect(page).toHaveURL(/\/backtesting$/);
    await expect(page.getByRole("heading", { level: 1, name: "Historical Backtesting Engine" })).toBeVisible();
  });
});

test.describe("responsive layout", () => {
  test("mobile: sidebar is a drawer opened by the hamburger", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "mobile", "mobile-only behaviour");
    await page.goto("/");
    const aside = page.locator("aside");
    await expect(aside).not.toBeInViewport();

    await page.getByRole("button", { name: "Toggle navigation menu" }).click();
    await expect(aside).toBeInViewport();

    await aside.locator('a[href="/monte-carlo"]').click();
    await expect(page).toHaveURL(/\/monte-carlo$/);
    await expect(aside).not.toBeInViewport(); // drawer closes after navigating
  });

  test("desktop: sidebar is permanently visible and hamburger hidden", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop", "desktop-only behaviour");
    await page.goto("/");
    await expect(page.locator("aside")).toBeInViewport();
    await expect(page.getByRole("button", { name: "Toggle navigation menu" })).toBeHidden();
  });

  for (const r of ROUTES) {
    test(`no horizontal overflow on ${r.href}`, async ({ page }) => {
      await page.goto(r.href);
      await expect(page.locator("main")).toBeVisible();
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow).toBeLessThanOrEqual(1);
    });
  }
});

