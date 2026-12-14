#!/usr/bin/env python3
"""
Single-engine isolated benchmark worker for OpenOCRBench on NVIDIA L4 GPU.

Supported engines:
  - pymupdf4llm
  - docling
  - marker
  - mineru
  - glm-ocr
  - deepseek-ocr

Usage:
  python3 benchmark_worker.py --engine docling --samples-dir /content/bench_samples --out-json /content/out/results/docling.json
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

from score_metrics import compute_char_accuracy, compute_key_cell_recall


class GpuMonitor:
    """Poll nvidia-smi in a background thread to measure true peak GPU memory (GB)."""

    def __init__(self, interval: float = 0.15) -> None:
        self.interval = interval
        self._stop = threading.Event()
        self.peak_mb = 0.0
        self.baseline_mb = 0.0
        self._thread: threading.Thread | None = None

    @staticmethod
    def _query_mb() -> float:
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=2,
            ).strip()
            vals = [float(line.strip()) for line in out.splitlines() if line.strip()]
            return vals[0] if vals else 0.0
        except Exception:
            return 0.0

    def start(self) -> None:
        self.baseline_mb = self._query_mb()
        self.peak_mb = self.baseline_mb
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            val = self._query_mb()
            if val > self.peak_mb:
                self.peak_mb = val
            self._stop.wait(self.interval)

    def stop(self) -> float:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
        val = self._query_mb()
        if val > self.peak_mb:
            self.peak_mb = val
        # Total peak VRAM used on the dedicated GPU in GB
        return round(self.peak_mb / 1024.0, 2)


def get_torch_peak_gb() -> float:
    try:
        import torch
        if torch.cuda.is_available():
            alloc = torch.cuda.max_memory_allocated() / (1024 ** 3)
            resv = torch.cuda.max_memory_reserved() / (1024 ** 3)
            return round(max(alloc, resv), 2)
    except Exception:
        pass
    return 0.0


def render_pdf_to_pngs(pdf_path: Path, out_dir: Path, dpi: int = 160) -> list[Path]:
    import fitz
    doc = fitz.open(str(pdf_path))
    pngs: list[Path] = []
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=dpi, alpha=False)
        p = out_dir / f"{pdf_path.stem}_p{i+1}.png"
        pix.save(str(p))
        pngs.append(p)
    doc.close()
    return pngs


def run_pymupdf4llm(docs: list[dict], samples_dir: Path) -> tuple[dict[str, dict], float, dict]:
    import pymupdf4llm
    import fitz

    # Run PyMuPDF4LLM in pure text-layer mode (use_ocr=False disables external Tesseract OCR fallback)
    # so it serves as an honest ultra-fast CPU text-layer baseline.
    extra_kwargs = {"use_ocr": False}
    try:
        _ = pymupdf4llm.to_markdown(str(samples_dir / "samples" / docs[0]["filename"]), **extra_kwargs)
    except TypeError:
        extra_kwargs = {}
        _ = pymupdf4llm.to_markdown(str(samples_dir / "samples" / docs[0]["filename"]))

    meta = {
        "packageVersion": getattr(pymupdf4llm, "__version__", "unknown"),
        "pymupdfVersion": fitz.VersionBind,
        "mode": "pure-text-layer (use_ocr=False)" if extra_kwargs else "default",
    }

    per_doc: dict[str, dict] = {}
    for d in docs:
        pdf_path = samples_dir / "samples" / d["filename"]
        # Run 3 iterations for stable sub-second timing
        iters = 3
        t0 = time.perf_counter()
        md = ""
        for _ in range(iters):
            md = pymupdf4llm.to_markdown(str(pdf_path), **extra_kwargs)
        elapsed = (time.perf_counter() - t0) / iters
        per_doc[d["id"]] = {"markdown": md, "sec": round(elapsed, 4)}
        print(f"[pymupdf4llm] {d['id']}: {elapsed:.4f}s, {len(md)} chars", flush=True)
    return per_doc, 0.0, meta


def run_docling(docs: list[dict], samples_dir: Path) -> tuple[dict[str, dict], float, dict]:
    import importlib.metadata
    import torch
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    ver = importlib.metadata.version("docling")
    pipe_opts = PdfPipelineOptions()
    pipe_opts.do_ocr = True
    pipe_opts.do_table_structure = True
    pipe_opts.accelerator_options = AcceleratorOptions(
        num_threads=4,
        device=AcceleratorDevice.CUDA if torch.cuda.is_available() else AcceleratorDevice.CPU,
    )
    # Try RapidOCR or EasyOCR with en + ch_sim if available
    ocr_backend = "default"
    try:
        from docling.datamodel.pipeline_options import RapidOcrOptions
        pipe_opts.ocr_options = RapidOcrOptions()
        ocr_backend = "rapidocr"
    except Exception:
        try:
            from docling.datamodel.pipeline_options import EasyOcrOptions
            pipe_opts.ocr_options = EasyOcrOptions(lang=["en", "ch_sim"])
            ocr_backend = "easyocr"
        except Exception:
            pass

    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipe_opts)}
    )

    # Warmup on invoice-en + scanned-contract (fallback to default OCR options if RapidOCR backend missing)
    print(f"[docling] Running warmup pass (ocr={ocr_backend})...", flush=True)
    try:
        _ = converter.convert(str(samples_dir / "samples" / docs[0]["filename"]))
        _ = converter.convert(str(samples_dir / "samples" / "scanned-contract.pdf"))
    except Exception as exc:
        print(f"[docling] OCR backend {ocr_backend} failed ({exc}), falling back to default Docling pipeline...", flush=True)
        pipe_opts = PdfPipelineOptions()
        pipe_opts.do_ocr = True
        pipe_opts.do_table_structure = True
        pipe_opts.accelerator_options = AcceleratorOptions(
            num_threads=4,
            device=AcceleratorDevice.CUDA if torch.cuda.is_available() else AcceleratorDevice.CPU,
        )
        ocr_backend = "default-fallback"
        converter = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipe_opts)}
        )
        _ = converter.convert(str(samples_dir / "samples" / docs[0]["filename"]))
        _ = converter.convert(str(samples_dir / "samples" / "scanned-contract.pdf"))
    if torch.cuda.is_available():
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()

    per_doc: dict[str, dict] = {}
    for d in docs:
        pdf_path = samples_dir / "samples" / d["filename"]
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        t0 = time.perf_counter()
        res = converter.convert(str(pdf_path))
        md = res.document.export_to_markdown()
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        elapsed = time.perf_counter() - t0
        per_doc[d["id"]] = {"markdown": md, "sec": round(elapsed, 4)}
        print(f"[docling] {d['id']}: {elapsed:.2f}s, {len(md)} chars", flush=True)

    meta = {"packageVersion": ver, "ocrBackend": ocr_backend, "device": "cuda" if torch.cuda.is_available() else "cpu"}
    return per_doc, get_torch_peak_gb(), meta


def run_marker(docs: list[dict], samples_dir: Path) -> tuple[dict[str, dict], float, dict]:
    import importlib.metadata
    import torch
    from marker.converters.pdf import PdfConverter
    from marker.models import create_model_dict
    from marker.output import text_from_rendered

    ver = importlib.metadata.version("marker-pdf")
    print(f"[marker] Loading models (marker-pdf {ver})...", flush=True)
    artifact_dict = create_model_dict()
    converter = PdfConverter(artifact_dict=artifact_dict)

    # Warmup
    print("[marker] Running warmup pass...", flush=True)
    _ = converter(str(samples_dir / "samples" / docs[0]["filename"]))
    if torch.cuda.is_available():
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()

    per_doc: dict[str, dict] = {}
    for d in docs:
        pdf_path = samples_dir / "samples" / d["filename"]
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        t0 = time.perf_counter()
        rendered = converter(str(pdf_path))
        md, _, _ = text_from_rendered(rendered)
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        elapsed = time.perf_counter() - t0
        per_doc[d["id"]] = {"markdown": md, "sec": round(elapsed, 4)}
        print(f"[marker] {d['id']}: {elapsed:.2f}s, {len(md)} chars", flush=True)

    meta = {"packageVersion": ver, "device": "cuda" if torch.cuda.is_available() else "cpu"}
    return per_doc, get_torch_peak_gb(), meta


def run_mineru(docs: list[dict], samples_dir: Path) -> tuple[dict[str, dict], float, dict]:
    import importlib.metadata

    ver = "unknown"
    for pkg in ("mineru", "magic-pdf"):
        try:
            ver = importlib.metadata.version(pkg)
            break
        except Exception:
            pass

    # Detect available CLI: prefer mineru-kit (MinerU 4.x stateless CLI), fallback to mineru
    cli_bin = shutil.which("mineru-kit") or shutil.which("mineru")
    if not cli_bin:
        raise RuntimeError("Neither `mineru-kit` nor `mineru` CLI found on PATH")
    cli_name = Path(cli_bin).name
    print(f"[mineru] Using CLI {cli_bin} (version {ver})", flush=True)

    help_out = subprocess.run([cli_bin, "--help"], capture_output=True, text=True).stdout
    parse_help = ""
    if "parse" in help_out:
        parse_help = subprocess.run([cli_bin, "parse", "--help"], capture_output=True, text=True).stdout
        print(f"[mineru] `{cli_name} parse --help` preview:\n{parse_help[:600]}", flush=True)

    def invoke_one(pdf_path: Path, out_dir: Path) -> tuple[str, float]:
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_md_target = out_dir / f"{pdf_path.stem}.md"
        if cli_name == "mineru-kit" or "parse" in help_out:
            cmd = [cli_bin, "parse", str(pdf_path), "-o", str(out_md_target)]
            if "--tier" in parse_help:
                cmd += ["--tier", "standard"]
        else:
            # MinerU 2.x legacy CLI
            cmd = [cli_bin, "-p", str(pdf_path), "-o", str(out_dir)]
            if "-b" in help_out or "--backend" in help_out:
                cmd += ["-b", "pipeline"]
            if "-d" in help_out or "--device" in help_out:
                cmd += ["-d", "cuda"]
        env = os.environ.copy()
        env["MINERU_MODEL_SOURCE"] = "huggingface"
        t0 = time.perf_counter()
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
        elapsed = time.perf_counter() - t0
        if proc.returncode != 0:
            # If -o expects a directory rather than .md path, retry with out_dir
            if cli_name == "mineru-kit" or "parse" in help_out:
                cmd2 = [cli_bin, "parse", str(pdf_path), "-o", str(out_dir)]
                t0 = time.perf_counter()
                proc2 = subprocess.run(cmd2, capture_output=True, text=True, env=env)
                elapsed = time.perf_counter() - t0
                if proc2.returncode == 0:
                    proc = proc2
                else:
                    raise RuntimeError(
                        f"MinerU failed (rc={proc.returncode} / {proc2.returncode}):\n"
                        f"CMD1 ERR: {proc.stderr[-600:]}\nCMD2 ERR: {proc2.stderr[-600:]}"
                    )
            else:
                raise RuntimeError(f"MinerU failed (rc={proc.returncode}):\nSTDOUT: {proc.stdout[-800:]}\nSTDERR: {proc.stderr[-1200:]}")
        if out_md_target.exists() and out_md_target.is_file():
            return out_md_target.read_text(encoding="utf-8", errors="replace"), elapsed
        md_files = sorted(out_dir.rglob("*.md"))
        if not md_files:
            # Some MinerU 4.x commands print markdown directly to stdout
            if len(proc.stdout.strip()) > 80:
                return proc.stdout.strip(), elapsed
            raise RuntimeError(f"MinerU produced no .md files in {out_dir}. STDOUT: {proc.stdout[-500:]}")
        best = md_files[0]
        for f in md_files:
            if pdf_path.stem in f.stem:
                best = f
                break
        return best.read_text(encoding="utf-8", errors="replace"), elapsed

    work_dir = Path(tempfile.mkdtemp(prefix="mineru_bench_"))
    try:
        # Warmup pass (also downloads model weights before timing!)
        print("[mineru] Running warmup pass (downloading weights if needed)...", flush=True)
        _, warm_t = invoke_one(samples_dir / "samples" / docs[0]["filename"], work_dir / "warmup")
        print(f"[mineru] Warmup done in {warm_t:.2f}s", flush=True)

        # Now try direct Python API if MinerU 2.x provides in-process runner (avoids per-file CLI startup overhead!)
        # Wait: let's benchmark batch execution of all 4 PDFs in one directory if CLI supports dir input, OR per-file + note!
        # Actually, MinerU `mineru -p <dir> -o <out>` loads the models ONCE in memory and processes all 4 PDFs cleanly!
        # Let's check if MinerU Python API `mineru.cli.common.do_parse` exists so we get exact per-document warm times with models preloaded!
        per_doc: dict[str, dict] = {}
        used_in_process = False
        try:
            from mineru.cli.common import do_parse, read_fn
            os.environ["MINERU_MODEL_SOURCE"] = "huggingface"
            print("[mineru] Using in-process mineru.cli.common.do_parse for warm per-doc timing!", flush=True)
            # Warm one doc in-process so singleton models are resident in VRAM
            w_bytes = read_fn(samples_dir / "samples" / docs[0]["filename"])
            do_parse(
                output_dir=str(work_dir / "inproc_warm"),
                pdf_file_names=[docs[0]["id"]],
                pdf_bytes_list=[w_bytes],
                p_lang_list=["en"],
                backend="pipeline",
                parse_method="auto",
                formula_enable=True,
                table_enable=True,
                f_dump_md=True,
                f_dump_middle_json=False,
                f_dump_model_output=False,
                f_dump_orig_pdf=False,
                f_dump_content_list=False,
                f_draw_layout_bbox=False,
                f_draw_span_bbox=False,
            )
            import torch
            if torch.cuda.is_available():
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()

            for d in docs:
                pdf_path = samples_dir / "samples" / d["filename"]
                pdf_bytes = read_fn(pdf_path)
                out_sub = work_dir / f"inproc_{d['id']}"
                p_lang = "ch" if d["language"] == "zh" else "en"
                if torch.cuda.is_available():
                    torch.cuda.synchronize()
                t0 = time.perf_counter()
                do_parse(
                    output_dir=str(out_sub),
                    pdf_file_names=[d["id"]],
                    pdf_bytes_list=[pdf_bytes],
                    p_lang_list=[p_lang],
                    backend="pipeline",
                    parse_method="auto",
                    formula_enable=True,
                    table_enable=True,
                    f_dump_md=True,
                    f_dump_middle_json=False,
                    f_dump_model_output=False,
                    f_dump_orig_pdf=False,
                    f_dump_content_list=False,
                    f_draw_layout_bbox=False,
                    f_draw_span_bbox=False,
                )
                if torch.cuda.is_available():
                    torch.cuda.synchronize()
                elapsed = time.perf_counter() - t0
                md_files = sorted(out_sub.rglob("*.md"))
                md = md_files[0].read_text(encoding="utf-8", errors="replace") if md_files else ""
                per_doc[d["id"]] = {"markdown": md, "sec": round(elapsed, 4)}
                print(f"[mineru] (in-proc) {d['id']}: {elapsed:.2f}s, {len(md)} chars", flush=True)
            used_in_process = True
        except Exception as exc:
            print(f"[mineru] In-process API not available ({exc}), falling back to CLI per-doc...", flush=True)

        if not used_in_process:
            for d in docs:
                pdf_path = samples_dir / "samples" / d["filename"]
                md, elapsed = invoke_one(pdf_path, work_dir / f"cli_{d['id']}")
                per_doc[d["id"]] = {"markdown": md, "sec": round(elapsed, 4)}
                print(f"[mineru] (cli) {d['id']}: {elapsed:.2f}s, {len(md)} chars", flush=True)

        meta = {"packageVersion": ver, "cli": cli_name, "inProcess": used_in_process}
        return per_doc, get_torch_peak_gb(), meta
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def run_glm_ocr(docs: list[dict], samples_dir: Path) -> tuple[dict[str, dict], float, dict]:
    import importlib.metadata
    import torch
    from PIL import Image
    from transformers import AutoModelForImageTextToText, AutoProcessor

    model_id = "zai-org/GLM-OCR"
    t_ver = importlib.metadata.version("transformers")
    print(f"[glm-ocr] Loading {model_id} (transformers {t_ver})...", flush=True)

    processor = AutoProcessor.from_pretrained(model_id, trust_remote_code=True)
    try:
        from transformers import GlmOcrForConditionalGeneration
        model_cls = GlmOcrForConditionalGeneration
    except ImportError:
        model_cls = AutoModelForImageTextToText
    model = model_cls.from_pretrained(
        model_id,
        torch_dtype=torch.bfloat16,
        device_map="cuda",
        trust_remote_code=True,
    )
    model.eval()

    work_dir = Path(tempfile.mkdtemp(prefix="glm_ocr_"))

    def infer_image(img_path: Path) -> str:
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "url": str(img_path)},
                    {"type": "text", "text": "Text Recognition:"},
                ],
            }
        ]
        try:
            inputs = processor.apply_chat_template(
                messages,
                tokenize=True,
                add_generation_prompt=True,
                return_dict=True,
                return_tensors="pt",
            ).to(model.device)
        except Exception:
            # Fallback using PIL Image directly
            img = Image.open(img_path).convert("RGB")
            msgs2 = [
                {
                    "role": "user",
                    "content": [
                        {"type": "image", "image": img},
                        {"type": "text", "text": "Text Recognition:"},
                    ],
                }
            ]
            text_prompt = processor.apply_chat_template(msgs2, tokenize=False, add_generation_prompt=True)
            inputs = processor(text=[text_prompt], images=[img], return_tensors="pt").to(model.device)

        inputs.pop("token_type_ids", None)
        with torch.inference_mode():
            gen_ids = model.generate(
                **inputs,
                max_new_tokens=4096,
                do_sample=False,
            )
        prompt_len = inputs["input_ids"].shape[1]
        out_text = processor.decode(gen_ids[0][prompt_len:], skip_special_tokens=True)
        return out_text.strip()

    try:
        # Warmup
        print("[glm-ocr] Running warmup pass...", flush=True)
        warm_pngs = render_pdf_to_pngs(samples_dir / "samples" / docs[0]["filename"], work_dir, dpi=160)
        _ = infer_image(warm_pngs[0])
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()

        per_doc: dict[str, dict] = {}
        for d in docs:
            pdf_path = samples_dir / "samples" / d["filename"]
            torch.cuda.synchronize()
            t0 = time.perf_counter()
            pngs = render_pdf_to_pngs(pdf_path, work_dir, dpi=160)
            pages_md = [infer_image(p) for p in pngs]
            torch.cuda.synchronize()
            elapsed = time.perf_counter() - t0
            md = "\n\n".join(pages_md)
            per_doc[d["id"]] = {"markdown": md, "sec": round(elapsed, 4)}
            print(f"[glm-ocr] {d['id']}: {elapsed:.2f}s, {len(md)} chars", flush=True)

        meta = {"modelId": model_id, "transformersVersion": t_ver, "dtype": "bfloat16", "renderDpi": 160}
        return per_doc, get_torch_peak_gb(), meta
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def run_deepseek_ocr(docs: list[dict], samples_dir: Path) -> tuple[dict[str, dict], float, dict]:
    import importlib.metadata
    import torch
    from transformers import AutoModel, AutoTokenizer

    # Prefer DeepSeek-OCR-2 if available, else DeepSeek-OCR
    t_ver = importlib.metadata.version("transformers")
    candidates = ["deepseek-ai/DeepSeek-OCR-2", "deepseek-ai/DeepSeek-OCR"]
    selected_id = None
    model = None
    tokenizer = None
    load_errors = []

    for mid in candidates:
        try:
            print(f"[deepseek-ocr] Trying {mid} (transformers {t_ver})...", flush=True)
            tokenizer = AutoTokenizer.from_pretrained(mid, trust_remote_code=True)
            # Try sdpa / eager first so flash-attn build is not required
            for attn_impl in ("flash_attention_2", "sdpa", "eager"):
                try:
                    kwargs = {"trust_remote_code": True, "use_safetensors": True}
                    if attn_impl == "flash_attention_2":
                        import flash_attn  # noqa: F401
                        kwargs["_attn_implementation"] = "flash_attention_2"
                    else:
                        kwargs["_attn_implementation"] = attn_impl
                    model = AutoModel.from_pretrained(mid, **kwargs)
                    model = model.eval().cuda().to(torch.bfloat16)
                    selected_id = mid
                    print(f"[deepseek-ocr] Loaded {mid} with attn={attn_impl}", flush=True)
                    break
                except Exception as inner_exc:
                    print(f"[deepseek-ocr] {mid} attn={attn_impl} failed: {inner_exc}", flush=True)
                    model = None
            if model is not None:
                break
        except Exception as exc:
            load_errors.append(f"{mid}: {exc}")

    if model is None or tokenizer is None or selected_id is None:
        raise RuntimeError(f"Could not load DeepSeek-OCR model: {'; '.join(load_errors)}")

    work_dir = Path(tempfile.mkdtemp(prefix="deepseek_ocr_"))

    def clean_grounding(raw: str) -> str:
        # Remove <|det|>[[...]]<|/det|> and <|ref|> tags while keeping clean markdown
        s = re.sub(r"<\|det\|>.*?<\|/det\|>", "", raw, flags=re.S)
        s = re.sub(r"<\|ref\|>(.*?)<\|/ref\|>", "", s, flags=re.S)
        # Wait: sometimes DeepSeek puts the label inside <|ref|>text<|/ref|><|det|>[[...]]<|/det|>\nActual content
        # Check if stripping ref leaves content; if not, keep inner text
        if len(s.strip()) < 40 and len(raw.strip()) > 60:
            s = re.sub(r"<\|det\|>.*?<\|/det\|>", "", raw, flags=re.S)
            s = re.sub(r"<\|/?ref\|>", "", s)
        return re.sub(r"\n{3,}", "\n\n", s).strip()

    def infer_image(img_path: Path, tag: str) -> str:
        import inspect
        out_sub = work_dir / f"res_{tag}"
        out_sub.mkdir(parents=True, exist_ok=True)
        prompt = "<image>\n<|grounding|>Convert the document to markdown. "
        candidate_kwargs = {
            "prompt": prompt,
            "image_file": str(img_path),
            "output_path": str(out_sub),
            "base_size": 1024,
            "image_size": 768 if "OCR-2" in selected_id else 640,
            "crop_mode": True,
            "save_results": True,
            "test_compress": False,
            "eval_mode": True,
        }
        sig = inspect.signature(model.infer)
        has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
        if not has_varkw:
            candidate_kwargs = {k: v for k, v in candidate_kwargs.items() if k in sig.parameters}
        res = model.infer(tokenizer, **candidate_kwargs)
        # model.infer may return the text directly or write result.mmd
        if isinstance(res, str) and res.strip():
            return clean_grounding(res)
        for mmd in sorted(out_sub.rglob("*.mmd")) + sorted(out_sub.rglob("*.md")):
            txt = mmd.read_text(encoding="utf-8", errors="replace").strip()
            if txt:
                return clean_grounding(txt)
        return str(res or "").strip()

    try:
        print("[deepseek-ocr] Running warmup pass...", flush=True)
        warm_pngs = render_pdf_to_pngs(samples_dir / "samples" / docs[0]["filename"], work_dir, dpi=160)
        _ = infer_image(warm_pngs[0], "warmup")
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()

        per_doc: dict[str, dict] = {}
        for d in docs:
            pdf_path = samples_dir / "samples" / d["filename"]
            torch.cuda.synchronize()
            t0 = time.perf_counter()
            pngs = render_pdf_to_pngs(pdf_path, work_dir, dpi=160)
            pages_md = [infer_image(p, f"{d['id']}_{i}") for i, p in enumerate(pngs)]
            torch.cuda.synchronize()
            elapsed = time.perf_counter() - t0
            md = "\n\n".join(pages_md)
            per_doc[d["id"]] = {"markdown": md, "sec": round(elapsed, 4)}
            print(f"[deepseek-ocr] {d['id']}: {elapsed:.2f}s, {len(md)} chars", flush=True)

        meta = {"modelId": selected_id, "transformersVersion": t_ver, "dtype": "bfloat16", "renderDpi": 160}
        return per_doc, get_torch_peak_gb(), meta
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", required=True, choices=["pymupdf4llm", "docling", "marker", "mineru", "glm-ocr", "deepseek-ocr"])
    parser.add_argument("--samples-dir", required=True)
    parser.add_argument("--out-json", required=True)
    args = parser.parse_args()

    samples_dir = Path(args.samples_dir)
    manifest = json.loads((samples_dir / "samples_manifest.json").read_text(encoding="utf-8"))
    gt_map = {
        d["id"]: (samples_dir / "ground_truth" / f"{d['id']}.md").read_text(encoding="utf-8")
        for d in manifest
    }

    gpu_mon = GpuMonitor()
    gpu_mon.start()

    runners = {
        "pymupdf4llm": run_pymupdf4llm,
        "docling": run_docling,
        "marker": run_marker,
        "mineru": run_mineru,
        "glm-ocr": run_glm_ocr,
        "deepseek-ocr": run_deepseek_ocr,
    }

    result: dict = {
        "engine": args.engine,
        "status": "pending",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }

    try:
        per_doc_raw, torch_peak_gb, meta = runners[args.engine](manifest, samples_dir)
        nv_peak_gb = gpu_mon.stop()
        peak_vram_gb = 0.0 if args.engine == "pymupdf4llm" else round(max(torch_peak_gb, nv_peak_gb), 2)

        per_doc_scored = {}
        total_sec = 0.0
        total_pages = 0
        accs = []
        table_matched = 0
        table_total = 0
        scanned_acc = 0.0

        for d in manifest:
            doc_id = d["id"]
            raw = per_doc_raw[doc_id]
            md = raw["markdown"]
            sec = float(raw["sec"])
            pages = int(d.get("pages", 1))
            total_sec += sec
            total_pages += pages

            cer_info = compute_char_accuracy(md, gt_map[doc_id])
            cell_info = compute_key_cell_recall(md, d.get("keyCells", []))
            accs.append(cer_info["charAccuracyPct"])

            if doc_id == "scanned-contract":
                scanned_acc = cer_info["charAccuracyPct"]
            if d.get("hasComplexTable"):
                table_matched += cell_info["matched"]
                table_total += cell_info["total"]

            per_doc_scored[doc_id] = {
                "sec": round(sec, 4),
                "secPerPage": round(sec / max(pages, 1), 4),
                "charAccuracyPct": cer_info["charAccuracyPct"],
                "cer": cer_info["cer"],
                "keyCellRecallPct": cell_info["recallPct"],
                "keyCellsMatched": cell_info["matched"],
                "keyCellsTotal": cell_info["total"],
                "missingCells": cell_info["missing"][:10],
                "outputChars": len(md),
                "markdown": md[:12000],
            }

        sec_per_page = round(total_sec / max(total_pages, 1), 3)
        pages_per_min = round(60.0 / max(sec_per_page, 0.001), 1)
        avg_acc = round(sum(accs) / max(len(accs), 1), 2)
        table_acc = round((table_matched / max(table_total, 1)) * 100.0, 2)

        result.update(
            {
                "status": "verified",
                "meta": meta,
                "metrics": {
                    "secPerPage": sec_per_page,
                    "pagesPerMin": pages_per_min,
                    "peakVramGb": peak_vram_gb,
                    "torchPeakVramGb": torch_peak_gb,
                    "nvidiaSmiPeakVramGb": nv_peak_gb,
                    "charAccuracyPct": avg_acc,
                    "scannedAccuracyPct": round(scanned_acc, 2),
                    "tableAccuracyPct": table_acc,
                    "tableCellsMatched": table_matched,
                    "tableCellsTotal": table_total,
                },
                "documents": per_doc_scored,
            }
        )
        print(f"\n=== [{args.engine}] VERIFIED ===", flush=True)
        print(json.dumps(result["metrics"], indent=2), flush=True)
    except Exception as exc:
        gpu_mon.stop()
        tb = traceback.format_exc()
        result.update(
            {
                "status": "unavailable",
                "error": f"{type(exc).__name__}: {exc}",
                "traceback": tb[-2500:],
            }
        )
        print(f"\n=== [{args.engine}] FAILED ===", flush=True)
        print(tb, flush=True)

    out_path = Path(args.out_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
