# OpenOCRBench 零发帖被动增长与 AdSense 上线清单

> 面向「一次性部署、长期吃搜索长尾流量与联盟/AdSense 被动收益」的极简上线检查表——**无需任何社媒发帖运营，也无需再次占用 GPU**。

---

## 1. 绑定自定义域名与 `SITE_URL`

Cloudflare Pages 默认提供 `*.pages.dev` 域名，但 **Google AdSense 审核与长期 SEO 权重强烈建议绑定独立域名**（如 `https://openocrbench.com`）。

- [ ] 在 Cloudflare Pages 项目设置 → **Custom domains** 中绑定主域名（并开启强制 HTTPS）。
- [ ] 在 Cloudflare Pages → **Settings → Environment variables**（Production）添加：
  ```env
  SITE_URL=https://openocrbench.com
  ```
- [ ] 若本地手动构建部署，PowerShell 执行：
  ```powershell
  $env:SITE_URL="https://openocrbench.com"
  npm run build
  node pipeline/verify_dist.mjs
  ```
- [ ] 确认重新构建后以下全站元数据已自动同步为新域名：
  - `canonical` 与 `hreflang`（`en` / `zh-CN` / `x-default`）
  - `og:image` 与 `twitter:image`（`https://<你的域名>/og-card.png`）
  - `dist/robots.txt` 与 `dist/sitemap-index.xml`

---

## 2. 单文件替换联盟链接与联系邮箱

全站所有云算力与商业 API 推荐卡片（`AffiliateCtaBox.astro` 与 `CostCalculator.astro`）已统一收敛至单一配置文件：

- [ ] 编辑 [`data/affiliates.json`](./data/affiliates.json)，将占位链接替换为你的真实联盟追踪 URL：
  - `vastai.url`：Vast.ai 推荐链接（约 3% 长期返佣）
  - `runpod.url`：RunPod 联盟 / PartnerStack 链接
  - `mistral.url`：Mistral Console 参考链接（如有合作追踪参数可替换）
  - `llamacloud.url`：LlamaCloud 参考链接（如有合作追踪参数可替换）
- [ ] 确认联系邮箱：目前全站页脚、`/about`、`/privacy` 统一显示 `hello@openocrbench.com`。
  - [ ] 若使用独立域名，建议在 Cloudflare Email Routing 免费配置 `hello@你的域名` 转发至个人邮箱；
  - [ ] 若更换为其他邮箱，全局搜索替换 `hello@openocrbench.com`（涉及 `src/layouts/BaseLayout.astro`、`src/views/AboutView.astro`、`src/views/PrivacyView.astro`）。

---

## 3. 接入零 Cookie 统计（Cloudflare Web Analytics）

无需 Cookie 横幅即可统计自然搜索流量与 Core Web Vitals：

- [ ] 打开 Cloudflare Dashboard → **Analytics & Logs → Web Analytics** → 添加站点，复制生成的 Beacon Token。
- [ ] 在 Cloudflare Pages 环境变量中添加：
  ```env
  PUBLIC_CF_ANALYTICS_TOKEN=你的_32位_token
  ```
- [ ] 重新构建后，`BaseLayout.astro` 会自动在 `<head>` 注入 `<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=...>`；未设置该变量时不会输出任何统计脚本。

---

## 4. 搜索引擎被动收录（只做一次）

不发帖也能让 `docling vs mineru`、`glm-ocr benchmark`、`zero upload pdf to markdown`、`pdf pii redactor` 等高意向长尾词自动起量：

- [ ] **Google Search Console (GSC)**：
  - 通过 Cloudflare DNS TXT 验证域名资源（Domain Property）。
  - 在 **Sitemaps** 提交：`https://<你的域名>/sitemap-index.xml`。
  - 使用 **URL Inspection** 手动请求索引核心入口页：`/`、`/zh/`、`/tool`、`/zh/tool`、`/compare`。
- [ ] **Bing Webmaster Tools**（同时覆盖 Bing、DuckDuckGo、Copilot 与 ChatGPT 搜索源）：
  - 直接从 GSC 一键导入站点，并确认已提交 `sitemap-index.xml`。

---

## 5. Google AdSense 审核与合规自查

本站已预置 AdSense 必备的核心合规基础设施：

- [x] **双语合规页面**：`/about`、`/zh/about`、`/privacy`、`/zh/privacy` 均已生成并挂载至全站页脚。
- [x] **原创高价值内容**：6 款开源引擎真实 NVIDIA L4 实测数据、4 份 MIT 基准 PDF 预览与原始 Markdown 对比、纯前端本地 `/tool` 工具（零薄页、零采集搬运）。
- [x] **外链规范**：全部联盟链接已标注 `rel="noopener noreferrer sponsored"`。
- [ ] **上线后待操作**：
  - [ ] 等待主域名被 Google 正常收录（通常 1~2 周、索引 15+ 页面后通过率更高）。
  - [ ] 在 Google AdSense 后台提交自定义域名。
  - [ ] 按 AdSense 提示将验证代码加入 `src/layouts/BaseLayout.astro` 的 `<head>`，并将 `google.com, pub-XXXXXXXXXXXXXXXX, DIRECT, f08c47fec0942fa0` 写入 `public/ads.txt` 后重新构建部署。
  - [ ] 建议关闭会破坏 `/tool` 交互体验的激进插屏/锚点广告，仅保留文章区或榜单下方温和展示位。

---

## 6. 可选低维护自然外链（无需社媒发帖）

- [ ] 若将评测脚本或 4 份 MIT 合成测试 PDF 开源至 GitHub 仓库，只需在仓库的 **About → Website** 字段与 `README.md` 顶部放入本站链接即可获得高质量自然技术反链与持续被动引流。
- [ ] 后续仅需在开源 OCR 圈出现大版本迭代时按需更新 `data/benchmarks.json` 与 `data/outputs.json` 并重新构建即可，日常零维护。
