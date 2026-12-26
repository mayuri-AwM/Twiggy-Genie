import { expect, test } from "@playwright/test";

test("landing and auth visits rotate food photos and fall back offline", async ({ page }) => {
  const photos = new Set();
  await page.route("https://images.unsplash.com/**", route => route.fulfill({
    contentType: "image/svg+xml",
    body: '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"/>',
  }));
  for (const path of ["/", "/register", "/login", "/login"]) {
    await page.goto(path);
    const image = page.locator("main img").first();
    await expect(image).toHaveAttribute("src", /^https:\/\/images\.unsplash\.com\/photo-/);
    photos.add(await image.getAttribute("src"));
  }
  expect(photos.size).toBe(4);
  await page.route("https://images.unsplash.com/**", route => route.abort());
  await page.reload();
  await expect(page.locator(".auth-media img")).toHaveAttribute("src", "/images/harvest-bowl.jpg");
});

test("city picker uses the themed menu and supports the keyboard", async ({ page }) => {
  await page.goto("/register");
  const city = page.getByRole("combobox", { name: "Delivery city" });
  await expect(city).toHaveCSS("border-radius", "14px");
  await city.click();
  await expect(city).toHaveCSS("appearance", "base-select");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect(city).toHaveValue("Pune");
});

test("speech replies follow voice messages only and can be stopped", async ({ page }) => {
  await page.addInitScript(() => {
    window.spoken = [];
    window.SpeechRecognition = class {
      start() { this.onresult({ results: [[{ transcript: "Find a dosa" }]] }); }
      stop() { this.onend(); }
      abort() { this.onend(); }
    };
    window.speechSynthesis.speak = speech => window.spoken.push(speech.text);
  });
  await page.route("**/api/**", route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/chat/stream")) return route.fulfill({
      contentType: "text/event-stream",
      body: 'data: {"type":"message_delta","text":"Try the "}\n\ndata: {"type":"message_delta","text":"masala dosa."}\n\ndata: {"type":"done"}\n\n',
    });
    const body = path.endsWith("/cart")
      ? { preferences_set: true, order_diet: "veg", max_total: 500, items: [], warnings: [], total: 0 }
      : path.endsWith("/orders") ? { orders: [] } : { city: "Pune" };
    return route.fulfill({ json: body });
  });
  await page.goto("/dashboard");
  await page.getByRole("button", { name: "Speak to order" }).click();
  await expect(page.getByText("Listening…")).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "Speak replies" })).toHaveCount(0);
  await page.getByRole("button", { name: "Done listening" }).click();
  await expect(page.getByLabel("Message Genie")).toHaveValue("Find a dosa");
  const send = page.getByRole("button", { name: /Send/ });
  await send.click();
  await page.getByRole("button", { name: "Stop speaking" }).click();
  await page.getByLabel("Message Genie").fill("What else?");
  await send.click();
  await expect(page.locator(".bubble.assistant")).toHaveCount(2);
  await expect(send).toBeEnabled();
  expect(await page.evaluate(() => window.spoken)).toEqual(["Try the masala dosa."]);
});


test("Genie shows live tracking inside the conversation", async ({ page }) => {
  const id = "00000000-0000-0000-0000-000000000001";
  await page.route("**/api/**", route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/chat/stream")) return route.fulfill({
      contentType: "text/event-stream",
      body: 'data: {"type":"tool_start","name":"place_order"}' + String.fromCharCode(10).repeat(2)
        + 'data: {"type":"tool_result","name":"place_order","result":{"order_id":"' + id + '","status":"PLACED"}}' + String.fromCharCode(10).repeat(2)
        + 'data: {"type":"message_delta","text":"Order placed."}' + String.fromCharCode(10).repeat(2),
    });
    if (path.endsWith("/stream")) return route.fulfill({
      contentType: "text/event-stream",
      body: 'data: {"type":"order_status","order":{"status":"PREPARING","timeline":[{"status":"PLACED"},{"status":"PREPARING"}]}}' + String.fromCharCode(10).repeat(2)
        + 'data: {"type":"order_status","order":{"status":"DELIVERED","timeline":[{"status":"PLACED"},{"status":"DELIVERED"}]}}' + String.fromCharCode(10).repeat(2),
    });
    return route.fulfill({ json: path.endsWith("/cart")
      ? {preferences_set:true,order_diet:"veg",max_total:500,items:[],warnings:[],total:0}
      : path.endsWith("/orders") ? {orders:[]} : {city:"Pune"} });
  });
  await page.goto("/dashboard");
  await page.getByLabel("Message Genie").fill("yes");
  await page.getByRole("button", {name:/Send/}).click();
  const tracker = page.getByRole("region", {name:"Live order tracking"});
  await expect(tracker.getByRole("status")).toHaveText("DELIVERED");
  await expect(page.getByText("place order", {exact:false}).first()).toBeVisible();
});
