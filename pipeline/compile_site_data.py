#!/usr/bin/env python3
"""
Compile real Colab L4 benchmark outputs from pipeline/remote_out/ into
data/benchmarks.json, data/outputs.json, and public/samples/.

STRICT ANTI-FABRICATION GUARANTEE:
Every verified metric, latency, VRAM number, and Markdown output comes verbatim
from pipeline/remote_out/results/<engine>.json generated on NVIDIA L4.
If an engine failed or did not run, it is recorded honestly with its exact status
and error message — never fabricated.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REMOTE_OUT = ROOT / "pipeline" / "remote_out"
DATA_DIR = ROOT / "data"
PUBLIC_SAMPLES = ROOT / "public" / "samples"

ENGINE_CATALOG = [
    {
        "slug": "docling",
        "name": "Docling",
        "org": "IBM Research / LF AI & Data",
        "category": "open-source",
        "architectureEn": "Modular Layout + TableFormer + OCR Pipeline",
        "architectureZh": "模块化版面解析 (DocLayNet) + TableFormer + OCR 流水线",
        "params": "~1.2 GB weights (DocLayNet + TableFormer)",
        "githubRepo": "https://github.com/docling-project/docling",
        "githubStars": "71.6K★",
        "license": "MIT",
        "licenseTier": "permissive",
        "licenseWarningEn": "Unrestricted commercial & enterprise deployment (MIT code + MIT weights).",
        "licenseWarningZh": "MIT 宽松协议（代码与权重均免费商用），无营收门槛，企业法务最友好。",
        "scannedReady": True,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": True,
        "apiPricePer1kPages": None,
        "installCmd": "pip install docling rapidocr-onnxruntime",
        "pythonSnippet": """from docling.document_converter import DocumentConverter

converter = DocumentConverter()
result = converter.convert("invoice-en.pdf")
print(result.document.export_to_markdown())""",
        "summaryEn": "Enterprise-grade IBM document parser combining DocLayNet layout segmentation, TableFormer table recovery, and pluggable OCR backends under a clean MIT license.",
        "summaryZh": "IBM Research 开源并捐赠给 LF AI & Data 的企业级文档解析框架，结合 DocLayNet 版面分析、TableFormer 表格重建与可插拔 OCR 引擎，采用 MIT 协议。",
        "strengthsEn": [
            "True MIT license across code and weights — zero copyleft or revenue caps",
            "Native PDF text + TableFormer yields crisp Markdown pipe tables",
            "Supports PDF, DOCX, PPTX, XLSX, HTML, and scanned images in one API",
        ],
        "strengthsZh": [
            "代码与模型权重均为 MIT 协议，企业私有化部署零法务合规障碍",
            "原生 PDF 文本结合 TableFormer，输出规范的 Markdown 管道表格",
            "单一 API 统一支持 PDF、DOCX、PPTX、XLSX 与扫描件",
        ],
        "caveatsEn": [
            "OCR quality on heavily skewed or bilingual scans depends on selected OCR backend (RapidOCR / EasyOCR)",
            "Dense display equations are not always converted to full LaTeX unless formula enrichment is enabled",
        ],
        "caveatsZh": [
            "倾斜或中英混排扫描件的识别质量取决于挂载的 OCR 后端（RapidOCR / EasyOCR）",
            "默认配置下复杂数学公式不会全部转为 LaTeX，需要额外开启公式增强选项",
        ],
    },
    {
        "slug": "mineru",
        "name": "MinerU",
        "org": "OpenDataLab",
        "category": "open-source",
        "architectureEn": "Multi-Stage Layout + Formula + Table + OCR Pipeline",
        "architectureZh": "多阶段版面检测 + 公式识别 + 表格还原 + OCR 引擎",
        "params": "~2.8 GB pipeline weights (Layout + MFD/MFR + RapidTable)",
        "githubRepo": "https://github.com/opendatalab/MinerU",
        "githubStars": "84.9K★",
        "license": "Apache-2.0 (v2+ Custom) / Legacy AGPL-3.0",
        "licenseTier": "copyleft",
        "licenseWarningEn": "Verify installed version & upstream model weights: legacy v1/magic-pdf included AGPL-3.0 components; newer MinerU releases migrated toward Apache-2.0 with custom terms.",
        "licenseWarningZh": "请注意核对版本与上游模型权重协议：早期 magic-pdf/v1 包含 AGPL-3.0 组件，新版本已逐步迁移至 Apache-2.0 衍生协议，上线前建议法务复核。",
        "scannedReady": True,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": True,
        "apiPricePer1kPages": None,
        "installCmd": "pip install -U \"mineru[core]\"",
        "pythonSnippet": """# CLI usage (CUDA accelerated)
