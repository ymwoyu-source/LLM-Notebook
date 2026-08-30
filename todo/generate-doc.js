/**
 * LLM Notebook 项目文档生成器
 * 生成阿里大厂标准的 PRD + SDD 合并文档
 */

const fs = require("fs");
const path = require("path");

const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  Header, Footer, AlignmentType, LevelFormat,
  TableOfContents, HeadingLevel, BorderStyle, WidthType, ShadingType,
  PageNumber, PageBreak, TabStopType, TabStopPosition,
} = require("docx");

// ==================== 常量定义 ====================
const FONT_TITLE = "Microsoft YaHei";  // 微软雅黑
const FONT_BODY = "SimSun";             // 宋体
const FONT_CODE = "Courier New";        // 等宽字体
const COLOR_BLUE_HEADER = "2E75B6";     // 蓝色表头
const COLOR_P0 = "CC0000";              // P0 红色
const COLOR_P1 = "E67E22";              // P1 橙色
const COLOR_P2 = "2E75B6";              // P2 蓝色

// 页边距：上下2.54cm=1440DXA, 左右3.17cm=1800DXA
const MARGIN_TOP = 1440;
const MARGIN_BOTTOM = 1440;
const MARGIN_LEFT = 1800;
const MARGIN_RIGHT = 1800;

// A4纸张
const PAGE_WIDTH = 11906;
const PAGE_HEIGHT = 16838;
const CONTENT_WIDTH = PAGE_WIDTH - MARGIN_LEFT - MARGIN_RIGHT; // 8306

// ==================== 辅助函数 ====================

/** 创建正文段落 */
function bodyP(text, opts = {}) {
  const runs = [];
  if (typeof text === "string") {
    runs.push(new TextRun({ text, font: FONT_BODY, size: 24, ...opts.runOpts }));
  } else if (Array.isArray(text)) {
    text.forEach(t => {
      if (typeof t === "string") runs.push(new TextRun({ text: t, font: FONT_BODY, size: 24 }));
      else runs.push(new TextRun({ font: FONT_BODY, size: 24, ...t }));
    });
  }
  return new Paragraph({
    spacing: { line: 360, after: 120 },
    ...opts.paraOpts,
    children: runs,
  });
}

/** 创建代码块段落 */
function codeP(text) {
  return new Paragraph({
    spacing: { line: 276 },
    indent: { left: 360 },
    children: [new TextRun({ text, font: FONT_CODE, size: 20, color: "333333" })],
  });
}

/** 创建多行代码块 */
function codeBlock(lines) {
  return lines.map(l => codeP(l));
}

/** 创建带优先级标签的文本 */
function priorityText(text, priority) {
  const colorMap = { P0: COLOR_P0, P1: COLOR_P1, P2: COLOR_P2 };
  return [
    { text: text + " ", font: FONT_BODY, size: 24 },
    { text: `[${priority}]`, font: FONT_BODY, size: 22, bold: true, color: colorMap[priority] || "333333" },
  ];
}

/** 蓝色表头单元格 */
function headerCell(text, width) {
  const border = { style: BorderStyle.SINGLE, size: 1, color: "CCCCCC" };
  return new TableCell({
    borders: { top: border, bottom: border, left: border, right: border },
    width: { size: width, type: WidthType.DXA },
    shading: { fill: COLOR_BLUE_HEADER, type: ShadingType.CLEAR },
    margins: { top: 80, bottom: 80, left: 120, right: 120 },
    verticalAlign: "center",
    children: [new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [new TextRun({ text, font: FONT_BODY, size: 22, bold: true, color: "FFFFFF" })],
    })],
  });
}

/** 普通单元格 */
function dataCell(content, width, opts = {}) {
  const border = { style: BorderStyle.SINGLE, size: 1, color: "CCCCCC" };
  const children = [];
  if (typeof content === "string") {
    children.push(new Paragraph({
      ...opts.paraOpts,
      children: [new TextRun({ text: content, font: FONT_BODY, size: 22, ...opts.runOpts })],
    }));
  } else if (Array.isArray(content)) {
    content.forEach(c => {
      if (typeof c === "string") {
        children.push(new Paragraph({ children: [new TextRun({ text: c, font: FONT_BODY, size: 22 })] }));
      } else {
        const runs = c.map(item => {
          if (typeof item === "string") return new TextRun({ text: item, font: FONT_BODY, size: 22 });
          return new TextRun({ font: FONT_BODY, size: 22, ...item });
        });
        children.push(new Paragraph({ children: runs }));
      }
    });
  }
  return new TableCell({
    borders: { top: border, bottom: border, left: border, right: border },
    width: { size: width, type: WidthType.DXA },
    margins: { top: 60, bottom: 60, left: 120, right: 120 },
    verticalAlign: "center",
    children,
  });
}

/** 创建简单表格 */
function simpleTable(headers, rows, colWidths) {
  const totalWidth = colWidths.reduce((a, b) => a + b, 0);
  return new Table({
    width: { size: totalWidth, type: WidthType.DXA },
    columnWidths: colWidths,
    rows: [
      new TableRow({ children: headers.map((h, i) => headerCell(h, colWidths[i])) }),
      ...rows.map(row => new TableRow({
        children: row.map((cell, i) => dataCell(cell, colWidths[i])),
      })),
    ],
  });
}

/** 空行 */
function emptyLine() {
  return new Paragraph({ spacing: { after: 60 }, children: [] });
}

/** 小节标题（非 Heading 级别，加粗正文） */
function subTitle(text) {
  return new Paragraph({
    spacing: { before: 200, after: 100, line: 360 },
    children: [new TextRun({ text, font: FONT_TITLE, size: 24, bold: true })],
  });
}

// ==================== 封面 ====================
function createCoverSection() {
  return {
    properties: {
      page: {
        size: { width: PAGE_WIDTH, height: PAGE_HEIGHT },
        margin: { top: MARGIN_TOP, bottom: MARGIN_BOTTOM, left: MARGIN_LEFT, right: MARGIN_RIGHT },
      },
    },
    children: [
      // 大量空白
      ...Array(8).fill(null).map(() => new Paragraph({ children: [] })),
      // 项目名称
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { after: 200 },
        children: [new TextRun({ text: "LLM Notebook", font: FONT_TITLE, size: 56, bold: true, color: COLOR_BLUE_HEADER })],
      }),
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { after: 400 },
        children: [new TextRun({ text: "AI驱动在线编程沙箱平台", font: FONT_TITLE, size: 36, color: "555555" })],
      }),
      // 分隔线
      new Paragraph({
        border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: COLOR_BLUE_HEADER, space: 1 } },
        spacing: { after: 400 },
        children: [],
      }),
      // 文档信息
      ...[
        ["文档类型", "产品需求文档(PRD) + 系统设计文档(SDD)"],
        ["版本", "v2.0"],
        ["日期", "2026-08-30"],
        ["状态", "评审中"],
        ["密级", "内部"],
      ].map(([label, value]) =>
        new Paragraph({
          alignment: AlignmentType.CENTER,
          spacing: { after: 100, line: 360 },
          children: [
            new TextRun({ text: label + "：", font: FONT_BODY, size: 24, bold: true }),
            new TextRun({ text: value, font: FONT_BODY, size: 24 }),
          ],
        })
      ),
      // 分页
      new Paragraph({ children: [new PageBreak()] }),
    ],
  };
}

