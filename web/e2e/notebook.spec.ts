import { test, expect } from "@playwright/test";
import { login } from "./helpers";

test("文章内嵌 Notebook：登录后可运行代码", async ({ page }) => {
  await login(page);
  await page.goto("/");
  // seed 第一篇文章内含 Notebook
  await page.getByRole("link", { name: /Jupyter|GIL|内核/ }).first().click();
  await expect(page).toHaveURL(/\/posts\//);

  const runBtn = page.getByRole("button", { name: "运行" }).first();
  await runBtn.waitFor({ state: "visible", timeout: 15_000 });
  await runBtn.click();

  // seed notebook 的第二个代码单元格打印 "求和："
  await expect(page.getByText(/求和：|数组：/).first()).toBeVisible({ timeout: 45_000 });
});
