import { test, expect } from "@playwright/test";
test("register, launch, inspect replay and navigate on mobile", async ({
  page,
}) => {
  await page.goto("/register");
  await page
    .getByLabel("Email address")
    .fill("demo-" + Date.now() + "@example.test");
  await page
    .getByLabel("Password", { exact: true })
    .fill("local-benchmark-demo");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(
    page.getByRole("heading", { name: "Evaluation overview" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "New benchmark" }).click();
  await page
    .getByLabel("Dataset", { exact: true })
    .selectOption({ label: "Ecommerce" });
  await expect(
    page.getByLabel("Version", { exact: true }).locator("option"),
  ).toHaveCount(1);
  await page.getByRole("button", { name: "Launch benchmark" }).click();
  await expect(
    page.getByRole("heading", { name: "Execution monitor" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Evaluation results" }).click();
  await page.locator("tbody a").first().click({ timeout: 20000 });
  await expect(
    page.getByRole("heading", { name: "Execution replay" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Overview", exact: true }).click();
  await expect(page.getByText("Recent benchmarks")).toBeVisible();
  await expect(page.locator(".stat strong").first()).toBeVisible();
  const dismiss = page.getByRole("button", { name: "Dismiss notification" });
  if (await dismiss.isVisible()) await dismiss.click();
  if (process.env.SCREENSHOT_PATH)
    await page.screenshot({
      path: process.env.SCREENSHOT_PATH,
      fullPage: true,
    });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Dataset explorer" }).click();
  await expect(
    page.getByRole("heading", { name: "Dataset explorer" }),
  ).toBeVisible();
});

test("protected routes, invalid credentials and required form fields",async({page})=>{
  await page.goto("/models");
  await expect(page).toHaveURL(/\/login$/);
  await page.getByRole("button",{name:"Sign in"}).click();
  await expect(page.getByLabel("Email address")).toBeFocused();
  await page.getByLabel("Email address").fill("unknown-"+Date.now()+"@example.test");
  await page.getByLabel("Password",{exact:true}).fill("unregistered-password");
  await page.getByRole("button",{name:"Sign in"}).click();
  await expect(page.getByRole("status")).toContainText("Invalid credentials");
});
