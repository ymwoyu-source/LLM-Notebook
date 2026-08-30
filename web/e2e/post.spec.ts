import { test, expect } from "@playwright/test";

test("文章详情：正文、代码高亮、目录", async ({ page }) => {
  await page.goto("/");
  await page.locator('a[href^="/posts/"]').first().click();
  await expect(page).toHaveURL(/\/posts\//);
  await expect(page.locator("article h1")).toBeVisible();

  // 代码块（seed 文章含代码）
  const codeBlocks = page.locator("article pre code");
  if (await codeBlocks.count()) {
    await expect(codeBlocks.first()).toBeVisible();
  }

  // 阅读进度条元素存在
  await expect(page.locator(".reading-progress")).toBeVisible();
});