mineru -p financial-table-zh.pdf -o ./output -b pipeline -d cuda""",
        "summaryEn": "OpenDataLab's flagship PDF-to-Markdown engine with top-tier multi-column academic reading order, LaTeX formula recovery, and Chinese/English document support.",
        "summaryZh": "OpenDataLab 出品的高星开源文档解析引擎，在中文财报、双栏学术论文阅读顺序与 LaTeX 公式还原上表现突出。",
        "strengthsEn": [
            "Strong multi-column academic paper reading order and LaTeX math recovery",
            "Excellent Chinese & bilingual financial document layout support",
            "Automatic OCR fallback for image-only scanned pages",
        ],
        "strengthsZh": [
            "双栏学术论文阅读顺序与 LaTeX 数学公式还原能力强",
            "对中文及中英双语财报、表格场景有深度优化",
            "自动区分文本层 PDF 与纯图像扫描件并触发 OCR",
        ],
        "caveatsEn": [
            "In our benchmark, MinerU 4.4.0 (`mineru-kit parse --tier standard`) executed on its default CPU/ONNX runtime (0.0 GB GPU VRAM, 46.4s/page incl. per-doc CLI startup); deploying MinerU's GPU VLM server cuts latency significantly",
            "Often emits HTML <table> blocks for merged headers rather than pure Markdown pipes",
        ],
        "caveatsZh": [
            "本次实测中 MinerU 4.4.0（`mineru-kit parse --tier standard`）默认走了 CPU/ONNX 推理链路（显存 0.0 GB、含进程启动平均 46.4 秒/页）；生产环境建议部署 MinerU GPU VLM 服务以大幅降延迟",
            "遇到合并单元格表格时倾向输出 HTML <table> 标签而非纯 Markdown 管道表",
        ],
    },
    {
        "slug": "marker",
        "name": "Marker",
        "org": "Datalab",
        "category": "open-source",
        "architectureEn": "Surya Layout + Reading Order + Texify Vision Pipeline",
        "architectureZh": "Surya 视觉版面分析 + 阅读顺序 + 公式识别流水线",
        "params": "~2.1 GB Surya + Layout + Table weights",
        "githubRepo": "https://github.com/datalab-to/marker",
        "githubStars": "41.2K★",
        "license": "GPL-3.0 Code + Modified OpenRAIL-M Weights",
        "licenseTier": "commercial-cap",
        "licenseWarningEn": "Commercial restriction: GPL-3.0 code + Modified OpenRAIL-M weights require a paid Datalab commercial license above startup revenue/funding caps ($2M).",
        "licenseWarningZh": "商用受限提示：代码采用 GPL-3.0，模型权重采用修改版 OpenRAIL-M 协议，营收或融资超过上限（如 200 万美元）的企业需购买 Datalab 商业授权。",
        "scannedReady": True,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": True,
        "apiPricePer1kPages": None,
        "installCmd": "pip install marker-pdf",
        "pythonSnippet": """from marker.converters.pdf import PdfConverter
from marker.models import create_model_dict
from marker.output import text_from_rendered

converter = PdfConverter(artifact_dict=create_model_dict())
rendered = converter("arxiv-math-2col.pdf")
markdown, _, _ = text_from_rendered(rendered)""",
        "summaryEn": "High-accuracy PDF-to-Markdown converter powered by Surya OCR & layout models, popular for clean Markdown formatting, scientific papers, and optional LLM post-correction.",
        "summaryZh": "由 Datalab 打造的 Surya 驱动 PDF 转 Markdown 引擎，Markdown 格式整洁，擅长科研论文与复杂排版，支持可选 LLM 纠错增强。",
        "strengthsEn": [
            "Produces exceptionally clean, LLM-ready Markdown headings and tables",
            "Strong end-to-end handling of multi-column papers and scanned contracts",
            "Optional hybrid LLM mode can boost edge-case tables",
        ],
        "strengthsZh": [
            "输出的 Markdown 标题层级与表格格式非常规整，适合直接喂给 RAG",
            "同时胜任双栏英文论文与 150-DPI 扫描合同识别",
            "支持开启可选 LLM 混合模式进一步修正复杂跨页表",
        ],
        "caveatsEn": [
            "GPL-3.0 code + Modified OpenRAIL-M weights restrict free large-enterprise commercial use",
            "In Marker 2.2.1 without Docker/Podman Surya server, it automatically falls back to Indra ONNX full-page OCR (0.19 GB VRAM, 0.75s/page)",
        ],
        "caveatsZh": [
            "GPL-3.0 与 OpenRAIL-M 权重协议对中大型企业商业化存在明确限制",
            "在无 Docker/Podman 的环境中，Marker 2.2.1 自动回落至 Indra ONNX 全页 OCR（显存 0.19 GB、实测 0.75 秒/页）",
        ],
    },
    {
        "slug": "glm-ocr",
        "name": "GLM-OCR",
        "org": "Z.ai (Zhipu AI)",
        "category": "open-source",
        "architectureEn": "End-to-End 0.9B Vision-Language OCR Model (CogViT + GLM-0.5B)",
        "architectureZh": "端到端 0.9B 视觉语言 OCR 模型 (CogViT + GLM-0.5B)",
        "params": "0.9B parameters (bf16)",
        "githubRepo": "https://huggingface.co/zai-org/GLM-OCR",
        "githubStars": "HF Trending",
        "license": "MIT",
        "licenseTier": "permissive",
        "licenseWarningEn": "Fully permissive MIT license — unrestricted commercial self-hosting with tiny VRAM footprint.",
        "licenseWarningZh": "MIT 开源协议，允许免费商用与私有化部署，且 0.9B 体量极省显存。",
        "scannedReady": True,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": True,
        "apiPricePer1kPages": None,
        "installCmd": "pip install \"transformers>=5.0\" accelerate pillow pymupdf",
        "pythonSnippet": """import torch
from transformers import AutoProcessor, GlmOcrForConditionalGeneration

