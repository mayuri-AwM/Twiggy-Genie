import { test, expect } from "@playwright/test";

test.use({ trace: "off" });

test("cookie login survives a reload and sign-out ends the session", async ({ page, context }) => {
  test.skip(process.env.TWIGGY_LOCAL_API !== "1", "Needs the isolated local API");
  const email = "test-" + crypto.randomUUID() + "@example.org";
  const password = crypto.randomUUID();
  await page.goto("/register");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByLabel("Delivery address").fill("Test address");
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation({ latitude: 12.97, longitude: 77.59 });
  await page.getByRole("button", { name: "Use my current location" }).click();
  await expect(page.getByRole("status")).toContainText("Delivery pin set");
  await page.getByRole("button", { name: /create account/i }).click();
  await expect(page).toHaveURL(/login\?registered=1$/);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByText("Bengaluru", { exact: true }).first()).toBeVisible();
  const cookie = (await context.cookies()).find(c => c.name === "twiggy_session");
  expect(cookie?.httpOnly).toBe(true);
  expect(cookie?.sameSite).toBe("Strict");
  expect(await page.evaluate(() => sessionStorage.getItem("session"))).toBeNull();
  await page.reload();
  await expect(page.getByText("Bengaluru", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/$/);
  expect((await context.cookies()).some(c => c.name === "twiggy_session")).toBe(false);
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
});

test("a legacy token-only API cannot cause a dashboard redirect loop", async ({ page }) => {
  await page.route("**/api/auth/login", route => route.fulfill({ json: { token: "legacy-test-value" } }));
  await page.goto("/login");
  await page.getByLabel("Email").fill("test@example.org");
  await page.getByLabel("Password").fill("test-password");
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByRole("alert")).toContainText("sign-in service needs an update");
  await expect(page).toHaveURL(/\/login$/);
  expect(await page.evaluate(() => sessionStorage.getItem("session"))).toBeNull();
  await expect(page.getByRole("button", { name: /sign in/i })).toBeEnabled();
});
