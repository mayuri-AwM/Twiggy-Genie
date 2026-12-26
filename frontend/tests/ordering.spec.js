import { test, expect } from "@playwright/test";

test("order preferences, restaurant choices, and tracking", async ({ page }) => {
  const empty = { items: [], total: 0, warnings: [], preferences_set: false, order_diet: null, max_total: null };
  let cart = { ...empty };
  let orders = [];
  let sawSpicySearch = false;
  const orderId = "00000000-0000-0000-0000-000000000001";
  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname.replace("/api", "");
    let body = {};
    if (path === "/cart") body = cart;
    else if (path === "/profile") body = { city: "Bengaluru", allergens: [] };
    else if (path === "/orders" && request.method() === "GET") body = { orders };
    else if (path === "/cart/preferences") {
      const prefs = request.postDataJSON();
      cart = { ...cart, preferences_set: true, order_diet: prefs.diet, max_total: prefs.max_total };
      body = cart;
    } else if (path === "/restaurants") {
      if (url.searchParams.get("min_spice") === "3") sawSpicySearch = true;
      const dish = { name: "Masala Dosa (Regular)", allergens: [], price: 100, eta_minutes: 25 };
      body = { restaurants: [
        { id: "R001", name: "Dosa House", matching_dishes: [{ ...dish, id: "D0001", restaurant_id: "R001" }] },
        { id: "R002", name: "South Kitchen", matching_dishes: [{ ...dish, name: "Masala Dosa (Special)", id: "D0002", restaurant_id: "R002", eta_minutes: 32 }] },
      ] };
    } else if (path === "/images/dishes") body = { images: {} };
    else if (path === "/cart/items") {
      expect(request.postDataJSON().dish_id).toBe("D0002");
      cart = { ...cart, items: [{ id: "D0002", name: "Masala Dosa (Special)", price: 100, quantity: 1 }], total: 100 };
      body = cart;
    } else if (path === "/orders/preview") body = { items: cart.items, total: 100, eta_minutes: 32, confirmation_id: "preview" };
    else if (path === "/orders" && request.method() === "POST") {
      body = { order_id: orderId, status: "PLACED", total: 100 };
      orders = [body];
      cart = { ...empty, preferences_set: true, order_diet: "veg", max_total: 500 };
    } else if (path === "/orders/" + orderId + "/stream") {
      await route.fulfill({ contentType: "text/event-stream", headers: { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*" },
        body: 'data: {"type":"order_status","order":{"status":"PREPARING","timeline":[]}}\n\ndata: {"type":"order_status","order":{"status":"DELIVERED","timeline":[]}}\n\n' });
      return;
    }
    await route.fulfill({ json: body, headers: { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*" } });
  });
  await page.goto("/dashboard");
  await page.getByRole("combobox", { name: "Diet" }).selectOption("veg");
  await page.getByLabel("Budget (₹)").fill("500");
  await page.getByRole("button", { name: "Save order preferences" }).click();
  await page.getByRole("button", { name: "Explore" }).click();
  await page.getByLabel("Dish or cuisine").fill("spicy");
  await page.getByRole("button", { name: "Search" }).click();
  await expect.poll(() => sawSpicySearch).toBe(true);
  await expect(page.getByText("Masala Dosa", { exact: true })).toHaveCount(1);
  await page.getByRole("combobox", { name: "Restaurant for Masala Dosa" }).selectOption("D0002");
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await expect(page.locator(".toast-notice")).toContainText(/Added Masala Dosa to cart/i);
  await page.getByRole("navigation", { name: "Kitchen" }).getByRole("button", { name: /Cart/i }).click();
  await page.getByRole("button", { name: /Review order/ }).click();
  await page.getByRole("button", { name: "Confirm order" }).click();
  await expect(page.getByText("Vegetarian · Budget ₹500")).toBeVisible();
  await expect(page.getByRole("button", { name: "Save order preferences" })).toHaveCount(0);
  await expect(page.locator(".placed-order").getByText(/Order placed/i)).toBeVisible();
  await expect(page.locator(".cart").getByRole("button", { name: /Order placed/i })).toBeDisabled();
  await page.locator(".placed-order").getByRole("button", { name: /Track order/ }).click();
  await expect(page.getByRole("list", { name: "Order status timeline" })).toBeVisible();
  await expect(page.locator('.tracking-timeline [aria-current="step"]')).toHaveText(/delivered/i);
});