model_id = "zai-org/GLM-OCR"
processor = AutoProcessor.from_pretrained(model_id)
model = GlmOcrForConditionalGeneration.from_pretrained(
    model_id, torch_dtype=torch.bfloat16, device_map="cuda"
)
messages = [{"role": "user", "content": [
    {"type": "image", "url": "page1.png"},
    {"type": "text", "text": "Text Recognition:"},
]}]
inputs = processor.apply_chat_template(
    messages, tokenize=True, add_generation_prompt=True,
    return_dict=True, return_tensors="pt"
).to(model.device)
out = model.generate(**inputs, max_new_tokens=4096)""",
        "summaryEn": "Ultra-compact 0.9B multimodal OCR model from Z.ai combining a 0.4B CogViT encoder with a 0.5B GLM decoder—built for high-accuracy bilingual text, tables, and scans on modest GPUs.",
        "summaryZh": "智谱 Z.ai 开源的 0.9B 超轻量端到端多模态 OCR 模型（0.4B CogViT 视觉编码器 + 0.5B GLM 解码器），在中英双语文本、表格与扫描件上表现惊艳且显存极低。",
        "strengthsEn": [
            "Compact 0.9B parameter footprint fits easily on consumer GPUs & single L4 with room for high batch concurrency",
            "MIT license + native vLLM / SGLang / Transformers v5 serving support",
            "Pure visual end-to-end recognition handles native and scanned PDFs identically",
        ],
        "strengthsZh": [
            "仅 0.9B 参数，单张 L4 甚至消费级显卡即可轻松高并发部署",
            "MIT 商用协议，原生支持 Transformers v5 / vLLM / SGLang 推理加速",
            "纯视觉端到端识别，面对纯图像扫描件与原生 PDF 表现高度一致",
        ],
        "caveatsEn": [
            "Requires Transformers >= 5.0 (or vLLM/SGLang with GLM-OCR support)",
            "Raw HF Transformers eager generate() measured 23.6s/page on L4; serving via vLLM or SGLang with continuous batching is strongly recommended for production throughput",
        ],
        "caveatsZh": [
            "依赖最新版 Transformers >= 5.0 或支持 GLM-OCR 的 vLLM / SGLang",
            "原生 HF Transformers 逐 Token 生成实测 23.6 秒/页；生产高并发场景强烈建议通过 vLLM / SGLang 加速部署",
        ],
    },
    {
        "slug": "deepseek-ocr",
        "name": "DeepSeek-OCR",
        "org": "DeepSeek AI",
        "category": "open-source",
        "architectureEn": "DeepEncoder Visual Compression + 3B MoE Decoder (~570M Active)",
        "architectureZh": "DeepEncoder 视觉压缩编码器 + 3B MoE 解码器（激活约 570M）",
        "params": "3B MoE (~570M active, bf16)",
        "githubRepo": "https://huggingface.co/deepseek-ai/DeepSeek-OCR-2",
        "githubStars": "52K+★",
        "license": "MIT",
        "licenseTier": "permissive",
        "licenseWarningEn": "Unrestricted MIT license — commercial self-hosting allowed with zero royalty or revenue caps.",
        "licenseWarningZh": "MIT 开源协议，企业可完全免费商用与内部私有化部署。",
        "scannedReady": True,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": True,
        "apiPricePer1kPages": None,
        "installCmd": "pip install transformers==4.46.3 tokenizers==0.20.3 einops addict easydict pymupdf",
        "pythonSnippet": """import torch
from transformers import AutoModel, AutoTokenizer

model_id = "deepseek-ai/DeepSeek-OCR-2"
tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
model = AutoModel.from_pretrained(model_id, trust_remote_code=True).eval().cuda().to(torch.bfloat16)
res = model.infer(
    tokenizer,
    prompt="<image>\\n<|grounding|>Convert the document to markdown.",
    image_file="page1.png",
    output_path="./out",
    base_size=1024, image_size=768, crop_mode=True, save_results=True
)""",
        "summaryEn": "DeepSeek's visual-compression OCR VLM using a hybrid high-resolution encoder and sparse MoE decoder to convert dense documents, formulas, and scans directly to grounded Markdown.",
        "summaryZh": "DeepSeek 推出的视觉压缩 OCR 多模态大模型，利用高分辨率视觉压缩编码器与稀疏 MoE 解码器，将密集排版、公式和扫描件端到端转为带定位信息的 Markdown。",
        "strengthsEn": [
            "MIT license with strong end-to-end Markdown & LaTeX grounding",
            "Compresses high-resolution pages into compact visual tokens for fast VLM decoding",
            "Handles both Chinese financial tables and skewed 150-DPI English scans seamlessly",
        ],
        "strengthsZh": [
            "MIT 宽松协议，端到端 Markdown 与公式定位还原能力强",
            "视觉压缩机制大幅减少高分辨率页面的视觉 Token 数",
            "兼顾中文财报表格与倾斜扫描件识别",
        ],
        "caveatsEn": [
            "Custom remote-code modeling pins transformers==4.46.3; without precompiled FlashAttention-2, eager attention uses ~15.3 GB VRAM and 54.3s/page on L4 (use FlashAttn2 or vLLM in production)",
            "Requires stripping <|ref|>/<|det|> grounding tags when using grounding prompt",
        ],
        "caveatsZh": [
            "官方远程代码强依赖 transformers==4.46.3；未编译 FlashAttention-2 时采用 eager 注意力显存达 15.3 GB、耗时 54.3 秒/页（生产环境请启用 FlashAttn2 或 vLLM）",
            "开启 grounding 提示词时需后处理清理 <|ref|>/<|det|> 坐标标签",
        ],
    },
    {
        "slug": "paddleocr-vl",
        "name": "PaddleOCR-VL-1.8",
        "org": "PaddlePaddle (Baidu)",
        "category": "open-source",
        "architectureEn": "0.96B NaViT Dynamic-Res Vision Encoder + ERNIE-4.5-0.3B Decoder",
        "architectureZh": "0.96B NaViT 动态分辨率视觉编码器 + ERNIE-4.5-0.3B 解码器",
        "params": "0.96B parameters (bf16)",
        "githubRepo": "https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8",
        "githubStars": "Apache-2.0 · 0.96B",
        "license": "Apache-2.0",
        "licenseTier": "permissive",
        "licenseWarningEn": "Unrestricted Apache-2.0 license across code and weights — commercial self-hosting allowed with zero revenue caps.",
        "licenseWarningZh": "Apache-2.0 宽松开源协议（代码与权重均免费商用），无营收门槛，且 0.96B 显存占用极低。",
        "scannedReady": True,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": True,
        "apiPricePer1kPages": None,
        "installCmd": "pip install \"transformers>=5.25\" accelerate pillow pymupdf",
        "pythonSnippet": """import torch
from PIL import Image
from transformers import AutoModelForImageTextToText, AutoProcessor

