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
  await expect(page.getByText(/Do not use the claims manual/)).toBeVisible();
  await expect(
    page.getByText("Instructions cannot be edited here"),
  ).toBeVisible();
});
