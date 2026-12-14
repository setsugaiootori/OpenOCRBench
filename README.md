# OpenOCRBench

**Open-source document OCR & PDF-to-Markdown benchmark measured on uniform NVIDIA L4 (24 GB) hardware.**

Live bilingual leaderboard, side-by-side PDF/Markdown diff inspector, and zero-upload client-side PDF text extractor:  
👉 **https://ocr.openbench.cv/** ([中文版](https://ocr.openbench.cv/zh/))

Sister benchmark for open-weight TTS, Voice Cloning & ASR:  
👉 **[OpenVoiceBench](https://openbench.cv/)** ([GitHub](https://github.com/setsugaiootori/OpenVoiceBench))

## What's Inside

- **10 Benchmarked OCR & Document Parsing Engines**: Docling, MinerU, PaddleOCR-VL, GLM-OCR, DeepSeek-OCR, olmOCR-2, Chandra 2, dots.ocr, Marker, and Mistral OCR 2 (reference commercial baseline).
- **Reproducible Synthetic Benchmark Suite (`public/samples/` & `pipeline/`)**: MIT-licensed multilingual, multi-column, dense table, mathematical formula, and scanned-document test PDFs.
- **Side-by-Side PDF ↔ Markdown Diff Inspector**: Inspect exact table, LaTeX, and reading-order fidelity across engines directly in the browser.
- **Zero-Upload Client-Side PDF Tool (`/tool`)**: Extracts embedded PDF text to Markdown 100% locally via `pdfjs-dist` with zero cloud upload.

## Local Development

```bash
npm install
npm run dev
```

## Build & Check

```bash
npm run check
npm run build
```

## Private Deployment, Custom Evals & Sponsorship

Need air-gapped self-hosted OCR deployment (L4 / 4090 / A100), custom evaluation on proprietary invoices/contracts/papers, or vendor sponsorship?  
Reach out at **contact@openbench.cv**.

## License

MIT License — see [LICENSE](./LICENSE).
