import { Page, expect } from "@playwright/test";

export const ADMIN_USER = "admin";
export const ADMIN_PASS = "admin12345";

export async function login(page: Page) {
  await page.goto("/admin/login");
  await page.fill('input[placeholder="用户名"]', ADMIN_USER);
  await page.fill('input[type="password"]', ADMIN_PASS);
  await page.getByRole("button", { name: "登录" }).click();
  await page.waitForURL("**/admin", { timeout: 15_000 });
  await expect(page.getByText("仪表盘")).toBeVisible();
}