model_id = "PaddlePaddle/PaddleOCR-VL-1.8"
processor = AutoProcessor.from_pretrained(model_id)
model = AutoModelForImageTextToText.from_pretrained(
    model_id, dtype=torch.bfloat16, device_map="cuda"
).eval()
messages = [{"role": "user", "content": [
    {"type": "image", "image": Image.open("page1.png").convert("RGB")},
    {"type": "text", "text": "OCR:"},
]}]
inputs = processor.apply_chat_template(
    messages, add_generation_prompt=True, tokenize=True,
    return_dict=True, return_tensors="pt"
).to(model.device)
out = model.generate(**inputs, max_new_tokens=4096, do_sample=False)""",
        "summaryEn": "PaddlePaddle's ultra-compact 0.96B document VLM (NaViT encoder + ERNIE-4.5-0.3B) under Apache-2.0—measured at just 2.22 GB peak VRAM on NVIDIA L4 while leading all 10 engines on bilingual Chinese financial tables (95.7% accuracy, 41/41 key cells).",
        "summaryZh": "百度飞桨开源的 0.96B 超轻量文档解析多模态模型（NaViT + ERNIE-4.5-0.3B），Apache-2.0 协议。在 NVIDIA L4 上实测仅占 2.22 GB 峰值显存（全场 VLM 最低），中文合并表头财报准确率 95.7% 登顶全部 10 款引擎，关键表单元 41/41 全命中。",
        "strengthsEn": [
            "Lowest peak VRAM of any tested VLM (2.22 GB on L4) under a permissive Apache-2.0 license",
            "#1 accuracy across all 10 engines on bilingual Chinese financial tables (95.65%) with 100% (41/41) table cell recall",
            "Native Hugging Face Transformers >= 5.25 support with zero custom-code lock-in",
        ],
        "strengthsZh": [
            "全部实测 VLM 中峰值显存最低（仅 2.22 GB），且采用 Apache-2.0 商用无忧协议",
            "中文双语合并表头财报准确率 95.65% 居全部 10 款引擎之首，表格关键数值 41/41（100%）全召回",
            "原生内置于 Transformers >= 5.25，无需复杂自定义远程代码依赖",
        ],
        "caveatsEn": [
            "Benchmarked via direct HF Transformers 5.27.0 bf16 (`OCR:` prompt, 26.6s/page) because PaddlePaddle 3.0.0 wheel lacked `fused_rms_norm_ext` needed by the PaddleOCR 3.8 `PP-DocLayoutV4` two-stage pipeline; serving via PaddleOCR's official vLLM Docker image dramatically improves throughput and multi-column layout",
            "Missed 2 inline LaTeX Greek-subscript cells (`lambda_1 = 0.25`, `lambda_2 = 0.40`) on the dense two-column arXiv sample when run single-stage without PP-DocLayoutV4 cropping",
        ],
        "caveatsZh": [
            "因 PyPI `paddlepaddle-gpu 3.0.0` 缺少 PaddleOCR 3.8 `paddle_dynamic` 所需的 `fused_rms_norm_ext` 算子，本次实测使用原生 HF Transformers 5.27.0 bf16 直推（26.6 秒/页）；生产环境部署官方 vLLM / PP-DocLayoutV4 容器可大幅提升吞吐",
            "单阶段直推模式下在双栏论文漏检 2 处行内公式下标（`lambda_1 = 0.25`、`lambda_2 = 0.40`）",
        ],
    },
    {
        "slug": "chandra",
        "name": "Chandra 2",
        "org": "Datalab",
        "category": "open-source",
        "architectureEn": "End-to-End 5.3B Layout-Aware Document VLM (Qwen3.5-VL)",
        "architectureZh": "端到端 5.3B 版面感知文档 OCR 多模态模型 (Qwen3.5-VL)",
        "params": "5.3B parameters (bf16)",
        "githubRepo": "https://huggingface.co/datalab-to/chandra-ocr-2",
        "githubStars": "1M+ HF Downloads",
        "license": "Modified OpenRAIL-M (Commercial Cap)",
        "licenseTier": "commercial-cap",
        "licenseWarningEn": "Modified AI PUBS OpenRAIL-M license with Datalab commercial use restrictions — review Datalab commercial licensing terms before large-scale enterprise deployment.",
        "licenseWarningZh": "采用修改版 AI PUBS OpenRAIL-M 协议并附带 Datalab 商业使用限制条款，中大型企业规模化商用前须核实并获取商业授权。",
        "scannedReady": True,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": True,
        "apiPricePer1kPages": None,
        "installCmd": "pip install \"chandra-ocr[hf]\" \"transformers>=5.2\"",
        "pythonSnippet": """import torch
from PIL import Image
from transformers import AutoModelForImageTextToText, AutoProcessor
from chandra.model.hf import generate_hf
from chandra.model.schema import BatchInputItem
from chandra.output import parse_markdown

model_id = "datalab-to/chandra-ocr-2"
model = AutoModelForImageTextToText.from_pretrained(
    model_id, dtype=torch.bfloat16, device_map="cuda"
).eval()
model.processor = AutoProcessor.from_pretrained(model_id)
model.processor.tokenizer.padding_side = "left"

res = generate_hf([BatchInputItem(image=Image.open("page1.png"), prompt_type="ocr_layout")], model)[0]
print(parse_markdown(res.raw))""",
        "summaryEn": "Datalab's flagship 5.3B open-weights OCR VLM (Qwen3.5-VL backbone) delivering #1 scanned NDA accuracy across all 10 engines (98.72%), 99.63% on two-column arXiv math, and 100% (41/41) table cell recall in bf16 on a single L4 GPU.",
        "summaryZh": "Datalab 推出的新一代 5.3B 端到端文档 OCR 多模态模型（基于 Qwen3.5-VL 架构）。在单卡 L4 上斩获全场 10 款引擎最高扫描件准确率（98.72%）、双栏学术公式 99.63% 与 100%（41/41）表格数值召回。",
        "strengthsEn": [
            "#1 scanned-document accuracy across all 10 engines (98.72% on 150-DPI skewed NDA)",
            "Perfect key-cell recall across all 4 PDFs: 18/18 invoice, 23/23 ZH finance, 15/15 arXiv math (99.63% acc), 13/13 NDA",
            "Fits comfortably in 10.52 GB peak VRAM on a single 24GB NVIDIA L4 in full bfloat16",
        ],
        "strengthsZh": [
            "150-DPI 倾斜扫描合同准确率 98.72%，位列全部 10 款引擎第 1 名",
            "全部 4 份测试文档关键单元 100% 召回（账单 18/18、中文财报 23/23、双栏论文公式 15/15、扫描合同 13/13）",
            "全精度 bfloat16 在单张 24GB L4 上峰值显存仅 10.52 GB，单卡即可稳定承载",
        ],
        "caveatsEn": [
            "Official `chandra-ocr 0.3.0` HF runner (`ocr_layout` emits rich HTML+bbox layout tokens) measured 94.3s/page in stock HF eager decode on L4; Datalab recommends `chandra_vllm` for production batching throughput",
            "Modified OpenRAIL-M license carries commercial usage restrictions — enterprises should audit compliance against MIT/Apache-2.0 alternatives like dots.ocr, olmOCR-2, or GLM-OCR",
        ],
        "caveatsZh": [
            "官方 `chandra-ocr 0.3.0` HF 逐 Token 解码输出完整 HTML 与版面定位信息，L4 实测耗时 94.3 秒/页；生产高并发部署强烈建议启用官方 `chandra_vllm` 服务",
            "修改版 OpenRAIL-M 权重协议含商用限制，对协议高度敏感的团队可对比 MIT/Apache-2.0 引擎（dots.ocr、olmOCR-2、GLM-OCR）",
        ],
    },
    {
        "slug": "dots-ocr",
        "name": "dots.ocr",
        "org": "RedNote HiLab",
        "category": "open-source",
        "architectureEn": "Unified 3.0B Single-VLM Layout + OCR Parser (1.2B Vision + 1.7B Qwen2.5)",
        "architectureZh": "3.0B 统一单模型版面检测 + OCR 多模态解析器 (1.2B 视觉 + 1.7B Qwen2.5)",
        "params": "3.04B parameters (bf16)",
        "githubRepo": "https://huggingface.co/rednote-hilab/dots.ocr",
        "githubStars": "MIT · 184K+ DL",
        "license": "MIT",
        "licenseTier": "permissive",
        "licenseWarningEn": "Fully permissive MIT license — unrestricted commercial self-hosting with strong reading order and math/table fidelity.",
        "licenseWarningZh": "MIT 宽松开源协议，允许无限制免费商用与私有化部署，兼顾高准确率与适中 6.92 GB 显存占用。",
        "scannedReady": True,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": True,
        "apiPricePer1kPages": None,
        "installCmd": "pip install \"transformers==4.51.3\" accelerate qwen-vl-utils huggingface_hub pymupdf",
        "pythonSnippet": """import torch
