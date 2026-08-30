import { test, expect } from "@playwright/test";

test("首页：标题、文章卡片、主题切换", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("LLM Notebook");
  // 文章卡片（至少一篇示例文章）
  const cards = page.locator('a[href^="/posts/"]');
  await expect(cards.first()).toBeVisible();
  expect(await cards.count()).toBeGreaterThanOrEqual(3);

  // 点击进入第一篇并验证详情
  await cards.first().click();
  await expect(page).toHaveURL(/\/posts\//);
  await expect(page.locator("article h1")).toBeVisible();
});

test("首页：切换暗色主题", async ({ page }) => {
  await page.goto("/");
  const toggle = page.getByTitle("切换主题");
  await toggle.click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await toggle.click();
  await expect(page.locator("html")).not.toHaveClass(/dark/);
});
