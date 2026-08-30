import { test, expect } from "@playwright/test";
import { login } from "./helpers";

test("登录：错误密码提示，正确密码进入后台", async ({ page }) => {
  await page.goto("/admin/login");
  await page.fill('input[placeholder="用户名"]', "admin");
  await page.fill('input[type="password"]', "wrong-password");
  await page.getByRole("button", { name: "登录" }).click();
  await expect(page.getByText("用户名或密码错误")).toBeVisible();

  await login(page);
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByText("仪表盘")).toBeVisible();
});

test("未登录访问后台被重定向到登录页", async ({ page }) => {
  await page.goto("/admin/posts");
  await expect(page).toHaveURL(/\/admin\/login/);
});
