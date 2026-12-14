import benchmarksJson from '@data/benchmarks.json';
import outputsJson from '@data/outputs.json';
import affiliatesJson from '@data/affiliates.json';

export interface HardwareInfo {
  capturedAt: string;
  python: string;
  os: string;
  torch?: string;
  cudaVersion?: string;
  cudaAvailable?: boolean;
  gpuName?: string;
  gpuVramGb?: number;
  nvidiaSmi?: string;
  cpuModel?: string;
}

export interface EngineMetrics {
  secPerPage: number | null;
  pagesPerMin: number | null;
  peakVramGb: number | null;
  torchPeakVramGb?: number | null;
  nvidiaSmiPeakVramGb?: number | null;
  charAccuracyPct: number | null;
  scannedAccuracyPct: number | null;
  tableAccuracyPct: number | null;
  tableCellsMatched?: number;
  tableCellsTotal?: number;
}

export interface PerDocMetrics {
  sec: number;
  secPerPage: number;
  charAccuracyPct: number;
  cer: number;
  keyCellRecallPct: number;
  keyCellsMatched: number;
  keyCellsTotal: number;
  missingCells: string[];
  outputChars: number;
}

export interface EngineRecord {
  slug: string;
  name: string;
  org: string;
  category: 'open-source' | 'commercial';
  status: 'verified' | 'reference' | 'pending' | 'unavailable';
  statusReason?: string;
  architectureEn: string;
  architectureZh: string;
  params: string;
  githubRepo?: string;
  githubStars?: string;
  license: string;
  licenseTier: 'permissive' | 'copyleft' | 'commercial-cap' | 'proprietary';
  licenseWarningEn: string;
  licenseWarningZh: string;
  scannedReady: boolean;
  supportsChinese: boolean;
  supportsTables: boolean;
  supportsMath: boolean;
  apiPricePer1kPages: number | null;
  installCmd: string;
  pythonSnippet: string;
  summaryEn: string;
  summaryZh: string;
  strengthsEn: string[];
  strengthsZh: string[];
  caveatsEn: string[];
  caveatsZh: string[];
  runtimeMeta?: Record<string, unknown>;
  metrics: EngineMetrics;
  documents: Record<string, PerDocMetrics>;
}

export interface BenchmarkDocument {
  id: string;
  filename: string;
  pdfUrl: string;
  previewUrl: string;
  titleEn: string;
  titleZh: string;
  descEn: string;
  descZh: string;
  pdfType: 'native' | 'scanned';
  language: 'en' | 'zh';
  hasComplexTable: boolean;
  pages: number;
  pdfBytes: number;
  previewWidth: number;
  previewHeight: number;
  previewBytes: number;
  groundTruthChars: number;
  keyCells: string[];
}

export interface BenchmarksData {
  schemaVersion: string;
  generatedAt: string;
  hardware: HardwareInfo;
  summary: {
    verifiedOpenEngines: number;
    totalTrackedEngines: number;
    benchmarkDocuments: number;
  };
  documents: BenchmarkDocument[];
  engines: EngineRecord[];
}

export interface OutputsData {
  groundTruth: Record<string, string>;
  engines: Record<string, Record<string, string>>;
}

export interface ComparePair {
  slug: string;
  leftSlug: string;
  rightSlug: string;
  focusEn: string;
  focusZh: string;
}

export interface CloudPartner {
  id: string;
  name: string;
  category?: string;
  commissionNote?: string;
  badgeEn: string;
  badgeZh: string;
  priceNoteEn: string;
  priceNoteZh: string;
  descEn: string;
  descZh: string;
  ctaEn: string;
  ctaZh: string;
  url: string;
}

export interface AffiliatesData {
  notice: string;
  partners: Record<string, CloudPartner>;
}

export const benchmarks = benchmarksJson as unknown as BenchmarksData;
export const outputs = outputsJson as unknown as OutputsData;

export function getAllEngines(): EngineRecord[] {
  return benchmarks.engines;
}

export function getVerifiedEngines(): EngineRecord[] {
  return benchmarks.engines.filter((e) => e.status === 'verified');
}

export function getEngineBySlug(slug: string): EngineRecord | undefined {
  return benchmarks.engines.find((e) => e.slug === slug);
}

export function getAllDocuments(): BenchmarkDocument[] {
  return benchmarks.documents;
}

export function getEngineMarkdown(engineSlug: string, docId: string): string {
  if (engineSlug === 'ground-truth') {
    return outputs.groundTruth[docId] || '';
  }
  return outputs.engines[engineSlug]?.[docId] || '';
}