// ==================== 正文 ====================
function createContentSection() {
  const children = [];

  // ---- 目录 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_1,
      children: [new TextRun({ text: "目录", font: FONT_TITLE })],
    })
  );
  children.push(new TableOfContents("目录", { hyperlink: true, headingStyleRange: "1-3" }));
  children.push(new Paragraph({ children: [new PageBreak()] }));

  // ================================================================
  // 第一部分：产品需求文档（PRD）
  // ================================================================
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_1,
      children: [new TextRun({ text: "第一部分：产品需求文档（PRD）", font: FONT_TITLE })],
    })
  );

  // ---- 1. 项目概述 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "1. 项目概述", font: FONT_TITLE })],
    })
  );

  // 1.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "1.1 项目背景", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("技术博客领域长期存在三大痛点："));
  children.push(bodyP(priorityText("痛点一：起笔成本高。技术博主在写作时常常面临“白纸综合征”，从零开始组织文章结构、选择技术深度、编排代码示例，写作门槛高居不下。", "P0")));
  children.push(bodyP(priorityText("痛点二：代码与文章割裂。传统博客平台仅支持静态代码块展示，读者无法在线运行、修改、验证代码，导致技术文章的可交互性和可信度大打折扣。", "P0")));
  children.push(bodyP(priorityText("痛点三：平台同质化。现有平台（CSDN/Jianshu/Dev.to）功能雷同，缺乏差异化竞争力，且平台绑定形成数据孤岛，迁移成本高。", "P1")));

  // 1.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "1.2 产品定位", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("LLM Notebook = 个人博客 + AI写作助手 + 在线Jupyter执行环境"));
  children.push(bodyP("以下简称“三位一体”模型：内容发布域 + 智能写作域 + 计算执行域三者融合，打造一站式技术内容创作与分享平台。"));

  // 1.3
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "1.3 目标用户", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("主要目标用户：技术博主/开发者，偏好自托管场景，具备基本Docker部署能力。次要用户：读者/访客，浏览已发布文章并可选执行内嵌代码。"));

  // 1.4
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "1.4 核心价值主张", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("① Idea→结构化草稿：用户输入灵感关键词，AI生成结构化草稿，大幅降低起笔门槛。"));
  children.push(bodyP("② 文章内嵌可执行Notebook：文章中的代码不再是静态展示，读者可在线运行、查看结果，真正实现“可交互技术文章”。"));
  children.push(bodyP("③ AI流式改写：支持8种改写动作（润色/扩写/精简/续写/重标题/摘要/标签/翻译），实现二次创作闭环。"));

  // ---- 2. 产品架构（最小设计理念） ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "2. 产品架构（最小设计理念）", font: FONT_TITLE })],
    })
  );

  // 2.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "2.1 核心三域", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("产品架构围绕三个核心域构建："));
  children.push(simpleTable(
    ["域", "核心实体", "职责"],
    [
      ["内容域", "Post / Tag / Category", "文章发布、分类、标签、搜索、归档"],
      ["计算域", "Notebook / Kernel", "Jupyter Notebook管理、内核生命周期、代码执行、流式输出"],
      ["智能域", "LLM / Idea", "AI生成、改写、灵感输入、参数控制、Mock模式"],
    ],
    [1500, 2500, 4306]
  ));

  // 2.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "2.2 域间关系", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("Post ↔ Notebook：通过 :::notebook{id} 占位符将Notebook嵌入文章，实现内容与计算的融合。"));
  children.push(bodyP("Idea → Post：用户输入灵感，AI生成草稿后落库为Post。"));
  children.push(bodyP("Notebook → Post：Notebook可导出为Markdown文章，实现计算成果向内容的转化。"));

  // 2.3
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "2.3 最小设计原则", font: FONT_TITLE })],
    })
  );
  const principles = [
    ["单用户自托管", "不做多租户，简化认证与权限模型，减少运维复杂度"],
    ["进程内Jupyter内核", "不依赖外部Jupyter Server，使用jupyter_client直接管理内核生命周期"],
    ["OpenAI兼容协议", "不做SDK全家桶，仅对接OpenAI API兼容的/v1/chat/completions端点"],
    ["SSE单向推送", "不做WebSocket，流式生成和代码执行输出均采用Server-Sent Events"],
    ["nbformat JSON单列", "不做Cell级关系表，Notebook整体以nbformat JSON存储在单个数据列"],
    ["Zustand+useAsync", "不做Redux/TanStack Query，采用轻量状态管理方案，减少样板代码"],
  ];
  children.push(simpleTable(
    ["原则", "理由"],
    principles,
    [2500, 5806]
  ));

  // ---- 3. 用户角色与核心场景 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "3. 用户角色与核心场景", font: FONT_TITLE })],
    })
  );

  // 3.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "3.1 读者（Visitor）", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("浏览已发布文章、执行开放代码、搜索/标签/归档。无需登录，仅拥有读操作权限。"));

  // 3.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "3.2 博主/管理员（Admin）", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("全权限，含AI生成、Notebook编辑、系统设置。唯一的写操作角色，负责内容创建、编辑、发布与管理。"));

  // 3.3
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "3.3 核心场景", font: FONT_TITLE })],
    })
  );
  children.push(subTitle("S1 灵感成文"));
  children.push(bodyP("Idea输入 → 参数选择（文风/篇幅/语言/含代码） → SSE流式生成 → 二次改写 → 保存为文章。用户从灵感关键词出发，AI生成完整草稿后可选择8种改写动作精调，最终保存为正式文章。"));
  children.push(subTitle("S2 在线执行"));
  children.push(bodyP("Code Cell → 内核提交 → 流式输出 → 富媒体渲染。用户在Notebook编辑器中编写代码，后端提交至Jupyter内核执行，结果通过SSE流式返回前端，支持text/image/html/error等多种输出类型。"));
  children.push(subTitle("S3 读者阅读"));
  children.push(bodyP("文章卡片 → 详情+TOC → 内嵌Notebook → 标签/搜索发现。读者在前台浏览文章时，可看到带有目录的文章详情页，其中嵌入的Notebook可直接执行代码。"));
  children.push(subTitle("S4 内容迁移"));
  children.push(bodyP("Markdown/.ipynb导入导出、全站静态导出。支持从现有博客平台迁移内容，也可将全站内容导出为静态站点或zip包。"));

  // ---- 4. 功能需求清单 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "4. 功能需求清单（精简核心集）", font: FONT_TITLE })],
    })
  );

  // FR-1
  children.push(subTitle("FR-1 认证鉴权"));
  children.push(bodyP(priorityText("FR-1.1 管理员用户名+密码登录，bcrypt哈希", "P0")));
  children.push(bodyP(priorityText("FR-1.2 JWT签发（HS256, 12h有效期）", "P0")));
  children.push(bodyP(priorityText("FR-1.3 写操作鉴权，读操作公开", "P0")));
  children.push(bodyP(priorityText("FR-1.4 访客代码执行开关", "P1")));

  // FR-2
  children.push(subTitle("FR-2 文章管理"));
  children.push(bodyP(priorityText("FR-2.1 文章CRUD+状态机(draft→published→archived)", "P0")));
  children.push(bodyP(priorityText("FR-2.2 Markdown编辑+实时预览+自动保存", "P0")));
  children.push(bodyP(priorityText("FR-2.3 文章关联Notebook(:::notebook{id}占位)", "P0")));
  children.push(bodyP(priorityText("FR-2.4 标签多对多+分类一对多", "P0")));
  children.push(bodyP(priorityText("FR-2.5 列表筛选+分页+搜索+批量操作", "P0")));
  children.push(bodyP(priorityText("FR-2.6 导入Markdown/.ipynb，导出Markdown/.ipynb/全站zip", "P1")));

  // FR-3
  children.push(subTitle("FR-3 AI写作"));
  children.push(bodyP(priorityText("FR-3.1 Idea输入+参数(文风/篇幅/语言/含代码)", "P0")));
  children.push(bodyP(priorityText("FR-3.2 SSE流式生成，前端增量渲染", "P0")));
  children.push(bodyP(priorityText("FR-3.3 8种改写动作(润色/扩写/精简/续写/重标题/摘要/标签/翻译)", "P1")));
  children.push(bodyP(priorityText("FR-3.4 生成历史持久化", "P1")));
  children.push(bodyP(priorityText("FR-3.5 Mock模式(无Key可演示)", "P0")));

  // FR-4
  children.push(subTitle("FR-4 在线Jupyter"));
  children.push(bodyP(priorityText("FR-4.1 Notebook CRUD + Cell增删改移", "P0")));
  children.push(bodyP(priorityText("FR-4.2 内核生命周期(按需启动/复用/空闲回收/重启/中断)", "P0")));
  children.push(bodyP(priorityText("FR-4.3 流式代码执行(SSE)", "P0")));
  children.push(bodyP(priorityText("FR-4.4 富媒体输出(stream/execute_result/display_data/error)", "P0")));
  children.push(bodyP(priorityText("FR-4.5 执行超时保护(120s)", "P0")));
  children.push(bodyP(priorityText("FR-4.6 变量快照", "P2")));
  children.push(bodyP(priorityText("FR-4.7 安全模式(可选禁用危险API)", "P1")));

  // FR-5
  children.push(subTitle("FR-5 前台阅读"));
  children.push(bodyP(priorityText("FR-5.1 首页(Hero+卡片流+侧栏)", "P0")));
  children.push(bodyP(priorityText("FR-5.2 文章详情(TOC+代码高亮+Notebook内嵌+阅读进度)", "P0")));
  children.push(bodyP(priorityText("FR-5.3 亮/暗/跟随系统主题", "P0")));
  children.push(bodyP(priorityText("FR-5.4 归档/标签/搜索/关于页", "P1")));
  children.push(bodyP(priorityText("FR-5.5 响应式(桌面/平板/移动)", "P0")));

  // FR-6
  children.push(subTitle("FR-6 后台管理"));
  children.push(bodyP(priorityText("FR-6.1 仪表盘(统计+趋势+最近编辑)", "P1")));
  children.push(bodyP(priorityText("FR-6.2 文章管理+灵感工坊+Notebook工作台+设置", "P0")));

  // FR-7
  children.push(subTitle("FR-7 系统"));
  children.push(bodyP(priorityText("FR-7.1 统一JSON响应+错误码", "P0")));
  children.push(bodyP(priorityText("FR-7.2 健康检查", "P0")));
  children.push(bodyP(priorityText("FR-7.3 Docker一键部署", "P0")));

  // ---- 5. 非功能需求 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "5. 非功能需求", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["类别", "要求"],
    [
      ["性能", "列表P95<200ms; 详情<300ms; 内核冷启动<8s; SSE首字节<2s"],
      ["容量", "1000+文章; 单篇5万字不卡顿"],
      ["可靠性", "内核崩溃自动重启; LLM失败降级; DB写失败不影响读"],
      ["安全性", "密码哈希; JWT鉴权; 内核隔离; 输出限制; 可选危险API拦截; 密钥不落前端"],
      ["可维护性", "前后端分层; 类型标注; 核心服务测试覆盖≥60%"],
      ["可移植性", "Docker一键; 依赖锁定"],
    ],
    [1800, 6506]
  ));

  // ---- 6. 数据模型 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "6. 数据模型（概念层）", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("核心实体关系如下："));
  children.push(...codeBlock([
    "User 1--N Post N--M Tag",
    "            |",
    "            N--1 Category",
    "            |",
    "            N--1 Notebook (content: JSON nbformat)",
    "",
    "User 1--N IdeaRun 0..1--Post",
    "Setting (KV)",
  ]));

  // ---- 7. API概要 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "7. API概要", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["方法", "路径", "说明"],
    [
      ["POST", "/api/auth/login", "管理员登录，返回JWT"],
      ["GET", "/api/posts", "文章列表（支持筛选/分页）"],
      ["GET", "/api/posts/{id}", "文章详情"],
      ["POST", "/api/posts", "创建文章"],
      ["PUT", "/api/posts/{id}", "更新文章"],
      ["DELETE", "/api/posts/{id}", "删除文章"],
      ["POST", "/api/llm/generate", "SSE流式生成"],
      ["POST", "/api/llm/rewrite", "SSE流式改写"],
      ["GET", "/api/notebooks", "Notebook列表"],
      ["GET", "/api/notebooks/{id}", "Notebook详情"],
      ["POST", "/api/notebooks", "创建Notebook"],
      ["PUT", "/api/notebooks/{id}", "更新Notebook"],
      ["POST", "/api/kernels/start", "启动内核"],
      ["POST", "/api/kernels/{id}/execute", "SSE流式执行代码"],
      ["POST", "/api/kernels/{id}/interrupt", "中断执行"],
      ["GET", "/api/tags", "标签列表"],
      ["GET", "/api/categories", "分类列表"],
      ["GET", "/api/settings", "系统设置"],
      ["PUT", "/api/settings", "更新设置"],
      ["GET", "/api/health", "健康检查"],
    ],
    [1200, 2800, 4306]
  ));

  // ---- 8. 验收标准 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "8. 验收标准", font: FONT_TITLE })],
    })
  );
  const acceptanceCriteria = [
    ["AC-1", "登录成功返回JWT，未授权写操作返回401"],
    ["AC-2", "文章状态机正确转换，已发布文章在前台可见"],
    ["AC-3", "Markdown编辑器实时预览与保存正常工作"],
    ["AC-4", "AI生成SSE流式返回，前端增量渲染无闪屏"],
    ["AC-5", "Mock模式在无LLM Key时可正常演示"],
    ["AC-6", "Notebook Cell执行返回正确结果，富媒体渲染正常"],
    ["AC-7", "内核空闲回收、崩溃重启、超时中断均正常工作"],
    ["AC-8", "文章内嵌Notebook正确渲染，代码可执行"],
    ["AC-9", "亮/暗主题切换正常，响应式布局在三端可用"],
    ["AC-10", "Docker一键部署成功，所有服务正常启动"],
    ["AC-11", "导入Markdown/.ipynb正确解析，导出格式正确"],
    ["AC-12", "8种改写动作均返回有效结果"],
    ["AC-13", "健康检查端点返回正确状态"],
    ["AC-14", "列表P95<200ms，详情<300ms"],
  ];
  children.push(simpleTable(
    ["编号", "验收条件"],
    acceptanceCriteria,
    [1200, 7106]
  ));

  // ---- 9. 里程碑 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "9. 里程碑", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["里程碑", "范围", "目标"],
    [
      ["M1", "认证+文章CRUD+基础前台", "可发布文章并在前台浏览"],
      ["M2", "Markdown编辑+预览+自动保存", "编辑体验达标"],
      ["M3", "AI生成(SSE)+Mock模式", "灵感成文闭环可用"],
      ["M4", "Notebook+内核执行", "在线执行闭环可用"],
      ["M5", "文章嵌入Notebook+前台详情页", "三域融合达标"],
      ["M6", "主题+响应式+搜索/标签/归档", "前台体验完整"],
      ["M7", "改写+导入导出+仪表盘", "功能完备"],
      ["M8", "Docker部署+测试+文档", "生产可发布"],
    ],
    [1500, 3300, 3506]
  ));

  // ================================================================
  // 第二部分：系统设计文档（SDD）
  // ================================================================
  children.push(new Paragraph({ children: [new PageBreak()] }));
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_1,
      children: [new TextRun({ text: "第二部分：系统设计文档（SDD）", font: FONT_TITLE })],
    })
  );

  // ---- 10. 架构总览 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "10. 架构总览", font: FONT_TITLE })],
    })
  );

  // 10.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "10.1 分层架构图", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("系统采用三层架构："));
  children.push(...codeBlock([
    "+---------------------------------------------------+",
    "|              Browser SPA (React 18)               |",
    "|  +-----------+ +-----------+ +-----------------+  |",
    "|  | PostView  | | Notebook  | | Idea Workshop   |  |",
    "|  | Markdown  | | Editor    | | (SSE Consumer)  |  |",
    "|  +-----------+ +-----------+ +-----------------+  |",
    "+-----------------------|---------------------------+",
    "                        | HTTP/SSE",
    "+-----------------------|---------------------------+",
    "|              FastAPI (Python 3.11+)              |",
    "|  +----------+ +----------+ +------------------+  |",
    "|  | Post Svc | | Notebook | | LLM Svc          |  |",
    "|  | Tag Svc  | | Kernel   | | (OpenAI Compat)  |  |",
    "|  | Auth Svc | | Pool Mgr | | Mock Mode        |  |",
    "|  +----------+ +----------+ +------------------+  |",
    "+-------|---------------|---------------|----------+",
    "        |               |               |",
    "+-------|---+   +-------|---+   +-------|----------+",
    "| SQLite/PG |   | Jupyter   |   | LLM Provider    |",
    "| (ORM)     |   | Kernel    |   | (OpenAI/DeepSeek)|",
    "+-----------+   | Pool      |   +------------------+",
    "                 +----------+",
  ]));

  // 10.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "10.2 7大关键设计决策及理由", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["序号", "决策", "理由"],
    [
      ["1", "内核直管（jupyter_client）", "避免外部Jupyter Server的部署复杂度和网络开销，进程内管理更可控"],
      ["2", "OpenAI兼容协议", "覆盖最大兼容性（OpenAI/DeepSeek/本地模型等），最小接入成本"],
      ["3", "SSE而非WebSocket", "流式场景本质单向，SSE平台兼容性更好、实现更简单"],
      ["4", "SQLite主库", "单用户自托管场景不需要PG的并发能力，零运维成本"],
      ["5", "Zustand而非Redux", "轻量、API简洁、无样板代码，适合中小型应用"],
      ["6", "textarea+CodeMirror按需加载", "纯文本编辑用textarea轻量化，代码编辑才加载CodeMirror，减小包体积"],
      ["7", "nbformat JSON单列存储", "Notebook整体存储避免Cell级关系表的复杂度，与nbformat原生兼容"],
    ],
    [800, 2500, 5006]
  ));

  // ---- 11. 技术选型 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "11. 技术选型", font: FONT_TITLE })],
    })
  );

  // 11.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "11.1 后端", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["组件", "技术", "版本", "用途"],
    [
      ["Web框架", "FastAPI", "0.110+", "异步高性能，自动OpenAPI文档"],
      ["ORM", "SQLAlchemy", "2.0+", "声明式模型，异步支持"],
      ["数据校验", "Pydantic", "v2", "请求/响应模型校验"],
      ["HTTP客户端", "httpx", "最新", "异步调用LLM API"],
      ["Jupyter客户端", "jupyter_client", "最新", "进程内内核管理"],
      ["数据库", "SQLite/PostgreSQL", "-", "开发用SQLite，生产可切PG"],
    ],
    [1500, 2000, 1000, 3806]
  ));

  // 11.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "11.2 前端", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["组件", "技术", "版本", "用途"],
    [
      ["UI框架", "React", "18", "组件化开发"],
      ["类型系统", "TypeScript", "5.x", "类型安全"],
      ["构建工具", "Vite", "5", "极速HMR与构建"],
      ["样式", "TailwindCSS", "3", "原子化CSS，暗主题支持"],
      ["状态管理", "Zustand", "4", "轻量状态管理"],
    ],
    [1500, 2000, 1000, 3806]
  ));

  // 11.3
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "11.3 部署", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("Docker + docker-compose，一键启动前后端+Nginx反向代理。"));

  // ---- 12. 数据模型设计 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "12. 数据模型设计", font: FONT_TITLE })],
    })
  );

  // 12.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "12.1 ER关系", font: FONT_TITLE })],
    })
  );
  children.push(...codeBlock([
    "User 1--N Post      Post N--M Tag",
    "User 1--N IdeaRun   Post N--1 Category",
    "Post 1--N Notebook  IdeaRun 0..1--Post",
    "Setting (KV表)",
  ]));

  // 12.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "12.2 表结构", font: FONT_TITLE })],
    })
  );
  children.push(subTitle("User表"));
  children.push(simpleTable(
    ["字段", "类型", "约束", "说明"],
    [
      ["id", "Integer", "PK, AUTO", "主键"],
      ["username", "String(50)", "UNIQUE, NOT NULL", "用户名"],
      ["password_hash", "String(128)", "NOT NULL", "bcrypt哈希"],
      ["created_at", "DateTime", "NOT NULL", "创建时间"],
    ],
    [2000, 1800, 2200, 2306]
  ));

  children.push(subTitle("Post表"));
  children.push(simpleTable(
    ["字段", "类型", "约束", "说明"],
    [
      ["id", "Integer", "PK, AUTO", "主键"],
      ["title", "String(200)", "NOT NULL", "标题"],
      ["content", "Text", "NOT NULL", "Markdown正文"],
      ["summary", "String(500)", "-", "摘要"],
      ["status", "Enum", "NOT NULL", "draft/published/archived"],
      ["author_id", "Integer", "FK->User", "作者"],
      ["category_id", "Integer", "FK->Category", "分类"],
      ["notebook_id", "Integer", "FK->Notebook, NULL", "关联Notebook"],
      ["created_at", "DateTime", "NOT NULL", "创建时间"],
      ["updated_at", "DateTime", "NOT NULL", "更新时间"],
      ["published_at", "DateTime", "NULL", "发布时间"],
    ],
    [2000, 1800, 2200, 2306]
  ));

  children.push(subTitle("Notebook表"));
  children.push(simpleTable(
    ["字段", "类型", "约束", "说明"],
    [
      ["id", "Integer", "PK, AUTO", "主键"],
      ["name", "String(200)", "NOT NULL", "Notebook名称"],
      ["content", "JSON", "NOT NULL", "nbformat 4.5 JSON"],
      ["post_id", "Integer", "FK->Post, NULL", "关联文章"],
      ["created_at", "DateTime", "NOT NULL", "创建时间"],
      ["updated_at", "DateTime", "NOT NULL", "更新时间"],
    ],
    [2000, 1800, 2200, 2306]
  ));

  children.push(subTitle("IdeaRun表"));
  children.push(simpleTable(
    ["字段", "类型", "约束", "说明"],
    [
      ["id", "Integer", "PK, AUTO", "主键"],
      ["idea", "Text", "NOT NULL", "灵感输入"],
      ["params", "JSON", "-", "生成参数"],
      ["result", "Text", "-", "生成结果"],
      ["post_id", "Integer", "FK->Post, NULL", "生成的文章"],
      ["user_id", "Integer", "FK->User", "发起用户"],
      ["created_at", "DateTime", "NOT NULL", "创建时间"],
    ],
    [2000, 1800, 2200, 2306]
  ));

  // 12.3
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "12.3 Notebook JSON结构（nbformat 4.5）", font: FONT_TITLE })],
    })
  );
  children.push(...codeBlock([
    '{',
    '  "nbformat": 4,',
    '  "nbformat_minor": 5,',
    '  "metadata": { "kernelspec": { "display_name": "Python 3", "language": "python" } },',
    '  "cells": [',
    '    {',
    '      "cell_type": "code",',
    '      "source": ["print(\'hello\')"],',
    '      "outputs": [{ "output_type": "stream", "text": ["hello\\n"] }],',
    '      "execution_count": 1',
    '    }',
    '  ]',
    '}',
  ]));

  // ---- 13. API设计 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "13. API设计", font: FONT_TITLE })],
    })
  );

  // 13.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "13.1 统一响应格式 + 错误码分段", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("成功响应："));
  children.push(...codeBlock([
    '{ "code": 0, "data": { ... }, "message": "ok" }',
  ]));
  children.push(bodyP("错误响应："));
  children.push(...codeBlock([
    '{ "code": 40100, "data": null, "message": "Unauthorized" }',
  ]));
  children.push(bodyP("错误码分段：40000-40999客户端错误，41000-41999认证错误，42000-42999业务错误，50000-50999服务端错误。"));

  // 13.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "13.2 认证端点", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["方法", "路径", "说明"],
    [
      ["POST", "/api/auth/login", "登录，返回JWT"],
      ["POST", "/api/auth/refresh", "刷新Token"],
      ["GET", "/api/auth/me", "获取当前用户信息"],
    ],
    [1200, 2800, 4306]
  ));

  // 13.3
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "13.3 文章端点", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["方法", "路径", "说明"],
    [
      ["GET", "/api/posts", "列表（status/tag/category/page/size筛选）"],
      ["GET", "/api/posts/{id}", "详情"],
      ["POST", "/api/posts", "创建"],
      ["PUT", "/api/posts/{id}", "更新"],
      ["DELETE", "/api/posts/{id}", "删除"],
      ["POST", "/api/posts/import", "导入（Markdown/.ipynb）"],
      ["GET", "/api/posts/{id}/export", "导出（format参数）"],
    ],
    [1200, 2800, 4306]
  ));

  // 13.4
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "13.4 LLM生成端点(SSE)", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["方法", "路径", "说明"],
    [
      ["POST", "/api/llm/generate", "SSE流式生成（Idea+参数）"],
      ["POST", "/api/llm/rewrite", "SSE流式改写（内容+动作类型）"],
      ["GET", "/api/llm/history", "生成历史"],
    ],
    [1200, 2800, 4306]
  ));

  // 13.5
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "13.5 Notebook与内核端点", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["方法", "路径", "说明"],
    [
      ["GET", "/api/notebooks", "Notebook列表"],
      ["GET", "/api/notebooks/{id}", "Notebook详情"],
      ["POST", "/api/notebooks", "创建Notebook"],
      ["PUT", "/api/notebooks/{id}", "更新Notebook"],
      ["DELETE", "/api/notebooks/{id}", "删除Notebook"],
      ["POST", "/api/kernels/start", "启动内核"],
      ["GET", "/api/kernels/{id}/status", "内核状态"],
      ["POST", "/api/kernels/{id}/execute", "SSE执行代码"],
      ["POST", "/api/kernels/{id}/interrupt", "中断执行"],
      ["POST", "/api/kernels/{id}/restart", "重启内核"],
    ],
    [1200, 2800, 4306]
  ));

  // 13.6
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "13.6 其他端点", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["方法", "路径", "说明"],
    [
      ["GET", "/api/tags", "标签列表"],
      ["POST", "/api/tags", "创建标签"],
      ["GET", "/api/categories", "分类列表"],
      ["POST", "/api/categories", "创建分类"],
      ["GET", "/api/settings", "获取设置"],
      ["PUT", "/api/settings", "更新设置"],
      ["GET", "/api/health", "健康检查"],
      ["GET", "/api/stats", "统计数据"],
    ],
    [1200, 2800, 4306]
  ));

  // ---- 14. 关键流程设计 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "14. 关键流程设计", font: FONT_TITLE })],
    })
  );

  // 14.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "14.1 LLM流式生成时序图", font: FONT_TITLE })],
    })
  );
  children.push(...codeBlock([
    "Frontend              FastAPI              LLM/Mock",
    "   |                     |                    |",
    "   |--POST /llm/generate-->|                  |",
    "   |  (idea, params)     |                    |",
    "   |                     |--stream request-->|",
    "   |                     |  (prompt+stream)  |",
    "   |<--SSE: chunk 1------|<-token 1----------|",
    "   |<--SSE: chunk 2------|<-token 2----------|",
    "   |  ...                |  ...               |",
    "   |<--SSE: [DONE]-------|<-[DONE]-----------|",
    "   |                     |                    |",
    "   |  (save to IdeaRun)  |                    |",
  ]));

  // 14.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "14.2 Jupyter内核管理", font: FONT_TITLE })],
    })
  );
  children.push(subTitle("KernelPool架构"));
  children.push(bodyP("KernelPool维护一个内核实例池，按需启动、复用、空闲回收（默认30min）、崩溃自动重启。每个Notebook最多关联1个活跃内核。"));
  children.push(subTitle("执行流程"));
  children.push(...codeBlock([
    "1. 客户端发送代码到 /kernels/{id}/execute",
    "2. 后端将代码提交至内核 execute()",
    "3. 通过 on_iopub 回调流式获取输出",
    "4. 将输出通过SSE推送到前端",
    "5. 执行完成或超时后发送[DONE]",
  ]));
  children.push(subTitle("超时/中断机制"));
  children.push(bodyP("执行超时120s，超时后自动中断内核并返回超时错误。用户可手动点击中断按钮，触发内核interrupt()。"));
  children.push(subTitle("安全策略"));
  children.push(bodyP("可选开启安全模式，禁止执行os.system/subprocess/eval等危险API。访客执行代码需管理员开启访客执行开关。"));

  // 14.3
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "14.3 文章与Notebook融合", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("文章中使用 :::notebook{id} 占位符嵌入Notebook。前台渲染时＊Markdown解析器识别占位符并替换为NotebookView组件。NotebookView内可直接执行代码、查看输出结果。"));

  // 14.4
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "14.4 前台渲染流程", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("PostPage → 解析Markdown内容 → 识别:::notebook{}占位符 → 替换为NotebookView组件 → 最终渲染=MarkdownView+NotebookView。两种视图组件共存于同一页面，无缝融合。"));

  // ---- 15. 前端设计 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "15. 前端设计", font: FONT_TITLE })],
    })
  );

  // 15.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "15.1 路由表", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["路径", "组件", "权限"],
    [
      ["/", "HomePage", "公开"],
      ["/posts/:slug", "PostDetailPage", "公开"],
      ["/tags", "TagsPage", "公开"],
      ["/archives", "ArchivesPage", "公开"],
      ["/search", "SearchPage", "公开"],
      ["/about", "AboutPage", "公开"],
      ["/admin", "DashboardPage", "管理员"],
      ["/admin/posts", "PostManagePage", "管理员"],
      ["/admin/posts/new", "PostEditPage", "管理员"],
      ["/admin/posts/:id/edit", "PostEditPage", "管理员"],
      ["/admin/idea", "IdeaWorkshopPage", "管理员"],
      ["/admin/notebooks", "NotebookListPage", "管理员"],
      ["/admin/notebooks/:id", "NotebookEditPage", "管理员"],
      ["/admin/settings", "SettingsPage", "管理员"],
      ["/login", "LoginPage", "公开"],
    ],
    [2800, 2500, 3006]
  ));

  // 15.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "15.2 视觉规范", font: FONT_TITLE })],
    })
  );
  children.push(subTitle("色板"));
  children.push(simpleTable(
    ["用途", "亮色", "暗色"],
    [
      ["主色", "#2E75B6", "#5BA3D9"],
      ["背景", "#FFFFFF", "#1A1B1E"],
      ["文字", "#1F2937", "#E5E7EB"],
      ["代码块背景", "#F3F4F6", "#2D2D2D"],
      ["边框", "#E5E7EB", "#374151"],
      ["强调/链接", "#2563EB", "#60A5FA"],
    ],
    [2000, 2500, 3806]
  ));
  children.push(subTitle("字体"));
  children.push(bodyP("标题：微软雅黑，正文：宋体 12pt，代码：Courier New 10pt。行距1.5倍。"));
  children.push(subTitle("布局"));
  children.push(bodyP("前台最大宽度1200px居中，侧栏300px，文章详情正文800px。后台固定左侧栏+右内容区。"));

  // 15.3
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "15.3 状态管理", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("采用Zustand 4作为全局状态管理，主要store包括："));
  children.push(simpleTable(
    ["Store", "职责"],
    [
      ["authStore", "用户登录状态、JWT、登出"],
      ["postStore", "文章列表/当前文章/筛选条件"],
      ["notebookStore", "Notebook列表/当前Notebook/内核状态"],
      ["themeStore", "主题模式(light/dark/system)"],
      ["llmStore", "AI生成状态/流式数据/参数"],
    ],
    [2500, 5806]
  ));

  // ---- 16. 安全设计 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "16. 安全设计", font: FONT_TITLE })],
    })
  );
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "16.1 威胁模型与对策表", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["威胁", "风险级别", "对策"],
    [
      ["密码泄露", "高", "bcrypt哈希，不明文存储"],
      ["JWT伪造/窃取", "高", "HS256+12h过期，密钥环境变量"],
      ["内核代码注入", "高", "可选危险API拦截，访客执行开关"],
      ["LLM API Key泄露", "高", "Key仅存后端环境变量，不落前端"],
      ["XSS", "中", "Markdown渲染内容消毒，禁止v-html"],
      ["CSRF", "中", "JWT在Header中传输，非 Cookie，天然免皇"],
      ["内核资源耗尽", "中", "执行超时120s，空闲回收，最大内核数限制"],
      ["SQL注入", "低", "SQLAlchemy ORM参数化查询"],
    ],
    [2000, 1500, 4806]
  ));

  // ---- 17. 测试策略 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "17. 测试策略", font: FONT_TITLE })],
    })
  );

  // 17.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "17.1 后端pytest", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("使用pytest + httpx异步测试客户端。核心服务测试覆盖率≥60%。主要测试范围："));
  children.push(bodyP("- 认证流程：登录/JWT签发/刷新/鉴权"));
  children.push(bodyP("- 文章CRUD：创建/读取/更新/删除/状态转换"));
  children.push(bodyP("- Notebook管理：CRUD/Cell操作"));
  children.push(bodyP("- 内核生命周期：启动/执行/中断/重启/回收"));
  children.push(bodyP("- LLM服务：Mock模式测试、SSE流式测试"));

  // 17.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "17.2 前端Playwright", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("使用Playwright进行E2E测试。主要场景：登录流程、文章编辑保存、AI生成流程、Notebook执行流程、主题切换。"));

  // 17.3
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "17.3 HTTP冒烟测试", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("使用curl/httpie对所有API端点进行冒烟测试，确保端点可达、响应格式正确、错误码匹配。"));

  // ---- 18. 部署与运行 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "18. 部署与运行", font: FONT_TITLE })],
    })
  );

  // 18.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "18.1 环境变量", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["变量", "说明", "默认值"],
    [
      ["DATABASE_URL", "数据库连接串", "sqlite:///./data.db"],
      ["LLM_API_BASE", "LLM API基址URL", "https://api.openai.com/v1"],
      ["LLM_API_KEY", "LLM API密钥", "-"],
      ["LLM_MODEL", "模型名称", "gpt-3.5-turbo"],
      ["JWT_SECRET", "JWT签名密钥", "-"],
      ["JWT_EXPIRES_HOURS", "JWT有效期(小时)", "12"],
      ["ALLOW_VISITOR_EXEC", "访客代码执行开关", "false"],
      ["KERNEL_IDLE_TIMEOUT", "内核空闲回收时间(秒)", "1800"],
      ["KERNEL_EXEC_TIMEOUT", "执行超时(秒)", "120"],
    ],
    [2500, 3500, 2306]
  ));

  // 18.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "18.2 启动方式", font: FONT_TITLE })],
    })
  );
  children.push(subTitle("开发模式"));
  children.push(...codeBlock([
    "# 后端",
    "uvicorn app.main:app --reload --port 8000",
    "# 前端",
    "npm run dev  # Vite dev server on :5173",
  ]));
  children.push(subTitle("生产模式"));
  children.push(...codeBlock([
    "# 后端",
    "uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2",
    "# 前端",
    "npm run build  # 构建到dist/",
    "# Nginx反向代理前端静态资源+后端API",
  ]));
  children.push(subTitle("Docker模式"));
  children.push(...codeBlock([
    "docker-compose up -d",
    "# 包含：",
    "#   - backend (FastAPI)",
    "#   - frontend (Nginx + 构建产物)",
    "#   - db (PostgreSQL, 可选)",
  ]));

  // ================================================================
  // 第三部分：差距评估与待办
  // ================================================================
  children.push(new Paragraph({ children: [new PageBreak()] }));
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_1,
      children: [new TextRun({ text: "第三部分：差距评估与待办", font: FONT_TITLE })],
    })
  );

  // ---- 19. 差距评估 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "19. 差距评估", font: FONT_TITLE })],
    })
  );

  // 19.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "19.1 六维度打分", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["维度", "得分(1-10)", "说明"],
    [
      ["安全", "4", "密码哈希已有，但CORS/限流/安全头缺失"],
      ["数据", "5", "SQLite可用但无迁移工具、无备份策略"],
      ["可观测", "2", "无日志、无指标、无告警"],
      ["容器", "5", "Dockerfile存在但未优化、无健康检查"],
      ["前端", "6", "功能基本完备，但无测试、无性能优化"],
      ["运维", "3", "无CI/CD、无自动化部署、无文档"],
    ],
    [1500, 1500, 5306]
  ));

  // 19.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "19.2 对标飞书安全红线", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["红线项", "当前状态", "差距"],
    [
      ["CORS配置", "未配置", "需添加白名单+CORS中间件"],
      ["请求限流", "未配置", "需添加slowapi限流中间件"],
      ["安全响应头", "未配置", "需添加Helmet等安全头中间件"],
      ["密钥管理", "环境变量明文", "已满足，但需文档化"],
      ["输入校验", "Pydantic已有", "已满足"],
    ],
    [2000, 2500, 3806]
  ));

  // 19.3
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "19.3 对标云雀部署规范", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["规范项", "当前状态", "差距"],
    [
      ["Docker镜像优化", "未优化", "需multi-stage构建+最小基础镜像"],
      ["健康检查端点", "已有但不完善", "需补充组件状态检查"],
      ["环境变量文档", "部分缺失", "需完善.env.example"],
      ["优雅关闭", "未实现", "需graceful shutdown处理"],
    ],
    [2000, 2500, 3806]
  ));

  // 19.4
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "19.4 对标阿里云可观测性", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["规范项", "当前状态", "差距"],
    [
      ["结构化日志", "无", "需接入structlog/json日志"],
      ["指标采集", "无", "需接入Prometheus metrics"],
      ["告警规则", "无", "需接入AlertManager"],
      ["链路追踪", "无", "需添加request_id中间件"],
    ],
    [2000, 2500, 3806]
  ));

  // 19.5
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "19.5 最小修复路径", font: FONT_TITLE })],
    })
  );
  children.push(bodyP("优先修复安全基线（P0），其次生产可用性（P1），再补充可观测性（P2）。前端质量和体验打磨放在后续迭代中完成。"));

  // ---- 20. 待办清单 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "20. 待办清单", font: FONT_TITLE })],
    })
  );

  // 20.1
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "20.1 P0安全基线（4项）", font: FONT_TITLE, color: COLOR_P0 })],
    })
  );
  children.push(simpleTable(
    ["序号", "待办项", "工时估算"],
    [
      ["1", "添加CORS白名单中间件", "2h"],
      ["2", "添加slowapi请求限流", "2h"],
      ["3", "添加安全响应头中间件", "2h"],
      ["4", "内核危险API拦截实现", "4h"],
    ],
    [800, 5500, 2006]
  ));

  // 20.2
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "20.2 P1生产可用性（6项）", font: FONT_TITLE, color: COLOR_P1 })],
    })
  );
  children.push(simpleTable(
    ["序号", "待办项", "工时估算"],
    [
      ["1", "Docker multi-stage构建优化", "4h"],
      ["2", "健康检查端点补充组件状态", "2h"],
      ["3", "环境变量文档完善(.env.example)", "2h"],
      ["4", "优雅关闭(graceful shutdown)", "3h"],
      ["5", "数据库迁移工具实现", "4h"],
      ["6", "日志结构化(structlog+JSON)", "4h"],
    ],
    [800, 5500, 2006]
  ));

  // 20.3
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "20.3 P2可观测性（3项）", font: FONT_TITLE, color: COLOR_P2 })],
    })
  );
  children.push(simpleTable(
    ["序号", "待办项", "工时估算"],
    [
      ["1", "Prometheus指标接入", "6h"],
      ["2", "链路追踪(request_id中间件)", "3h"],
      ["3", "告警规则配置", "4h"],
    ],
    [800, 5500, 2006]
  ));

  // 20.4
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "20.4 P3前端质量（5项）", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["序号", "待办项", "工时估算"],
    [
      ["1", "Playwright E2E测试用例编写", "8h"],
      ["2", "性能优化(懒加载/代码分割/图片压缩)", "6h"],
      ["3", "无障碍可访问性审查", "4h"],
      ["4", "错误边界处理统一", "4h"],
      ["5", "响应式布局细节打磨", "6h"],
    ],
    [800, 5500, 2006]
  ));

  // 20.5
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "20.5 P4体验打磨（5项）", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["序号", "待办项", "工时估算"],
    [
      ["1", "编辑器快捷键体系", "4h"],
      ["2", "文章自动保存提示优化", "2h"],
      ["3", "Notebook拖拽排序", "3h"],
      ["4", "搜索结果高亮", "2h"],
      ["5", "深色模式视觉细节调优", "4h"],
    ],
    [800, 5500, 2006]
  ));

  // 20.6
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_3,
      children: [new TextRun({ text: "20.6 工时估算汇总", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["优先级", "项数", "总工时"],
    [
      ["P0", "4", "10h"],
      ["P1", "6", "19h"],
      ["P2", "3", "13h"],
      ["P3", "5", "28h"],
      ["P4", "5", "15h"],
      ["合计", "23", "85h≈11个工作日"],
    ],
    [2000, 2000, 4306]
  ));

  // ---- 21. 风险与对策 ----
  children.push(
    new Paragraph({
      heading: HeadingLevel.HEADING_2,
      children: [new TextRun({ text: "21. 风险与对策", font: FONT_TITLE })],
    })
  );
  children.push(simpleTable(
    ["风险", "概率", "影响", "对策"],
    [
      ["LLM API不稳定/超时", "高", "高", "Mock模式降级+重试+超时提示"],
      ["内核崩溃影响服务", "中", "高", "自动重启+状态监控+异步执行"],
      ["SQLite性能瓶颈", "低", "中", "可平滑迁移至PG，读操作不受影响"],
      ["前端包体积过大", "中", "中", "按需加载CodeMirror+代码分割+懒加载"],
      ["密钥泄露", "低", "高", "环境变量管理+不落前端+定期审计"],
      ["单用户单点故障", "低", "中", "Docker重启策略+数据备份+健康检查"],
    ],
    [2000, 1000, 1000, 4306]
  ));

  return {
    properties: {
      page: {
        size: { width: PAGE_WIDTH, height: PAGE_HEIGHT },
        margin: { top: MARGIN_TOP, bottom: MARGIN_BOTTOM, left: MARGIN_LEFT, right: MARGIN_RIGHT },
      },
    },
    headers: {
      default: new Header({
        children: [new Paragraph({
          alignment: AlignmentType.RIGHT,
          border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: "CCCCCC", space: 4 } },
          children: [new TextRun({ text: "LLM Notebook — 产品需求文档 & 系统设计文档", font: FONT_BODY, size: 18, color: "999999" })],
        })],
      }),
    },
    footers: {
      default: new Footer({
        children: [new Paragraph({
          alignment: AlignmentType.CENTER,
          children: [
            new TextRun({ text: "第 ", font: FONT_BODY, size: 18, color: "999999" }),
            new TextRun({ children: [PageNumber.CURRENT], font: FONT_BODY, size: 18, color: "999999" }),
            new TextRun({ text: " 页", font: FONT_BODY, size: 18, color: "999999" }),
          ],
        })],
      }),
    },
    children,
  };
}

