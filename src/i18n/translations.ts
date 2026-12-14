export type Locale = 'en' | 'zh';

export const translations = {
  en: {
    siteName: 'OpenOCRBench',
    siteTagline: 'Verified NVIDIA L4 GPU Benchmarks for Open-Source Document AI & OCR',
    navLeaderboard: 'Leaderboard',
    navDiffLab: 'PDF Diff Lab',
    navTool: 'Zero-Upload Tool',
    navCompare: 'Compare',
    navMethodology: 'Methodology',
    navAbout: 'About',
    navPrivacy: 'Privacy Policy',
    badgeLocal: '100% Local',
    heroEyebrow: 'Reproducible Document AI Benchmarks · Real NVIDIA L4 24GB Runs',
    heroTitle: 'Find the open-source OCR engine built for real PDFs',
    heroSubtitle:
      'Live NVIDIA L4 benchmarks across invoices, Chinese tables, two-column math papers, and skewed scans with side-by-side Markdown diffs.',
    heroCtaPrimary: 'Inspect real PDF outputs',
    heroCtaTool: 'Open local PDF redactor',
    statHardware: 'Benchmark GPU',
    statVerified: 'Verified Open Engines',
    statDocs: 'Enterprise Test PDFs',
    statPrivacy: 'Browser Tool Uploads',
    filterAll: 'All Engines',
    filterOpenSource: 'Open-Source',
    filterCommercial: 'Commercial API Ref',
    filterScanned: 'Scanned-PDF Ready',
    filterPermissive: 'MIT / Commercial-Safe',
    sortLabel: 'Sort by',
    sortAcc: 'Overall Accuracy',
    sortSpeed: 'Speed (s/page)',
    sortScanned: 'Scanned Accuracy',
    sortTable: 'Table Recall',
    sortVram: 'VRAM (Lowest)',
    colEngine: 'Engine & Architecture',
    colStatus: 'Run Status',
    colAccuracy: 'Char Acc',
    colScanned: 'Scanned Acc',
    colTable: 'Table Recall',
    colSpeed: 'Speed',
    colVram: 'Peak VRAM',
    colLicense: 'License & Risk',
    statusVerified: 'Verified L4',
    statusReference: 'API Ref',
    statusPending: 'Pending',
    statusUnavailable: 'Unavailable',
    diffTitle: 'Side-by-Side PDF Preview vs Real Markdown Diff Lab',
    diffSubtitle:
      'Select any of the 4 enterprise test PDFs and compare raw or rendered Markdown outputs captured verbatim from our NVIDIA L4 runs.',
    diffInputDoc: 'Original Input PDF (Page 1)',
    diffDownloadPdf: 'Download PDF',
    diffRaw: 'Raw Markdown',
    diffRendered: 'Rendered Preview',
    diffSplit: 'Split A / B',
    diffSingle: 'Focus A',
    diffEngineA: 'Engine A',
    diffEngineB: 'Engine B',
    diffGroundTruth: 'Ground Truth Reference',
    calcTitle: 'Self-Host L4 GPU vs Cloud OCR API Cost Calculator',
    calcSubtitle:
      'Estimate monthly infrastructure spend using real measured NVIDIA L4 throughput (sec/page) compared against published Mistral OCR 2 ($1.00 / 1K pages) and LlamaParse Premium ($3.00 / 1K pages) API pricing.',
    calcPagesLabel: 'Monthly Document Volume (pages / month)',
    calcEngineLabel: 'Self-Hosted Open-Source Engine (Measured L4 Throughput)',
    calcGpuHours: 'Required L4 GPU Hours / mo',
    calcSavingsLabel: 'Monthly Savings vs LlamaParse',
    licenseMatrixTitle: 'Enterprise Commercial License & Compliance Audit',
    licenseMatrixSubtitle:
      'Benchmark accuracy means nothing if Legal blocks deployment. Audit exact code + weight licenses before shipping open-source OCR to production.',
    ctaCloudTitle: 'Deploy Open-Source OCR on L4 GPUs or Use Managed APIs',
    ctaCloudDesc:
      'Spin up dedicated NVIDIA L4 instances for high-volume self-hosted pipelines, or evaluate managed cloud APIs when zero-ops scaling matters most.',
    footerNote:
      'All open-source metrics are measured verbatim on a single NVIDIA L4 (24GB) GPU. Commercial API entries show published reference pricing only and are never fabricated as local runs.',
    footerLinksTitle: 'Benchmarks & Tools',
    footerCompareTitle: 'Popular Comparisons',
    footerTrustTitle: 'Transparency & Legal',
    viewDetails: 'Details',
    backToLeaderboard: '← Back to Leaderboard',
    toolNavHint: 'Runs 100% locally in WebAssembly/JS via pdfjs-dist with zero bytes leaving your browser.',
  },
  zh: {
    siteName: 'OpenOCRBench',
    siteTagline: '基于真实 NVIDIA L4 GPU 实测的开源文档解析与 OCR 基准站',
    navLeaderboard: '实测榜单',
    navDiffLab: 'PDF 输出对比实验室',
    navTool: '本地隐私 PDF 工具',
    navCompare: '引擎对比',
    navMethodology: '评测方法',
    navAbout: '关于我们',
    navPrivacy: '隐私政策',
    badgeLocal: '零上传',
    heroEyebrow: '可复现文档智能评测 · NVIDIA L4 24GB 真实上机实测',
    heroTitle: '真实企业 PDF 场景下，选出最稳的开源 OCR 引擎',
    heroSubtitle:
      '在独立 NVIDIA L4 显卡上实跑账单、中文财报、双栏公式与扫描合同，提供原始 Markdown 逐字对比与本地零上传脱敏工具。',
    heroCtaPrimary: '并排查看真实 PDF 输出',
    heroCtaTool: '打开本地 PDF 脱敏工具',
    statHardware: '实测 GPU 硬件',
    statVerified: 'L4 实测验证引擎',
    statDocs: '企业级测试 PDF',
    statPrivacy: '浏览器工具上传量',
    filterAll: '全部引擎',
    filterOpenSource: '开源自托管',
    filterCommercial: '商用 API 参考',
    filterScanned: '支持扫描件 OCR',
    filterPermissive: 'MIT / 商用无忧',
    sortLabel: '排序方式',
    sortAcc: '综合字符准确率',
    sortSpeed: '速度 (秒/页)',
    sortScanned: '扫描件准确率',
    sortTable: '表格数值召回',
    sortVram: '显存占用 (低→高)',
    colEngine: '引擎与架构',
    colStatus: '实测状态',
    colAccuracy: '综合准确率',
    colScanned: '扫描件准确率',
    colTable: '表格召回率',
    colSpeed: '实测速度',
    colVram: '峰值显存',
    colLicense: '协议与商用风险',
    statusVerified: 'L4 实测通过',
    statusReference: 'API 价格参考',
    statusPending: '待测',
    statusUnavailable: '暂不可用',
    diffTitle: 'PDF 原件预览 vs 真实 Markdown 输出并排对比实验室',
    diffSubtitle:
      '自由切换 4 份实测企业 PDF 与任意两款引擎，直接检视从 NVIDIA L4 实跑保存的真实原始 Markdown 与渲染排版，绝不手工润色。',
    diffInputDoc: '原始输入 PDF（第 1 页预览）',
    diffDownloadPdf: '下载原 PDF',
    diffRaw: '原始 Markdown',
    diffRendered: '渲染效果预览',
    diffSplit: 'A / B 双栏对比',
    diffSingle: '单栏聚焦',
    diffEngineA: '引擎 A',
    diffEngineB: '引擎 B',
    diffGroundTruth: '标准 Ground Truth 参考',
    calcTitle: '自建 L4 GPU 集群 vs 云端 OCR API 成本计算器',
    calcSubtitle:
      '基于我们在 NVIDIA L4 上实测的单页耗时（秒/页），实时对比自托管 Vast.ai / RunPod L4 与 Mistral OCR 2 ($1.00/千页)、LlamaParse Premium ($3.00/千页) 的月度总成本。',
    calcPagesLabel: '月度文档解析量（页 / 月）',
    calcEngineLabel: '自托管开源引擎（基于 L4 实测吞吐）',
    calcGpuHours: '所需 L4 GPU 时长 / 月',
    calcSavingsLabel: '相比 LlamaParse 每月节省',
    licenseMatrixTitle: '企业级开源许可证与商用合规审查',
    licenseMatrixSubtitle:
      '准确率再高，若被法务拦截也无法上线。投产前请务必核对代码与模型权重的双重协议（MIT vs AGPL vs OpenRAIL-M 营收上限）。',
    ctaCloudTitle: '快速部署 L4 开源 OCR 或接入托管云 API',
    ctaCloudDesc:
      '高吞吐隐私场景推荐按需租用独立 NVIDIA L4 算力自托管；低运维弹性场景可直接对比托管商业 OCR API。',
    footerNote:
      '所有开源引擎数据均在单卡 NVIDIA L4 (24GB) 上真实执行采集；商业 API 仅列示公开定价参考，绝不伪造本地实测分数。',
    footerLinksTitle: '评测与工具',
    footerCompareTitle: '热门引擎对比',
    footerTrustTitle: '透明与合规',
    viewDetails: '查看详情',
    backToLeaderboard: '← 返回实测总榜',
    toolNavHint: '基于 pdfjs-dist 100% 浏览器本地解析——0 字节上传至任何服务器。',
  },
} as const;

export type TranslationKey = keyof typeof translations.en;

export function t(locale: Locale, key: TranslationKey): string {
  return translations[locale][key];
}

export function localizePath(locale: Locale, path: string): string {
  const clean = path.startsWith('/') ? path : `/${path}`;
  if (locale === 'en') return clean;
  if (clean === '/') return '/zh/';
  return clean.startsWith('/zh/') || clean === '/zh' ? clean : `/zh${clean}`;
}

export function switchLocalePath(currentPathname: string, targetLocale: Locale): string {
  const normalized = currentPathname || '/';
  if (targetLocale === 'zh') {
    if (normalized === '/' || normalized === '') return '/zh/';
    if (normalized.startsWith('/zh')) return normalized;
    return `/zh${normalized}`;
  } else {
    if (normalized === '/zh' || normalized === '/zh/') return '/';
    if (normalized.startsWith('/zh/')) return normalized.slice(3) || '/';
    return normalized;
  }
}