export const COMPARE_PAIRS: ComparePair[] = [
  {
    slug: 'docling-vs-mineru',
    leftSlug: 'docling',
    rightSlug: 'mineru',
    focusEn: 'MIT Enterprise Pipeline vs High-Star Academic & CJK Specialist',
    focusZh: 'MIT 企业合规流水线 vs 高星中文与学术公式解析利器',
  },
  {
    slug: 'docling-vs-marker',
    leftSlug: 'docling',
    rightSlug: 'marker',
    focusEn: 'MIT Unrestricted License vs Surya-Powered Markdown & OpenRAIL-M Cap',
    focusZh: 'MIT 无限制商用协议 vs Surya 驱动高洁净 Markdown 与授权上限',
  },
  {
    slug: 'mineru-vs-marker',
    leftSlug: 'mineru',
    rightSlug: 'marker',
    focusEn: 'OpenDataLab Multi-Stage Parser vs Datalab Surya Pipeline',
    focusZh: 'OpenDataLab 多阶段解析 vs Datalab Surya 视觉解析对决',
  },
  {
    slug: 'glm-ocr-vs-deepseek-ocr',
    leftSlug: 'glm-ocr',
    rightSlug: 'deepseek-ocr',
    focusEn: '0.9B Compact End-to-End VLM vs 3B MoE Visual Compression VLM',
    focusZh: '0.9B 超轻量端到端视觉 OCR vs 3B MoE 视觉压缩模型',
  },
  {
    slug: 'deepseek-ocr-vs-docling',
    leftSlug: 'deepseek-ocr',
    rightSlug: 'docling',
    focusEn: 'End-to-End OCR VLM vs Modular DocLayNet + TableFormer Pipeline',
    focusZh: '端到端多模态 OCR 大模型 vs 模块化传统版面表格流水线',
  },
  {
    slug: 'deepseek-ocr-vs-mineru',
    leftSlug: 'deepseek-ocr',
    rightSlug: 'mineru',
    focusEn: 'Single-Pass Visual Compression VLM vs Multi-Stage Academic Pipeline',
    focusZh: '单阶段视觉压缩 VLM vs 多阶段学术文档解析架构',
  },
  {
    slug: 'glm-ocr-vs-docling',
    leftSlug: 'glm-ocr',
    rightSlug: 'docling',
    focusEn: '0.9B MIT Vision Model vs IBM MIT Enterprise Document Pipeline',
    focusZh: '0.9B MIT 视觉大模型 vs IBM MIT 企业文档流水线',
  },
  {
    slug: 'glm-ocr-vs-marker',
    leftSlug: 'glm-ocr',
    rightSlug: 'marker',
    focusEn: 'MIT Lightweight 0.9B OCR vs GPL/OpenRAIL-M Surya Pipeline',
    focusZh: 'MIT 轻量 0.9B 视觉模型 vs GPL/OpenRAIL-M Surya 流水线',
  },
  {
    slug: 'docling-vs-mistral-ocr',
    leftSlug: 'docling',
    rightSlug: 'mistral-ocr',
    focusEn: 'Self-Hosted MIT L4 Pipeline vs $1.00/1K Pages Managed Cloud API',
    focusZh: '自建 MIT L4 算力成本 vs $1.00/千页托管云端 API',
  },
  {
    slug: 'mineru-vs-llamaparse',
    leftSlug: 'mineru',
    rightSlug: 'llamaparse',
    focusEn: 'Open-Source Local Parsing vs $3.00/1K Pages LlamaCloud Premium',
    focusZh: '本地私有化开源解析 vs $3.00/千页 LlamaCloud 托管服务',
  },
  {
    slug: 'marker-vs-pymupdf4llm',
    leftSlug: 'marker',
    rightSlug: 'pymupdf4llm',
    focusEn: 'GPU Vision OCR vs CPU Text-Layer Extraction (Scanned PDF Reality Check)',
    focusZh: 'GPU 视觉 OCR vs 纯 CPU 文本层直提（扫描件实测反差）',
  },
  {
    slug: 'docling-vs-pymupdf4llm',
    leftSlug: 'docling',
    rightSlug: 'pymupdf4llm',
    focusEn: 'MIT Visual + Table Pipeline vs AGPL-3.0 Millisecond Text Baseline',
    focusZh: 'MIT 视觉与表格解析 vs AGPL-3.0 毫秒级文本基线',
  },
  {
    slug: 'paddleocr-vl-vs-glm-ocr',
    leftSlug: 'paddleocr-vl',
    rightSlug: 'glm-ocr',
    focusEn: '0.96B Apache-2.0 (2.22 GB VRAM) vs 0.9B MIT Sub-1B OCR VLM Clash',
    focusZh: '0.96B Apache-2.0 (2.22 GB 显存) vs 0.9B MIT 超轻量 OCR 大模型对决',
  },
  {
    slug: 'paddleocr-vl-vs-mineru',
    leftSlug: 'paddleocr-vl',
    rightSlug: 'mineru',
    focusEn: '0.96B Apache-2.0 VLM (#1 ZH Table) vs Multi-Stage Academic Pipeline',
    focusZh: '0.96B Apache-2.0 视觉模型（中文表第 1）vs 多阶段学术文档解析',
  },
  {
    slug: 'olmocr-2-vs-chandra',
    leftSlug: 'olmocr-2',
    rightSlug: 'chandra',
    focusEn: '7B Apache-2.0 GRPO RLVR VLM vs 5.3B OpenRAIL-M (#1 Scanned Accuracy)',
    focusZh: '7B Apache-2.0 GRPO 强化学习模型 vs 5.3B OpenRAIL-M（扫描件第 1）',
  },
  {
    slug: 'olmocr-2-vs-dots-ocr',
    leftSlug: 'olmocr-2',
    rightSlug: 'dots-ocr',
    focusEn: '8.29B Apache-2.0 Qwen2.5-VL vs 3B MIT Unified Layout VLM (6.92 GB)',
    focusZh: '8.29B Apache-2.0 Qwen2.5-VL vs 3B MIT 统一版面 OCR 模型',
  },
  {
    slug: 'chandra-vs-dots-ocr',
    leftSlug: 'chandra',
    rightSlug: 'dots-ocr',
    focusEn: '5.3B OpenRAIL-M #1 Scanned (98.7%) vs 3B MIT #1 Two-Column arXiv (99.9%)',
    focusZh: '5.3B OpenRAIL-M 扫描件第 1 vs 3B MIT 双栏论文第 1 与商用协议对比',
  },
  {
    slug: 'dots-ocr-vs-deepseek-ocr',
    leftSlug: 'dots-ocr',
    rightSlug: 'deepseek-ocr',
    focusEn: '3B MIT Unified Layout VLM (100% Tables) vs 3B MoE Visual Compression VLM',
    focusZh: '3B MIT 统一版面模型（100% 表格）vs 3B MoE 视觉压缩 OCR 大模型',
  },
  {
    slug: 'chandra-vs-marker',
    leftSlug: 'chandra',
    rightSlug: 'marker',
    focusEn: 'Datalab Chandra 2 End-to-End 5.3B VLM vs Datalab Marker Surya Pipeline',
    focusZh: 'Datalab Chandra 2 端到端 5.3B VLM vs Marker 传统视觉流水线',
  },
  {
    slug: 'paddleocr-vl-vs-docling',
    leftSlug: 'paddleocr-vl',
    rightSlug: 'docling',
    focusEn: '0.96B Apache-2.0 End-to-End VLM vs IBM MIT Fast Modular Pipeline',
    focusZh: '0.96B Apache-2.0 端到端 VLM vs IBM MIT 高速模块化解析管线',
  },
  {
    slug: 'olmocr-2-vs-mistral-ocr',
    leftSlug: 'olmocr-2',
    rightSlug: 'mistral-ocr',
    focusEn: 'Self-Hosted Apache-2.0 7B L4 VLM vs $1.00/1K Pages Mistral OCR 2 API',
    focusZh: '自托管 Apache-2.0 7B L4 模型 vs $1.00/千页 Mistral OCR 2 云端 API',
  },
  {
    slug: 'dots-ocr-vs-llamaparse',
    leftSlug: 'dots-ocr',
    rightSlug: 'llamaparse',
    focusEn: 'Self-Hosted MIT 3B VLM (6.92 GB) vs $3.00/1K Pages LlamaParse Premium',
    focusZh: '私有化 MIT 3B 统一 OCR 模型 vs $3.00/千页 LlamaParse 托管 API',
  },
];

const affiliates = affiliatesJson as unknown as AffiliatesData;

export const CLOUD_PARTNERS: Record<string, CloudPartner> = affiliates.partners;

export function getPartner(id: string): CloudPartner {
  return CLOUD_PARTNERS[id] || CLOUD_PARTNERS.runpod;
}

export function formatMetric(val: number | null | undefined, suffix = '', digits = 1): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—';
  return `${val.toFixed(digits)}${suffix}`;
}