// ==================== 主函数 ====================
async function main() {
  const doc = new Document({
    styles: {
      default: {
        document: {
          run: { font: FONT_BODY, size: 24 },
        },
      },
      paragraphStyles: [
        {
          id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
          run: { size: 36, bold: true, font: FONT_TITLE, color: "1F2937" },
          paragraph: { spacing: { before: 360, after: 200, line: 360 }, outlineLevel: 0 },
        },
        {
          id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
          run: { size: 30, bold: true, font: FONT_TITLE, color: "2E75B6" },
          paragraph: { spacing: { before: 280, after: 160, line: 360 }, outlineLevel: 1 },
        },
        {
          id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
          run: { size: 26, bold: true, font: FONT_TITLE, color: "374151" },
          paragraph: { spacing: { before: 200, after: 120, line: 360 }, outlineLevel: 2 },
        },
      ],
    },
    numbering: {
      config: [
        {
          reference: "bullets",
          levels: [{
            level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
            style: { paragraph: { indent: { left: 720, hanging: 360 } } },
          }],
        },
      ],
    },
    sections: [createCoverSection(), createContentSection()],
  });

  const buffer = await Packer.toBuffer(doc);
  const outPath = path.join(__dirname, "project-document.docx");
  fs.writeFileSync(outPath, buffer);
  console.log("Document generated: " + outPath);
  console.log("Size: " + (buffer.length / 1024).toFixed(1) + " KB");
}

main().catch(err => {
  console.error("Error:", err);
  process.exit(1);
});