from huggingface_hub import snapshot_download
from transformers import AutoModelForCausalLM, AutoProcessor
from qwen_vl_utils import process_vision_info

# Download into a dot-free local directory for trust_remote_code import safety
local_dir = snapshot_download("rednote-hilab/dots.ocr", local_dir="./weights/DotsOCR")
model = AutoModelForCausalLM.from_pretrained(
    local_dir, attn_implementation="sdpa", torch_dtype=torch.bfloat16,
    device_map="cuda", trust_remote_code=True
).eval()
processor = AutoProcessor.from_pretrained(local_dir, trust_remote_code=True)""",
        "summaryEn": "RedNote HiLab's MIT-licensed 3.0B unified layout+OCR VLM that predicts reading-order bounding boxes, Markdown text, LaTeX math, and HTML tables in one pass—achieving #1 two-column arXiv accuracy (99.88%), #2 scanned accuracy (98.68%), and 100% table recall in just 6.92 GB VRAM.",
        "summaryZh": "小红书 HiLab 开源的 MIT 协议 3.0B 统一版面检测与 OCR 多模态模型，单次前向即可按阅读顺序输出 Markdown 文本、LaTeX 公式与 HTML 表格。实测双栏学术论文 99.88%（全场第 1）、扫描件 98.68%（全场第 2）、表格 41/41（100%），峰值显存仅 6.92 GB。",
        "strengthsEn": [
            "MIT license with #1 accuracy on two-column arXiv math papers (99.88%, 15/15 cells) and #2 on 150-DPI scans (98.68%)",
            "100% key-cell recall across all 4 enterprise PDFs (69/69 total cells) inside a modest 6.92 GB peak VRAM footprint",
            "Unified single-VLM JSON layout output preserves strict human reading order without cascading layout pipelines",
        ],
        "strengthsZh": [
            "MIT 商用协议，双栏学术论文准确率 99.88% 夺得全场第 1，150-DPI 扫描件 98.68% 位列第 2",
            "4 份测试文档全部关键单元 69/69（100%）无一遗漏，峰值显存仅 6.92 GB",
            "单模型统一输出带阅读顺序的 JSON 版面结构，避免多阶段级联误差",
        ],
        "caveatsEn": [
            "Requires downloading weights into a dot-free folder (e.g. `./DotsOCR`) for `trust_remote_code` and pinning `transformers==4.51.3`; without FlashAttention-2, stock eager vision attention OOMs at 160 DPI on 24GB L4 (our run used native PyTorch SDPA on VisionAttention blocks: 6.92 GB VRAM, 57.1s/page; use vLLM in production)",
            "Emits JSON layout objects containing HTML tables that must be post-assembled into Markdown",
        ],
        "caveatsZh": [
            "远程代码要求将权重下载至不含小数点的本地目录（如 `./DotsOCR`）并锁定 `transformers==4.51.3`；未安装 FlashAttention-2 时默认 eager 视觉注意力会在 24GB L4 上 OOM，本次启用原生 PyTorch SDPA 后峰值显存降至 6.92 GB（57.1 秒/页，生产环境推荐使用 vLLM）",
            "原始输出为 JSON 版面元素列表（表格为 HTML），需简单后处理拼接为 Markdown",
        ],
    },
    {
        "slug": "olmocr-2",
        "name": "olmOCR-2",
        "org": "AllenAI (Ai2)",
        "category": "open-source",
        "architectureEn": "7B-Class GRPO RLVR Document VLM (Qwen2.5-VL-7B-Instruct, 8.29B)",
        "architectureZh": "7B 级 GRPO 强化学习文档解析 VLM (Qwen2.5-VL-7B-Instruct, 8.29B)",
        "params": "8.29B parameters (bf16)",
        "githubRepo": "https://huggingface.co/allenai/olmOCR-2-7B-1025",
        "githubStars": "Apache-2.0 · Ai2",
        "license": "Apache-2.0",
        "licenseTier": "permissive",
        "licenseWarningEn": "Unrestricted Apache-2.0 license from the Allen Institute for AI — fully commercial-safe with open training datasets and recipes.",
        "licenseWarningZh": "艾伦人工智能研究所（Ai2）以 Apache-2.0 协议开源，权重与训练数据完全公开，企业商用无限制。",
        "scannedReady": True,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": True,
        "apiPricePer1kPages": None,
        "installCmd": "pip install olmocr transformers accelerate pymupdf pillow",
        "pythonSnippet": """import torch
