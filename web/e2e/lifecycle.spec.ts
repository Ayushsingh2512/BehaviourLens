import { test, expect } from "@playwright/test";
test("offline incident lifecycle", async ({ page }, info) => {
  await page.setViewportSize({ width: 1440, height: 940 });
  await page.goto("/");
  const click = async (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  const nav = async (name: string) =>
    page.getByRole("link", { name, exact: true }).click();
  await page.getByLabel("Project token").fill(process.env.TEST_TOKEN!);
  await click("Connect");
  await nav("Providers");
  await click("Register endpoint");
  await page.locator("label").filter({hasText:/Probe suite/}).locator("select").selectOption({label:"Core behaviors · v1"});
  await click("Collect baseline");
  await expect(
    page.getByText("HEALTHY", { exact: true }).first(),
  ).toBeVisible();
  await nav("Baselines");
  await click("Save schedule");
  await expect(page.getByText(/Next check/)).toBeVisible();
  await page.getByLabel("Scenario").selectOption("json");
  await click("Apply scenario");
  await expect(page.getByText(/Simulator updated/)).toBeVisible();
  await click("Run now");
  await expect(page.getByText(/Candidate detected/)).toBeVisible();
  await expect(
    page.getByText("CONFIRMED", { exact: true }).first(),
  ).toBeVisible();
  await nav("Incidents");
  await click("View evidence");
  await expect(page.getByText(/Independent confirmation/)).toBeVisible();
  await expect(page.getByText("Observation batches")).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Bonferroni p" }).first()).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Reference / current blocks" }).first()).toBeVisible();
  await page.screenshot({path:info.outputPath("evidence.png"),fullPage:true});
  await nav("Overview");
  await expect(page.getByText("Behavioral fingerprint")).toBeVisible();
  await page.screenshot({path:info.outputPath("overview.png"),fullPage:true});
  await page.setViewportSize({ width: 390, height: 840 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.setViewportSize({ width: 1440, height: 940 });
  await nav("Benchmarks");
  await expect(page.getByRole("heading", { name: "Live evaluations" })).toBeVisible();
  await expect(page.getByText("No live campaign results have been recorded.")).toBeVisible();
  await click("Run benchmark");
  await expect(page.getByText("adaptive",{exact:true})).toBeVisible();
  await nav("Incidents");
  await click("Resolve");
  await expect(page.getByText("Resolved",{exact:true})).toBeVisible();
  await nav("Probe suites");
  await click("Save suite");
  await expect(page.locator("label").filter({hasText:/Probe suite/}).locator("select").locator("option:checked")).toHaveText(/Custom suite · v/);
  await nav("Probe suites");
  await expect(page.locator("summary").filter({hasText:/Custom suite · v/}).first()).toBeVisible();

  const views = [
    "Overview", "Models", "Providers", "Fingerprint", "Probe suites", "Baselines",
    "Drift analytics", "Investigations", "Incidents", "Run history", "Benchmarks",
    "Costs & tokens", "Settings",
  ];
  for (const view of views) {
    await nav(view);
    await expect(page.getByRole("heading", { name: view, exact: true })).toBeVisible();
    await expect(page.getByRole("link", { name: view, exact: true })).toBeVisible();
  }
  await expect(page.getByRole("heading", { name: "Incident notifications" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Audit log" })).toBeVisible();
  await page.screenshot({path:info.outputPath("audit-settings.png"),fullPage:true});
});




