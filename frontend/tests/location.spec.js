import { test, expect } from "@playwright/test";

test("registration rejects unsupported locations and submits a pinned delivery location", async ({ page, context }) => {
  await page.addInitScript(() => {
    window.testPosition = { latitude: 34.08, longitude: 74.8 };
    navigator.geolocation.getCurrentPosition = success => success({ coords: window.testPosition });
  });
  await page.goto("/register");
  await page.getByRole("button", { name: "Use my current location" }).click();
  await expect(page.getByRole("status")).toContainText("Twiggy is unavailable here");
  await page.evaluate(() => { window.testPosition = { latitude: 18.52, longitude: 73.85 }; });
  await page.getByRole("button", { name: "Use my current location" }).click();
  await expect(page.getByRole("combobox", { name: "Delivery city" })).toHaveValue("Pune");
  await page.getByLabel("Delivery address").fill("12 Main Road, Pune");
  await page.getByLabel("Email").fill("test@example.org");
  await page.getByLabel("Password").fill("long-test-password");
  let submitted;
  await page.route("**/api/auth/signup", async route => {
    submitted = route.request().postDataJSON();
    await route.fulfill({ json: { signed_in: true } });
  });
  await page.getByRole("button", { name: /create account/i }).click();
  await expect(page).toHaveURL(/login\?registered=1$/);
  expect(submitted).toMatchObject({ city: "Pune", lat: 18.52, lng: 73.85, address: "12 Main Road, Pune" });
});
