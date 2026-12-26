import { expect, test } from "@playwright/test";

test("landing page routes to registration and login", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /good food/i })).toBeVisible();
  await expect(page.getByText(/42 Indiranagar 100 Feet Road/i)).toBeVisible();
  await expect(page.getByText(/\+91 80 4123 0000/).first()).toBeVisible();
  await page.getByRole("link", { name: /find my meal/i }).click();
  await expect(page).toHaveURL(/\/register$/);
  await expect(page.getByRole("heading", { name: "Set your table." })).toBeVisible();
  await page.getByRole("link", { name: /already registered/i }).click();
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("heading", { name: "Welcome back." })).toBeVisible();
});

test("dashboard requires a session", async ({ page }) => {
  await page.route("**/api/**", route => route.fulfill({ status: 401, json: {} }));
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("heading", { name: "Welcome back." })).toBeVisible();
});

test("landing page fits a narrow mobile viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /good food/i })).toBeVisible();
  const sizes = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    content: document.documentElement.scrollWidth,
  }));
  expect(sizes.content).toBeLessThanOrEqual(sizes.viewport);
});

test("login and register cards render aligned on desktop and mobile", async ({ page }) => {
  await page.goto("/login");
  await expect(page.locator(".auth-card")).toBeVisible();
  await expect(page.locator(".auth-media img")).toBeVisible();
  await page.goto("/register");
  await expect(page.locator(".auth-card")).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  const sizes = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    content: document.documentElement.scrollWidth,
  }));
  expect(sizes.content).toBeLessThanOrEqual(sizes.viewport);
});