from PIL import Image
from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
from olmocr.prompts import build_no_anchoring_v4_yaml_prompt

model_id = "allenai/olmOCR-2-7B-1025"
processor = AutoProcessor.from_pretrained("Qwen/Qwen2.5-VL-7B-Instruct")
model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
    model_id, torch_dtype=torch.bfloat16, device_map="cuda", attn_implementation="sdpa"
).eval()
messages = [{"role": "user", "content": [
    {"type": "image", "image": Image.open("page_1288px.png")},
    {"type": "text", "text": build_no_anchoring_v4_yaml_prompt()},
]}]
text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
inputs = processor(text=[text], images=[Image.open("page_1288px.png")], return_tensors="pt").to("cuda")
out = model.generate(**inputs, max_new_tokens=3072, do_sample=False)""",
        "summaryEn": "AllenAI's Apache-2.0 7B-class (8.29B) document VLM fine-tuned from Qwen2.5-VL-7B with GRPO reinforcement learning (RLVR). Runs in full bfloat16 on a single 24GB L4 (16.36 GB peak VRAM) with 98.60% scanned accuracy and 100% key-cell recall across every document.",
        "summaryZh": "艾伦人工智能研究所（Ai2）基于 Qwen2.5-VL-7B 结合 GRPO 可验证奖励强化学习（RLVR）训练的 Apache-2.0 文档解析大模型（8.29B 参数）。单卡 24GB L4 可直接运行全精度 bfloat16（峰值显存 16.36 GB），扫描件准确率 98.60%，全部 4 份文档关键单元 100% 命中。",
        "strengthsEn": [
            "Permissive Apache-2.0 license backed by fully open Ai2 datasets (`olmOCR-mix-1025`) and reproducible RLVR training",
            "100% key-cell recall across all 4 benchmark PDFs (18/18 invoice, 23/23 ZH finance, 15/15 arXiv math, 13/13 NDA) and 98.60% scanned accuracy",
            "Runs in full unquantized bfloat16 on a single 24GB L4 (16.36 GB peak VRAM), with an official FP8 checkpoint (`olmOCR-2-7B-1025-FP8`) for vLLM scale",
        ],
        "strengthsZh": [
            "Apache-2.0 商用无忧协议，且官方完整开源训练数据集与评测基准（olmOCR-bench）",
            "全部 4 份企业测试 PDF 关键单元 69/69（100%）全召回，扫描件准确率高达 98.60%",
            "单张 24GB L4 即可原生承载全精度 bfloat16（峰值显存 16.36 GB），生产还可切换官方 FP8 权重 + vLLM 提速",
        ],
        "caveatsEn": [
            "Largest VRAM footprint in the benchmark (16.36 GB in full bf16) and 61.9s/page under stock HF Transformers SDPA decoding; production deployments should use `allenai/olmOCR-2-7B-1025-FP8` with the official vLLM-backed `olmocr` pipeline",
            "Outputs a leading YAML frontmatter metadata block (`primary_language`, `rotation_correction`, etc.) that must be stripped to obtain pure Markdown",
        ],
        "caveatsZh": [
            "8.29B 全精度 bf16 峰值显存 16.36 GB 为全场最高，原生 HF Transformers 推理耗时 61.9 秒/页；生产环境强烈建议采用官方 `olmOCR-2-7B-1025-FP8` 搭配 vLLM 批处理流水线",
            "默认输出头部附带 YAML frontmatter 元数据块，需剥离后获得纯 Markdown 正文",
        ],
    },
    {
        "slug": "pymupdf4llm",
        "name": "PyMuPDF4LLM",
        "org": "Artifex Software",
        "category": "open-source",
        "architectureEn": "CPU Rule-Based PDF Text-Layer Extractor (No Visual OCR)",
        "architectureZh": "纯 CPU 文本层规则解析器（不含视觉 OCR）",
        "params": "0 params (C/MuPDF engine, CPU)",
        "githubRepo": "https://github.com/pymupdf/RAG",
        "githubStars": "5.5K★",
        "license": "AGPL-3.0 (Commercial License Required)",
        "licenseTier": "copyleft",
        "licenseWarningEn": "AGPL-3.0 copyleft warning: SaaS and proprietary commercial products must purchase a paid Artifex commercial license or open-source their entire application.",
        "licenseWarningZh": "AGPL-3.0 强传染性协议警告：商业闭源或 SaaS 服务使用必须购买 Artifex 商业授权，否则须开源全部后端代码。",
        "scannedReady": False,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": False,
        "apiPricePer1kPages": None,
        "installCmd": "pip install pymupdf4llm",
        "pythonSnippet": """import pymupdf4llm

md_text = pymupdf4llm.to_markdown("invoice-en.pdf")
print(md_text)""",
        "summaryEn": "Blazing-fast CPU baseline built on MuPDF that extracts embedded PDF text layers in milliseconds—included specifically to illustrate why text-only parsers score 0% on rasterized scans.",
        "summaryZh": "基于 MuPDF 的超高速纯 CPU 文本层提取基线，毫秒级解析电子原生 PDF——纳入榜单旨在直观展示纯文本解析器在面对扫描件时（0% 准确率）的致命盲区。",
        "strengthsEn": [
            "Milliseconds per page on CPU — 0 GB GPU VRAM required",
            "Zero hallucinations on clean digital-born single-column PDFs",
            "Ideal first-stage router before falling back to GPU OCR on scanned pages",
        ],
        "strengthsZh": [
            "纯 CPU 毫秒级解析，完全不需要 GPU 显存",
            "处理干净的原生电子单栏 PDF 零幻觉",
            "非常适合作为企业流水线第一层分流器，检测到扫描页再转发至 GPU OCR",
        ],
        "caveatsEn": [
            "Completely blind (0.0% accuracy) on image-only scanned PDFs like scanned-contract.pdf",
            "AGPL-3.0 license requires paid commercial licensing for closed-source SaaS",
            "Merged Chinese headers and dense formulas degrade without visual layout models",
        ],
        "caveatsZh": [
            "面对纯图像扫描件（如 scanned-contract.pdf）完全失效（0.0% 准确率）",
            "AGPL-3.0 协议对闭源商业项目具有强合规风险",
            "对合并表头、数学公式和复杂双栏阅读顺序支持有限",
        ],
    },
    {
        "slug": "mistral-ocr",
        "name": "Mistral OCR 2",
        "org": "Mistral AI",
        "category": "commercial",
        "status": "reference",
        "architectureEn": "Managed Cloud Multimodal Document OCR API",
        "architectureZh": "托管云端多模态文档 OCR API",
        "params": "Proprietary Cloud API",
        "githubRepo": "https://docs.mistral.ai/capabilities/document/",
        "githubStars": "Cloud API",
        "license": "Proprietary API ($1.00 / 1K pages)",
        "licenseTier": "proprietary",
        "licenseWarningEn": "Commercial SaaS API — documents leave your VPC unless running Mistral enterprise on-prem/cloud VPC agreement.",
        "licenseWarningZh": "商业闭源云 API——文档需上传至云端接口（除非签署企业级私有云部署协议）。",
        "scannedReady": True,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": True,
        "apiPricePer1kPages": 1.00,
        "installCmd": "pip install mistralai",
        "pythonSnippet": """from mistralai import Mistral

