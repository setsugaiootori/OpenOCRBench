#!/usr/bin/env python3
"""
Incremental single-engine isolated benchmark worker (v2) for OpenOCRBench on NVIDIA L4 GPU.

Supported engines:
  - paddleocr-vl  (PaddlePaddle/PaddleOCR-VL-1.8, 0.96B, Apache-2.0)
  - olmocr-2      (allenai/olmOCR-2-7B-1025, 7B/8.29B Qwen2.5-VL, Apache-2.0)
  - chandra       (datalab-to/chandra-ocr-2, 5.3B Qwen3.5-VL, Modified OpenRAIL-M)
  - dots-ocr      (rednote-hilab/dots.ocr, 3.0B unified OCR VLM, MIT)

Usage:
  python3 benchmark_worker_v2.py --engine chandra --samples-dir /content/out --out-json /content/out/results/chandra.json
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import re
import shutil
import subprocess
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
        return round(self.peak_mb / 1024.0, 2)


def get_torch_peak_gb() -> float:
    try:
        import torch

        if torch.cuda.is_available():
            alloc = torch.cuda.max_memory_allocated() / (1024**3)
            resv = torch.cuda.max_memory_reserved() / (1024**3)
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


def render_pdf_to_pngs_longest_edge(pdf_path: Path, out_dir: Path, target_longest: int = 1288) -> list[Path]:
    """Render each PDF page so its longest dimension equals target_longest (official olmOCR-2 spec)."""
    import fitz

    doc = fitz.open(str(pdf_path))
    pngs: list[Path] = []
    for i, page in enumerate(doc):
        rect = page.rect
        longest = max(rect.width, rect.height, 1.0)
        zoom = target_longest / longest
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        p = out_dir / f"{pdf_path.stem}_p{i+1}.png"
        pix.save(str(p))
        pngs.append(p)
    doc.close()
    return pngs


def run_paddleocr_vl(docs: list[dict], samples_dir: Path) -> tuple[dict[str, dict], float, dict]:
    """
    Run PaddleOCR-VL-1.8 (PaddlePaddle/PaddleOCR-VL-1.8).
    Prefers the official two-stage PaddleOCRVL page-level pipeline (PP-DocLayoutV4 + 0.9B VLM)
    when paddleocr/paddlepaddle GPU is installed; otherwise falls back cleanly to native
    HuggingFace Transformers inference on PaddlePaddle/PaddleOCR-VL-1.8 and records exact mode.
    """
    import importlib.metadata

    work_dir = Path(tempfile.mkdtemp(prefix="paddleocr_vl_"))
    try:
        # Attempt 1: Official full-page PaddleOCRVL pipeline (v1.8 -> fallback v1.5 -> default)
        try:
            import os as _os
            _os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
            import paddle  # noqa: F401
            from paddleocr import PaddleOCRVL

            pocr_ver = importlib.metadata.version("paddleocr")
            paddle_ver = getattr(paddle, "__version__", "unknown")
            cuda_compiled = bool(paddle.is_compiled_with_cuda())
            print(f"[paddleocr-vl] Loaded paddle={paddle_ver} (cuda={cuda_compiled}), paddleocr={pocr_ver}", flush=True)

            pipeline = None
            selected_pv = "v1.8"
            for pv in ("v1.8", "v1.6", "v1.5", None):
                try:
                    kwargs = {"pipeline_version": pv} if pv else {}
                    pipeline = PaddleOCRVL(**kwargs)
                    selected_pv = pv or "default"
                    print(f"[paddleocr-vl] Initialized PaddleOCRVL(pipeline_version={selected_pv})", flush=True)
                    break
                except Exception as exc:
                    print(f"[paddleocr-vl] pipeline_version={pv} failed: {exc}", flush=True)

            if pipeline is None:
                raise RuntimeError("Could not initialize PaddleOCRVL pipeline")

            def predict_pdf(pdf_path: Path, tag: str) -> str:
                out_sub = work_dir / f"md_{tag}"
                if out_sub.exists():
                    shutil.rmtree(out_sub)
                out_sub.mkdir(parents=True, exist_ok=True)
                # Render PNGs so every engine processes clean images and PDFs identically
                pngs = render_pdf_to_pngs(pdf_path, work_dir, dpi=160)
                page_mds: list[str] = []
                for idx, png in enumerate(pngs):
                    page_dir = out_sub / f"p{idx+1}"
                    page_dir.mkdir(parents=True, exist_ok=True)
                    outputs = list(pipeline.predict(str(png)))
                    for res in outputs:
                        res.save_to_markdown(save_path=str(page_dir))
                    mds = sorted(page_dir.rglob("*.md"))
                    if mds:
                        page_mds.append("\n\n".join(m.read_text(encoding="utf-8", errors="replace").strip() for m in mds))
                return "\n\n".join(p for p in page_mds if p).strip()

            print("[paddleocr-vl] Running warmup pass...", flush=True)
            _ = predict_pdf(samples_dir / "samples" / docs[0]["filename"], "warmup")
            if cuda_compiled:
                paddle.device.cuda.synchronize()

            per_doc: dict[str, dict] = {}
            for d in docs:
                pdf_path = samples_dir / "samples" / d["filename"]
                if cuda_compiled:
                    paddle.device.cuda.synchronize()
                t0 = time.perf_counter()
                md = predict_pdf(pdf_path, d["id"])
                if cuda_compiled:
                    paddle.device.cuda.synchronize()
                elapsed = time.perf_counter() - t0
                per_doc[d["id"]] = {"markdown": md, "sec": round(elapsed, 4)}
                print(f"[paddleocr-vl] (pipeline {selected_pv}) {d['id']}: {elapsed:.2f}s, {len(md)} chars", flush=True)

            peak_paddle_gb = 0.0
            try:
                if cuda_compiled:
                    peak_paddle_gb = round(paddle.device.cuda.max_memory_reserved() / (1024**3), 2)
            except Exception:
                pass

            meta = {
                "modelId": "PaddlePaddle/PaddleOCR-VL-1.8",
                "mode": f"paddleocr-pipeline-{selected_pv}",
                "paddleocrVersion": pocr_ver,
                "paddleVersion": paddle_ver,
                "cuda": cuda_compiled,
                "renderDpi": 160,
            }
            return per_doc, peak_paddle_gb, meta
        except Exception as pipe_exc:
            print(f"[paddleocr-vl] Official PaddleOCR pipeline unavailable ({pipe_exc}); falling back to HF Transformers...", flush=True)

        # Attempt 2: Direct HuggingFace Transformers inference on PaddlePaddle/PaddleOCR-VL-1.8
        import torch
        from PIL import Image
        from transformers import AutoModelForImageTextToText, AutoProcessor

        model_id = "PaddlePaddle/PaddleOCR-VL-1.8"
        t_ver = importlib.metadata.version("transformers")
        print(f"[paddleocr-vl] Loading {model_id} via transformers {t_ver}...", flush=True)

        # Transformers >= 5.25 has native PaddleOCRVL support (no trust_remote_code needed);
        # try native first so newer transformers doesn't clash with older 4.55 remote code.
        try:
            processor = AutoProcessor.from_pretrained(model_id)
            model = AutoModelForImageTextToText.from_pretrained(
                model_id,
                dtype=torch.bfloat16,
                device_map="cuda",
            ).eval()
        except Exception as native_exc:
            print(f"[paddleocr-vl] Native load failed ({native_exc}); trying trust_remote_code=True...", flush=True)
            processor = AutoProcessor.from_pretrained(model_id, trust_remote_code=True)
            model = AutoModelForImageTextToText.from_pretrained(
                model_id,
                torch_dtype=torch.bfloat16,
                device_map="cuda",
                trust_remote_code=True,
            ).eval()

        def infer_image_hf(img_path: Path) -> str:
            img = Image.open(img_path).convert("RGB")
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "image", "image": img},
                        {"type": "text", "text": "OCR:"},
                    ],
                }
            ]
            max_pixels = 1280 * 28 * 28
            try:
                shortest = processor.image_processor.size.get("shortest_edge", 112896)
                inputs = processor.apply_chat_template(
                    messages,
                    add_generation_prompt=True,
                    tokenize=True,
                    return_dict=True,
                    return_tensors="pt",
                    processor_kwargs={
                        "images_kwargs": {
                            "size": {
                                "shortest_edge": shortest,
                                "longest_edge": max_pixels,
                            }
                        }
                    },
                ).to(model.device)
            except Exception:
                text_prompt = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
                inputs = processor(text=[text_prompt], images=[img], return_tensors="pt").to(model.device)

            with torch.inference_mode():
                out_ids = model.generate(**inputs, max_new_tokens=4096, do_sample=False)
            prompt_len = inputs["input_ids"].shape[-1]
            gen_ids = out_ids[0, prompt_len:].tolist()
            eos_id = getattr(processor.tokenizer, "eos_token_id", None)
            if eos_id is not None and gen_ids[-1:] == [eos_id]:
                gen_ids.pop()
            return processor.decode(gen_ids, skip_special_tokens=True).strip()

        print("[paddleocr-vl] Running HF warmup pass...", flush=True)
        warm_pngs = render_pdf_to_pngs(samples_dir / "samples" / docs[0]["filename"], work_dir, dpi=160)
        _ = infer_image_hf(warm_pngs[0])
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()

        per_doc = {}
        for d in docs:
            pdf_path = samples_dir / "samples" / d["filename"]
            torch.cuda.synchronize()
            t0 = time.perf_counter()
            pngs = render_pdf_to_pngs(pdf_path, work_dir, dpi=160)
            pages_md = [infer_image_hf(p) for p in pngs]
            torch.cuda.synchronize()
            elapsed = time.perf_counter() - t0
            md = "\n\n".join(pages_md)
            per_doc[d["id"]] = {"markdown": md, "sec": round(elapsed, 4)}
            print(f"[paddleocr-vl] (hf) {d['id']}: {elapsed:.2f}s, {len(md)} chars", flush=True)

        meta = {
            "modelId": model_id,
            "mode": "transformers-direct",
            "transformersVersion": t_ver,
            "dtype": "bfloat16",
            "renderDpi": 160,
        }
        return per_doc, get_torch_peak_gb(), meta
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def run_olmocr_2(docs: list[dict], samples_dir: Path) -> tuple[dict[str, dict], float, dict]:
    """
    Run allenai/olmOCR-2-7B-1025 (Qwen2.5-VL-7B fine-tuned with GRPO RLVR, Apache-2.0).
    Uses official 1288px longest-edge rendering and v4 YAML prompt, stripping leading YAML frontmatter.
    Loads in bfloat16 on 24GB L4; falls back cleanly to 4-bit NF4 only if bf16 OOMs, recording exact dtype.
    """
    import importlib.metadata
    import torch
    from PIL import Image
    from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

    model_id = "allenai/olmOCR-2-7B-1025"
    t_ver = importlib.metadata.version("transformers")

    # Official verbatim build_no_anchoring_v4_yaml_prompt() from allenai/olmocr
    v4_prompt = (
        "Attached is one page of a document that you must process. "
        "Just return the plain text representation of this document as if you were reading it naturally. Convert equations to LateX and tables to HTML.\n"
        "If there are any figures or charts, label them with the following markdown syntax ![Alt text describing the contents of the figure](page_startx_starty_width_height.png)\n"
        "Return your output as markdown, with a front matter section on top specifying values for the primary_language, is_rotation_valid, rotation_correction, is_table, and is_diagram parameters."
    )
    try:
        from olmocr.prompts import build_no_anchoring_v4_yaml_prompt
        v4_prompt = build_no_anchoring_v4_yaml_prompt()
    except Exception:
        pass

    print(f"[olmocr-2] Loading processor & {model_id} (transformers {t_ver})...", flush=True)
    # Official model card uses Qwen/Qwen2.5-VL-7B-Instruct processor (identical tokenizer/vision config)
    try:
        processor = AutoProcessor.from_pretrained("Qwen/Qwen2.5-VL-7B-Instruct")
    except Exception:
        processor = AutoProcessor.from_pretrained(model_id)

    def load_model(use_4bit: bool):
        if use_4bit:
            from transformers import BitsAndBytesConfig

            bnb_cfg = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_compute_dtype=torch.bfloat16,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
            )
            return Qwen2_5_VLForConditionalGeneration.from_pretrained(
                model_id,
                quantization_config=bnb_cfg,
                device_map="cuda",
                attn_implementation="sdpa",
            ).eval()
        return Qwen2_5_VLForConditionalGeneration.from_pretrained(
            model_id,
            torch_dtype=torch.bfloat16,
            device_map="cuda",
            attn_implementation="sdpa",
        ).eval()

    def strip_yaml_frontmatter(raw: str) -> str:
        s = raw.strip()
        m = re.match(r"^---\s*\n.*?\n---\s*\n?", s, flags=re.S)
        if m:
            return s[m.end():].strip()
        return s

    work_dir = Path(tempfile.mkdtemp(prefix="olmocr2_"))

    def run_all_docs(model_obj, dtype_label: str) -> tuple[dict[str, dict], float, dict]:
        def infer_image(img_path: Path) -> str:
            img = Image.open(img_path).convert("RGB")
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "image", "image": img},
                        {"type": "text", "text": v4_prompt},
                    ],
                }
            ]
            text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            inputs = processor(
                text=[text],
                images=[img],
                padding=True,
                return_tensors="pt",
            ).to(model_obj.device)

            with torch.inference_mode():
                out_ids = model_obj.generate(
                    **inputs,
                    max_new_tokens=3072,
                    do_sample=False,
                )
            prompt_len = inputs["input_ids"].shape[1]
            decoded = processor.batch_decode(
                out_ids[:, prompt_len:],
                skip_special_tokens=True,
                clean_up_tokenization_spaces=True,
            )[0]
            return strip_yaml_frontmatter(decoded)

        print(f"[olmocr-2] Running warmup pass ({dtype_label})...", flush=True)
        warm_pngs = render_pdf_to_pngs_longest_edge(samples_dir / "samples" / docs[0]["filename"], work_dir, target_longest=1288)
        _ = infer_image(warm_pngs[0])
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()

        per_doc: dict[str, dict] = {}
        for d in docs:
            pdf_path = samples_dir / "samples" / d["filename"]
            torch.cuda.synchronize()
            t0 = time.perf_counter()
            pngs = render_pdf_to_pngs_longest_edge(pdf_path, work_dir, target_longest=1288)
            pages_md = [infer_image(p) for p in pngs]
            torch.cuda.synchronize()
            elapsed = time.perf_counter() - t0
            md = "\n\n".join(pages_md)
            per_doc[d["id"]] = {"markdown": md, "sec": round(elapsed, 4)}
            print(f"[olmocr-2] ({dtype_label}) {d['id']}: {elapsed:.2f}s, {len(md)} chars", flush=True)

        meta = {
            "modelId": model_id,
            "transformersVersion": t_ver,
            "dtype": dtype_label,
            "targetLongestEdgePx": 1288,
            "attnImplementation": "sdpa",
        }
        return per_doc, get_torch_peak_gb(), meta

    try:
        model = None
        try:
            model = load_model(use_4bit=False)
            return run_all_docs(model, "bfloat16")
        except torch.cuda.OutOfMemoryError as oom:
            print(f"[olmocr-2] bfloat16 hit CUDA OOM ({oom}); retrying cleanly in 4-bit NF4...", flush=True)
            if model is not None:
                del model
            gc.collect()
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            model = load_model(use_4bit=True)
            return run_all_docs(model, "nf4-4bit")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def run_chandra(docs: list[dict], samples_dir: Path) -> tuple[dict[str, dict], float, dict]:
    """
    Run Datalab Chandra 2 (datalab-to/chandra-ocr-2, 5.3B Qwen3.5-VL, Modified OpenRAIL-M).
    Uses official `chandra-ocr` HF wrapper (generate_hf + parse_markdown) when available,
    with a clean native HF Transformers fallback.
    """
    import importlib.metadata
    import torch
    from PIL import Image
    from transformers import AutoModelForImageTextToText, AutoProcessor

    model_id = "datalab-to/chandra-ocr-2"
    t_ver = importlib.metadata.version("transformers")
    print(f"[chandra] Loading {model_id} (transformers {t_ver})...", flush=True)

    processor = AutoProcessor.from_pretrained(model_id)
    if hasattr(processor, "tokenizer") and processor.tokenizer is not None:
        processor.tokenizer.padding_side = "left"

    try:
        model = AutoModelForImageTextToText.from_pretrained(
            model_id,
            dtype=torch.bfloat16,
            device_map="cuda",
        ).eval()
    except TypeError:
        model = AutoModelForImageTextToText.from_pretrained(
            model_id,
            torch_dtype=torch.bfloat16,
            device_map="cuda",
        ).eval()
    model.processor = processor

    use_chandra_sdk = False
    chandra_ver = None
    try:
        from chandra.model.hf import generate_hf
        from chandra.model.schema import BatchInputItem
        from chandra.output import parse_markdown

        chandra_ver = importlib.metadata.version("chandra-ocr")
        use_chandra_sdk = True
        print(f"[chandra] Using official chandra-ocr {chandra_ver} HF runner", flush=True)
    except Exception as exc:
        print(f"[chandra] chandra-ocr SDK unavailable ({exc}), using native HF chat template", flush=True)

    work_dir = Path(tempfile.mkdtemp(prefix="chandra_"))
    sdk_prompt = "Extract all text, tables, and mathematical equations from this document page into clean Markdown while preserving reading order."
    try:
        from chandra.prompts import PROMPT_MAPPING
        if isinstance(PROMPT_MAPPING, dict) and "ocr_layout" in PROMPT_MAPPING:
            sdk_prompt = PROMPT_MAPPING["ocr_layout"]
    except Exception:
        pass

    def infer_image_native(img) -> str:
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": img},
                    {"type": "text", "text": sdk_prompt},
                ],
            }
        ]
        inputs = processor.apply_chat_template(
            messages,
            add_generation_prompt=True,
            tokenize=True,
            return_dict=True,
            return_tensors="pt",
        ).to(model.device)
        with torch.inference_mode():
            out_ids = model.generate(**inputs, max_new_tokens=4096, do_sample=False)
        prompt_len = inputs["input_ids"].shape[-1]
        raw_txt = processor.decode(out_ids[0][prompt_len:], skip_special_tokens=True).strip()
        if use_chandra_sdk:
            try:
                md = parse_markdown(raw_txt)
                if md and md.strip():
                    return md.strip()
            except Exception:
                pass
        return raw_txt

    def infer_image(img_path: Path) -> str:
        nonlocal use_chandra_sdk
        img = Image.open(img_path).convert("RGB")
        if use_chandra_sdk:
            try:
                batch = [BatchInputItem(image=img, prompt_type="ocr_layout")]
                res = generate_hf(batch, model)[0]
                md = parse_markdown(res.raw)
                return (md or res.raw or "").strip()
            except Exception as sdk_exc:
                print(f"[chandra] generate_hf failed ({sdk_exc}); switching to native HF generate...", flush=True)
                use_chandra_sdk = False
        return infer_image_native(img)

    try:
        print("[chandra] Running warmup pass...", flush=True)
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
            print(f"[chandra] {d['id']}: {elapsed:.2f}s, {len(md)} chars", flush=True)

        meta = {
            "modelId": model_id,
            "transformersVersion": t_ver,
            "chandraOcrVersion": chandra_ver,
            "usedSdkWrapper": use_chandra_sdk,
            "dtype": "bfloat16",
            "renderDpi": 160,
        }
        return per_doc, get_torch_peak_gb(), meta
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def run_dots_ocr(docs: list[dict], samples_dir: Path) -> tuple[dict[str, dict], float, dict]:
    """
    Run RedNote dots.ocr (rednote-hilab/dots.ocr, 3.0B unified layout+OCR VLM, MIT).
    Downloads weights into a dot-free local directory (/tmp/DotsOCR) so trust_remote_code
    imports cleanly, and converts its reading-order JSON layout blocks into clean Markdown.
    """
    import importlib.metadata
    import torch
    from huggingface_hub import snapshot_download
    from qwen_vl_utils import process_vision_info
    from transformers import AutoModelForCausalLM, AutoProcessor

    model_id = "rednote-hilab/dots.ocr"
    t_ver = importlib.metadata.version("transformers")
    local_weights = Path("/tmp/DotsOCR")
    if not (local_weights / "config.json").exists():
        print(f"[dots-ocr] Downloading {model_id} to {local_weights} (dot-free path)...", flush=True)
        snapshot_download(repo_id=model_id, local_dir=str(local_weights))

    print(f"[dots-ocr] Loading {local_weights} (transformers {t_ver})...", flush=True)
    processor = AutoProcessor.from_pretrained(str(local_weights), trust_remote_code=True)

    model = None
    selected_attn = "eager"
    for attn_impl in ("flash_attention_2", "sdpa", "eager"):
        try:
            if attn_impl == "flash_attention_2":
                import flash_attn  # noqa: F401
            model = AutoModelForCausalLM.from_pretrained(
                str(local_weights),
                attn_implementation=attn_impl,
                torch_dtype=torch.bfloat16,
                device_map="cuda",
                trust_remote_code=True,
            ).eval()
            selected_attn = attn_impl
            print(f"[dots-ocr] Loaded with attn_implementation={attn_impl}", flush=True)
            break
        except Exception as exc:
            print(f"[dots-ocr] attn={attn_impl} failed: {exc}", flush=True)
            model = None

    if model is None:
        raise RuntimeError("Failed to load dots.ocr model with any attention implementation")

    # Replace VisionAttention's O(N^2) eager fp32 softmax with PyTorch native O(N) Flash/SDPA
    # per cu_seqlens segment so high-res 160-DPI pages fit comfortably in 24GB L4 VRAM without flash_attn wheel.
    if selected_attn != "flash_attention_2" and hasattr(model, "vision_tower"):
        import sys as _sys
        import types as _types
        import torch.nn.functional as _F

        vis_mod = _sys.modules.get(type(model.vision_tower).__module__)
        apply_rope = getattr(vis_mod, "apply_rotary_pos_emb_vision", None)
        if apply_rope is not None:
            def _sdpa_vision_forward(self, hidden_states, cu_seqlens, rotary_pos_emb=None):
                seq_length = hidden_states.shape[0]
                q, k, v = (
                    self.qkv(hidden_states)
                    .reshape(seq_length, 3, self.num_heads, -1)
                    .permute(1, 0, 2, 3)
                    .unbind(0)
                )
                q = apply_rope(q.unsqueeze(0), rotary_pos_emb).squeeze(0)
                k = apply_rope(k.unsqueeze(0), rotary_pos_emb).squeeze(0)
                # [H, L, D] -> run native SDPA per cu_seqlens slice (O(L) VRAM, mathematically identical)
                q = q.transpose(0, 1)
                k = k.transpose(0, 1)
                v = v.transpose(0, 1)
                out_chunks = []
                cu = cu_seqlens.tolist()
                for idx in range(1, len(cu)):
                    s, e = int(cu[idx - 1]), int(cu[idx])
                    chunk = _F.scaled_dot_product_attention(
                        q[:, s:e, :].unsqueeze(0),
                        k[:, s:e, :].unsqueeze(0),
                        v[:, s:e, :].unsqueeze(0),
                        is_causal=False,
                    ).squeeze(0)
                    out_chunks.append(chunk)
                attn_output = torch.cat(out_chunks, dim=1) if len(out_chunks) > 1 else out_chunks[0]
                attn_output = attn_output.transpose(0, 1).reshape(seq_length, -1)
                return self.proj(attn_output)

            patched_blocks = 0
            for blk in getattr(model.vision_tower, "blocks", []):
                attn = getattr(blk, "attn", None)
                if attn is not None and type(attn).__name__ == "VisionAttention":
                    attn.forward = _types.MethodType(_sdpa_vision_forward, attn)
                    patched_blocks += 1
            if patched_blocks > 0:
                selected_attn = "torch_sdpa_vision"
                print(f"[dots-ocr] Enabled native PyTorch SDPA on {patched_blocks} VisionAttention blocks", flush=True)

    # Official prompt_layout_all_en from rednote-hilab/dots.ocr README
    prompt = """Please output the layout information from the PDF image, including each layout element's bbox, its category, and the corresponding text content within the bbox.

