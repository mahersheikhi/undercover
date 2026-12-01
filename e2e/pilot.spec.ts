import { expect, test } from "@playwright/test";

test("a handler reviews a claim, signs off and records simulated payment", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Claims, clearly handled." }),
  ).toBeVisible();
  await page.getByRole("button", { name: /CLM-1003/ }).click();
  await expect(
    page.getByRole("heading", { name: /Hospital visit abroad/ }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Run UnderCover Agent" }).click();
  await expect(
    page.getByRole("button", { name: "Sign off payout" }),
  ).toBeVisible();
  await expect(
    page.getByText("Payment is held until a handler signs off."),
  ).toBeVisible();
  await expect(
    page.getByText("The stub evaluated the policy wording."),
  ).toBeVisible();
  await expect(
    page.getByText(
      /The treatment followed a sudden injury during the covered trip/,
    ),
  ).toBeVisible();
  await expect(page.getByText("Section 7: Emergency Medical")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Record simulated payment" }),
  ).toHaveCount(0);

  await page.getByLabel("Handler").selectOption("HND-01");
  await page.getByRole("button", { name: "Sign off payout" }).click();
  await page.getByRole("button", { name: "Record simulated payment" }).click();
  await expect(page.getByText(/Paid \$2,400\.00/)).toBeVisible();

  await page.getByRole("button", { name: "Agent instructions" }).click();
  await expect(page.getByText(/The wording takes precedence/)).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Queue agent" }),
  ).toBeVisible();
  await expect(
    page.getByText("Instructions cannot be edited here"),
  ).toBeVisible();
});

test("a capped run shows retries, handover and the sections read", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByLabel("Trial claim limit").fill("3");
  await page.getByRole("button", { name: "Run capped trial" }).click();
  const list = page.getByRole("list", { name: "Agent to-do list" });
  await expect(list.getByRole("listitem")).toHaveCount(3);
  await expect(list.getByText(/left for a handler/)).toBeVisible();
  await expect(page.getByText(/2 decided, 1 left for a handler/)).toBeVisible();
  await list.getByRole("button", { name: "CLM-1001" }).click();
  await expect(page.getByText("Review will be retried")).toBeVisible();
  await expect(
    page.getByText(/Claims manual 2026.2 · 9. Repeat claims/),
  ).toBeVisible();
});