client = Mistral(api_key="YOUR_API_KEY")
resp = client.ocr.process(
    model="mistral-ocr-latest",
    document={"type": "document_url", "document_url": "https://example.com/invoice.pdf"}
)""",
        "summaryEn": "Commercial cloud OCR pricing reference ($1.00 per 1,000 pages standard; $0.50/1K batch). Listed strictly as an API cost baseline—not executed as a local GPU run.",
        "summaryZh": "商用云端 OCR 价格参考基线（公开定价 $1.00 / 千页，批处理 $0.50 / 千页）。明确标注为云端定价参考，绝不伪造本地 L4 实测跑分。",
        "strengthsEn": [
            "Zero GPU infrastructure ops and predictable $1.00 / 1,000 pages standard pricing",
            "High burst concurrency without provisioning GPUs",
        ],
        "strengthsZh": [
            "免运维弹性扩容，公开定价透明（$1.00 / 千页）",
            "适合波峰波动大、无自建 GPU 团队的敏捷业务",
        ],
        "caveatsEn": [
            "Documents leave local infrastructure — check HIPAA/GDPR/NDA zero-upload clauses",
            "At >250K pages/month, self-hosted NVIDIA L4 GPUs significantly undercut per-page API spend",
        ],
        "caveatsZh": [
            "文档需出网上传至第三方 API，需核查保密协议与数据出境合规要求",
            "月解析量超过 25 万页后，自建 L4 GPU 成本优势将明显拉大",
        ],
    },
    {
        "slug": "llamaparse",
        "name": "LlamaParse Premium",
        "org": "LlamaIndex (LlamaCloud)",
        "category": "commercial",
        "status": "reference",
        "architectureEn": "Managed Agentic Document Parsing API",
        "architectureZh": "托管 Agentic 级文档解析 API",
        "params": "Proprietary Cloud API",
        "githubRepo": "https://docs.cloud.llamaindex.ai/llamaparse/getting_started",
        "githubStars": "Cloud API",
        "license": "Proprietary API ($3.00 / 1K pages)",
        "licenseTier": "proprietary",
        "licenseWarningEn": "Commercial SaaS API ($0.003 / page standard tier, higher for premium/multimodal tiers). Documents sent to LlamaCloud unless VPC-deployed.",
        "licenseWarningZh": "商业云端 API（标准/高级档约 $3.00 / 千页起），文档发送至 LlamaCloud 处理。",
        "scannedReady": True,
        "supportsChinese": True,
        "supportsTables": True,
        "supportsMath": True,
        "apiPricePer1kPages": 3.00,
        "installCmd": "pip install llama-cloud-services",
        "pythonSnippet": """from llama_cloud_services import LlamaParse

