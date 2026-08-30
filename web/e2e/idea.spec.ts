import { test, expect } from "@playwright/test";
import { login } from "./helpers";

test("灵感工坊：生成并保存为文章", async ({ page }) => {
  await login(page);
  await page.goto("/admin/ideas");

  await page.fill("textarea[placeholder*=\"布朗运动\"]", "用通俗语言解释什么是向量数据库");
  await page.getByRole("button", { name: "生成文章" }).click();

  // 等待流式结果出现（保存按钮在生成完成后可点击）
  const saveBtn = page.getByRole("button", { name: "保存为文章" });
  await saveBtn.waitFor({ state: "visible", timeout: 30_000 });
  // 结果区应有内容
  await expect(page.locator("text=生成结果").first()).toBeVisible();

  await saveBtn.click();
  await page.getByRole("button", { name: "保存", exact: true }).first().click();
  await expect(page.getByText("已保存为文章")).toBeVisible();
});
