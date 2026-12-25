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
  await page.getByLabel("Latitude").fill("12.97");
  await page.getByLabel("Longitude").fill("77.59");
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