1. Bbox format: [x1, y1, x2, y2]

2. Layout Categories: The possible categories are ['Caption', 'Footnote', 'Formula', 'List-item', 'Page-footer', 'Page-header', 'Picture', 'Section-header', 'Table', 'Text', 'Title'].

3. Text Extraction & Formatting Rules:
    - Picture: For the 'Picture' category, the text field should be omitted.
    - Formula: Format its text as LaTeX.
    - Table: Format its text as HTML.
    - All Others (Text, Title, etc.): Format their text as Markdown.

4. Constraints:
    - The output text must be the original text from the image, with no translation.
    - All layout elements must be sorted according to human reading order.

5. Final Output: The entire output must be a single JSON object.
"""

    def layout_json_to_markdown(raw: str) -> str:
        s = raw.strip()
        # Strip optional markdown code fences ```json ... ```
        if s.startswith("```"):
            s = re.sub(r"^```(?:json)?\s*\n?", "", s)
            s = re.sub(r"\n?```\s*$", "", s).strip()
        try:
            parsed = json.loads(s)
            if isinstance(parsed, dict):
                # Some responses wrap blocks under a key
                for k in ("elements", "blocks", "layout", "items"):
                    if isinstance(parsed.get(k), list):
                        parsed = parsed[k]
                        break
            if isinstance(parsed, list):
                parts: list[str] = []
                for item in parsed:
                    if not isinstance(item, dict):
                        continue
                    cat = str(item.get("category", "")).strip()
                    if cat.lower() == "picture":
                        continue
                    txt = str(item.get("text", "") or "").strip()
                    if not txt:
                        continue
                    if cat == "Title" and not txt.startswith("#"):
                        parts.append(f"# {txt}")
                    elif cat == "Section-header" and not txt.startswith("#"):
                        parts.append(f"## {txt}")
                    else:
                        parts.append(txt)
                if parts:
                    return "\n\n".join(parts).strip()
        except Exception:
            # Regex fallback for partially-closed JSON arrays so truncated tails never lose all text
            texts = re.findall(r'"text"\s*:\s*"((?:\\.|[^"\\])*)"', s)
            if texts:
                decoded_parts = []
                for t in texts:
                    try:
                        decoded_parts.append(json.loads(f'"{t}"'))
                    except Exception:
                        decoded_parts.append(t)
                return "\n\n".join(p.strip() for p in decoded_parts if p.strip()).strip()
        return s

    work_dir = Path(tempfile.mkdtemp(prefix="dots_ocr_"))

    def infer_image(img_path: Path) -> str:
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": str(img_path)},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        image_inputs, video_inputs = process_vision_info(messages)
        inputs = processor(
            text=[text],
            images=image_inputs,
            videos=video_inputs,
            padding=True,
            return_tensors="pt",
        ).to(model.device)
        with torch.inference_mode():
            gen_ids = model.generate(**inputs, max_new_tokens=4096, do_sample=False)
        trimmed = [out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, gen_ids)]
        raw_out = processor.batch_decode(trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
        return layout_json_to_markdown(raw_out)

    try:
        print("[dots-ocr] Running warmup pass...", flush=True)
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
            print(f"[dots-ocr] {d['id']}: {elapsed:.2f}s, {len(md)} chars", flush=True)

        meta = {
            "modelId": model_id,
            "transformersVersion": t_ver,
            "attnImplementation": selected_attn,
            "dtype": "bfloat16",
            "renderDpi": 160,
        }
        return per_doc, get_torch_peak_gb(), meta
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--engine",
        required=True,
        choices=["paddleocr-vl", "olmocr-2", "chandra", "dots-ocr"],
    )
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
        "paddleocr-vl": run_paddleocr_vl,
        "olmocr-2": run_olmocr_2,
        "chandra": run_chandra,
        "dots-ocr": run_dots_ocr,
    }

    result: dict = {
        "engine": args.engine,
        "status": "pending",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }

    try:
        per_doc_raw, torch_peak_gb, meta = runners[args.engine](manifest, samples_dir)
        nv_peak_gb = gpu_mon.stop()
        peak_vram_gb = round(max(torch_peak_gb, nv_peak_gb), 2)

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