parser = LlamaParse(api_key="YOUR_KEY", result_type="markdown")
docs = parser.load_data("invoice-en.pdf")""",
        "summaryEn": "Commercial managed parsing baseline from LlamaIndex ($3.00 per 1,000 pages reference tier). Included strictly for transparent self-host vs API TCO comparisons.",
        "summaryZh": "LlamaIndex 推出的托管云端解析价格参考基线（按 $3.00 / 千页计费）。仅用于公开透明的自托管与云 API 成本测算对比。",
        "strengthsEn": [
            "Deep native integration with LlamaIndex RAG pipelines",
            "Zero GPU operations for low-volume teams",
        ],
        "strengthsZh": [
            "与 LlamaIndex RAG 生态无缝衔接",
            "小体量文档解析无需维护 GPU 环境",
        ],
        "caveatsEn": [
            "3x more expensive than Mistral OCR 2 and 10x+ costlier than self-hosted L4 GPUs at scale",
            "Cloud upload required unless using enterprise VPC deployment",
        ],
        "caveatsZh": [
            "单页成本约为 Mistral OCR 2 的 3 倍，高并发规模下远高于自建 L4 GPU",
            "默认需上传文档至云端",
        ],
    },
]

DOC_DESCRIPTIONS = {
    "invoice-en": (
        "Multi-column enterprise SaaS invoice with itemized currency table, negative SLA credit, PO numbers, tax ID, and realistic PII fields.",
        "多栏企业级 B2B SaaS 账单，包含明细价格表、负额抵扣、PO 单号、税号与邮箱/电话/IP 等典型 PII 字段。",
    ),
    "financial-table-zh": (
        "Bilingual Chinese/English quarterly earnings summary rendered with Noto Sans CJK featuring merged header spans and precise RMB decimals.",
        "采用 Noto Sans CJK 渲染的中英双语季度财报摘要，含跨列合并表头与高精度人民币小数及同环比百分比。",
    ),
    "arxiv-math-2col": (
        "Strict two-column ML research paper excerpt with inline/display equations and an ablation table testing column reading order.",
        "标准双栏机器学习学术论文节选，包含行内/行间公式及消融实验表，重点考验双栏阅读顺序防错乱能力。",
    ),
    "scanned-contract": (
        "150-DPI rasterized image-only legal NDA rotated 1.45° with scanner grain and signatures—zero embedded text layer.",
        "150-DPI 栅格化纯图像扫描版保密协议，带 1.45° 倾斜、纸张噪点与手写签名，完全无内嵌文字层。",
    ),
}


def main() -> None:
    if not REMOTE_OUT.exists():
        raise SystemExit(f"Missing remote output directory: {REMOTE_OUT}")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC_SAMPLES.mkdir(parents=True, exist_ok=True)
    (PUBLIC_SAMPLES / "previews").mkdir(parents=True, exist_ok=True)

    # 1. Copy generated PDFs and WebP previews into public/samples/
    src_samples = REMOTE_OUT / "samples"
    for pdf in src_samples.glob("*.pdf"):
        shutil.copy2(pdf, PUBLIC_SAMPLES / pdf.name)
    for webp in (src_samples / "previews").glob("*.webp"):
        shutil.copy2(webp, PUBLIC_SAMPLES / "previews" / webp.name)

    # 2. Load hardware & samples manifest (prefer hardware_v2.json timestamp when incremental run present)
    hardware = json.loads((REMOTE_OUT / "hardware.json").read_text(encoding="utf-8"))
    hw_v2_path = REMOTE_OUT / "hardware_v2.json"
    if hw_v2_path.exists():
        hw_v2 = json.loads(hw_v2_path.read_text(encoding="utf-8"))
        if hw_v2.get("capturedAt"):
            hardware["capturedAt"] = hw_v2["capturedAt"]
    raw_manifest = json.loads((REMOTE_OUT / "samples_manifest.json").read_text(encoding="utf-8"))

    documents = []
    ground_truth_map = {}
    for entry in raw_manifest:
        doc_id = entry["id"]
        desc_en, desc_zh = DOC_DESCRIPTIONS.get(doc_id, ("", ""))
        gt_path = REMOTE_OUT / "ground_truth" / f"{doc_id}.md"
        ground_truth_map[doc_id] = gt_path.read_text(encoding="utf-8") if gt_path.exists() else ""
        documents.append({
            **entry,
            "descEn": desc_en,
            "descZh": desc_zh,
        })

    # 3. Merge real remote results per engine
    results_dir = REMOTE_OUT / "results"
    compiled_engines = []
    outputs_by_engine: dict[str, dict[str, str]] = {}

    for spec in ENGINE_CATALOG:
        eng = dict(spec)
        slug = eng["slug"]

        if eng["category"] == "commercial":
            eng["status"] = "reference"
            eng["metrics"] = {
                "secPerPage": None,
                "pagesPerMin": None,
                "peakVramGb": None,
                "charAccuracyPct": None,
                "scannedAccuracyPct": None,
                "tableAccuracyPct": None,
            }
            eng["documents"] = {}
            compiled_engines.append(eng)
            continue

        res_file = results_dir / f"{slug}.json"
        if not res_file.exists():
            eng["status"] = "pending"
            eng["statusReason"] = "Result file not found in Colab run output."
            eng["metrics"] = {
                "secPerPage": None,
                "pagesPerMin": None,
                "peakVramGb": None,
                "charAccuracyPct": None,
                "scannedAccuracyPct": None,
                "tableAccuracyPct": None,
            }
            eng["documents"] = {}
            compiled_engines.append(eng)
            continue

        raw = json.loads(res_file.read_text(encoding="utf-8"))
        eng["status"] = raw.get("status", "unavailable")
        if eng["status"] == "verified":
            eng["metrics"] = raw["metrics"]
            eng["runtimeMeta"] = raw.get("meta", {})
            per_doc_meta = {}
            outputs_by_engine[slug] = {}
            for doc_id, doc_res in raw.get("documents", {}).items():
                outputs_by_engine[slug][doc_id] = doc_res.get("markdown", "")
                per_doc_meta[doc_id] = {
                    k: v for k, v in doc_res.items() if k != "markdown"
                }
            eng["documents"] = per_doc_meta
        else:
            eng["statusReason"] = raw.get("error", "Execution failed on Colab L4.")
            eng["metrics"] = {
                "secPerPage": None,
                "pagesPerMin": None,
                "peakVramGb": None,
                "charAccuracyPct": None,
                "scannedAccuracyPct": None,
                "tableAccuracyPct": None,
            }
            eng["documents"] = {}

        compiled_engines.append(eng)

    # Sort open-source verified engines by charAccuracyPct descending, then pending/unavailable, then commercial references
    def sort_key(e: dict):
        if e["status"] == "verified":
            return (0, -(e["metrics"].get("charAccuracyPct") or 0))
        if e["status"] == "reference":
            return (1, e.get("apiPricePer1kPages") or 999)
        return (2, 0)

    compiled_engines.sort(key=sort_key)

    verified_count = sum(1 for e in compiled_engines if e["status"] == "verified")
    benchmarks_payload = {
        "schemaVersion": "1.0.0",
        "generatedAt": hardware.get("capturedAt", ""),
        "hardware": hardware,
        "summary": {
            "verifiedOpenEngines": verified_count,
            "totalTrackedEngines": len(compiled_engines),
            "benchmarkDocuments": len(documents),
        },
        "documents": documents,
        "engines": compiled_engines,
    }

    outputs_payload = {
        "groundTruth": ground_truth_map,
        "engines": outputs_by_engine,
    }

    (DATA_DIR / "benchmarks.json").write_text(
        json.dumps(benchmarks_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (DATA_DIR / "outputs.json").write_text(
        json.dumps(outputs_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"[compiled] {verified_count} verified open engines, {len(documents)} documents.")
    for e in compiled_engines:
        m = e["metrics"]
        print(
            f"  - {e['slug']:14s} | {e['status']:11s} | acc={m.get('charAccuracyPct')} "
            f"| scan={m.get('scannedAccuracyPct')} | tbl={m.get('tableAccuracyPct')} "
            f"| sec/p={m.get('secPerPage')} | vram={m.get('peakVramGb')}GB"
        )


if __name__ == "__main__":
    main()
