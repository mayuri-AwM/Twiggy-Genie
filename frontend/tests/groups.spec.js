import { test, expect } from "@playwright/test";

test.use({ trace: "off" });

test("friends share a live cart and only the host confirms", async ({ page, browser, baseURL }) => {
  test.skip(process.env.TWIGGY_LOCAL_API !== "1", "Requires isolated local API");
  test.setTimeout(60000);
  page.setDefaultTimeout(10000);
  async function prepare(context) {
    const response = await context.request.post(baseURL + "/api/eval/token", {
      data: { city: "Bengaluru", diet: "veg", budget: 1000, allergens: [] },
    });
    expect(response.ok()).toBeTruthy();
    const { token } = await response.json();
    const saved = await context.request.patch(baseURL + "/api/cart/preferences", {
      headers: { Authorization: "Bearer " + token },
      data: { diet: "veg", max_total: 1000 },
    });
    expect(saved.ok()).toBeTruthy();
    await context.addCookies([{ name: "twiggy_session", value: token, url: baseURL, httpOnly: true }]);
  }
  const mobile = await browser.newContext({ viewport: { width: 380, height: 810 } });
  try {
    await prepare(page.context());
    await page.goto("/overview");
    await expect(page.locator(".meal-pick").first()).toBeVisible({ timeout: 12000 });
    await page.getByRole("button", { name: "Group Orders", exact: true }).click();
    await expect(page.locator(".group-hero img")).toBeVisible();
    await expect.poll(() => page.locator(".group-hero img").evaluate(img => img.naturalWidth)).toBeGreaterThan(500);
    await page.getByText("Create group order", { exact: true }).click();
    await page.getByLabel("Group name").fill("Friday lunch");
    await page.getByRole("combobox", { name: "Restaurant" }).selectOption("R001");
    await page.getByText("Create group", { exact: true }).click();
    await page.getByText("Get invite link").click();
    const link = await page.getByLabel("Invite link").inputValue();
    await page.getByText("Copy invite").click();
    await page.getByText("Copy invite").click();
    expect(await page.getByLabel("Invite link").inputValue()).toBe(link);
    await page.reload();
    await page.getByText("View shared cart").click();
    await page.getByText("Get invite link").click();
    await expect(page.getByLabel("Invite link")).toHaveValue(link);
    const friend = await mobile.newPage();
    friend.setDefaultTimeout(10000);
    await friend.goto(link);
    await expect(friend).toHaveURL(/\/login$/);
    const email = "guest-" + crypto.randomUUID() + "@example.org";
    const password = crypto.randomUUID();
    await friend.getByRole("link", { name: /Register/ }).click();
    await friend.getByLabel("Email").fill(email);
    await friend.getByLabel("Password").fill(password);
    await friend.getByLabel("Delivery address").fill("Test address");
    await mobile.grantPermissions(["geolocation"]);
    await mobile.setGeolocation({ latitude: 12.97, longitude: 77.59 });
    await friend.getByRole("button", { name: "Use my current location" }).click();
    await expect(friend.getByRole("status")).toContainText("Delivery pin set");
    await friend.getByRole("button", { name: /create account/i }).click();
    await expect(friend).toHaveURL(/login\?registered=1$/);
    await friend.getByLabel("Email").fill(email);
    await friend.getByLabel("Password").fill(password);
    await friend.getByRole("button", { name: /sign in/i }).click();
    await expect(friend).toHaveURL(/\/groups$/);
    await friend.getByRole("combobox", { name: "Diet" }).selectOption("veg");
    await friend.getByLabel("Budget (₹)").fill("1000");
    await friend.getByRole("button", { name: "Save order preferences" }).click();
    await expect(friend.locator(".group-join h3")).toHaveText("Friday lunch");
    await friend.getByRole("button", { name: "Join group" }).click();
    await friend.getByText("← All groups").click();
    await expect(friend.locator(".group-hero")).toBeVisible();
    expect(await friend.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(380);
    await friend.getByText("Join with link").click();
    await friend.getByLabel("Invitation link").fill("invalid-link");
    await expect(friend.getByRole("alert")).toContainText("invalid");
    await friend.getByLabel("Invitation link").fill(link);
    await friend.getByRole("button", { name: "Join group" }).click();
    await expect(friend.getByText(/2 members/)).toBeVisible();
    await friend.locator(".room-layout article button").first().click();
    await expect(friend.locator(".line-edit")).toBeVisible();
    await expect(friend.getByText("Review group order")).toHaveCount(0);
    await expect(friend.locator(".kitchen-rail nav")).toBeHidden();
    expect(await friend.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(380);
    await expect(page.locator(".line-edit")).toBeVisible({ timeout: 9500 });
    await page.getByRole("button", { name: "Review group order" }).click();
    await page.getByRole("button", { name: "Confirm group order" }).click();
    await expect(page.getByText("PLACED", { exact: true })).toBeVisible();
    await expect(friend.getByText("PLACED", { exact: true })).toBeVisible({ timeout: 9500 });
    await friend.getByRole("button", { name: /Menu/ }).click();
    await expect(friend.getByRole("button", { name: "Genie Chat" })).toBeVisible();
  } finally {
    await mobile.close();
  }
});
