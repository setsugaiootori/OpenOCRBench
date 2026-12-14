#!/usr/bin/env bash
set -uo pipefail

WORK_DIR="/content/work"
OUT_DIR="/content/out"
VENV_ROOT="/content/venvs"
mkdir -p "$OUT_DIR/results" "$VENV_ROOT"

echo "=========================================="
echo "[1/6] Capturing NVIDIA L4 Hardware Telemetry (v2 incremental run)"
echo "=========================================="
nvidia-smi || true
python3 - <<'PYEOF'
import json, platform, subprocess, sys, time
hw = {
    "capturedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "python": sys.version.split()[0],
    "os": platform.platform(),
}
try:
    import torch
    hw["torch"] = torch.__version__
    hw["cudaVersion"] = torch.version.cuda
    hw["cudaAvailable"] = torch.cuda.is_available()
    if torch.cuda.is_available():
        hw["gpuName"] = torch.cuda.get_device_name(0)
        hw["gpuVramGb"] = round(torch.cuda.get_device_properties(0).total_memory / (1024**3), 1)
except Exception as e:
    hw["torchError"] = str(e)
try:
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
        text=True,
    ).strip()
    hw["nvidiaSmi"] = out
except Exception:
    pass
try:
    lscpu = subprocess.check_output(["lscpu"], text=True)
    for line in lscpu.splitlines():
        if "Model name:" in line:
            hw["cpuModel"] = line.split(":", 1)[1].strip()
            break
except Exception:
    pass
with open("/content/out/hardware_v2.json", "w", encoding="utf-8") as f:
    json.dump(hw, f, indent=2)
print(json.dumps(hw, indent=2))
PYEOF

echo "=========================================="
echo "[2/6] Verifying Benchmark Samples & Base Tools"
echo "=========================================="
pip install -q --upgrade pip uv
uv pip install --system --quiet pymupdf pillow rapidfuzz huggingface_hub || \
  pip install -q pymupdf pillow rapidfuzz huggingface_hub

if [ ! -f "$OUT_DIR/samples_manifest.json" ]; then
  echo "[warn] Pre-generated samples not found in $OUT_DIR; regenerating via generate_samples.py..."
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq && apt-get install -y -qq fonts-noto-cjk fonts-wqy-zenhei poppler-utils || true
  fc-cache -f || true
  uv pip install --system --quiet reportlab numpy || pip install -q reportlab numpy
  python3 "$WORK_DIR/generate_samples.py" --out-dir "$OUT_DIR"
else
  echo "[ok] Using exact existing 4 benchmark PDFs & ground truth from $OUT_DIR"
  ls -lh "$OUT_DIR/samples"
fi

record_failure() {
  local eng="$1"
  local msg="$2"
  python3 - "$eng" "$msg" "$OUT_DIR/results/${eng}.json" <<'PYEOF'
import json, sys, time
eng, msg, path = sys.argv[1], sys.argv[2], sys.argv[3]
data = {
    "engine": eng,
    "status": "unavailable",
    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "error": msg,
}
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2)
PYEOF
}

make_sys_venv() {
  local name="$1"
  local vdir="$VENV_ROOT/$name"
  rm -rf "$vdir"
  uv venv --seed --system-site-packages "$vdir" >&2
  echo "$vdir"
}

make_py312_cuda_venv() {
  local name="$1"
  local vdir="$VENV_ROOT/$name"
  rm -rf "$vdir"
  uv venv --python 3.12 --seed "$vdir" >&2
  uv pip install --python "$vdir/bin/python" --quiet torch torchvision --index-url https://download.pytorch.org/whl/cu124 >&2
  echo "$vdir"
}

cleanup_caches() {
  rm -rf /root/.cache/huggingface/hub /tmp/DotsOCR "$VENV_ROOT"/* || true
  df -h /content / || true
}

echo "=========================================="
echo "[3/6] Engine 1/4: paddleocr-vl (PaddlePaddle/PaddleOCR-VL-1.8, 0.96B, Apache-2.0)"
echo "=========================================="
# Try official PaddleOCR 3.8 + PaddlePaddle GPU in Python 3.12 first; fallback to HF Transformers 5.x in sys venv
V_PADDLE=$(make_py312_cuda_venv paddleocr_vl)
if uv pip install --python "$V_PADDLE/bin/python" paddlepaddle-gpu==3.0.0 -i https://www.paddlepaddle.org.cn/packages/stable/cu126/ || \
   uv pip install --python "$V_PADDLE/bin/python" paddlepaddle-gpu -i https://www.paddlepaddle.org.cn/packages/stable/cu126/ || \
   uv pip install --python "$V_PADDLE/bin/python" paddlepaddle-gpu; then
  uv pip install --python "$V_PADDLE/bin/python" "paddleocr[doc-parser]" pymupdf pillow rapidfuzz || \
    uv pip install --python "$V_PADDLE/bin/python" paddleocr pymupdf pillow rapidfuzz || true
  "$V_PADDLE/bin/python" "$WORK_DIR/benchmark_worker_v2.py" \
    --engine paddleocr-vl \
    --samples-dir "$OUT_DIR" \
    --out-json "$OUT_DIR/results/paddleocr-vl.json" || true
fi

# If Paddle pipeline failed or wasn't verified, retry with native HF Transformers >= 5.25 on system CUDA
if ! python3 -c "import json; d=json.load(open('$OUT_DIR/results/paddleocr-vl.json')); assert d.get('status')=='verified'" 2>/dev/null; then
  echo "[paddleocr-vl] Retrying with native HuggingFace Transformers on PaddlePaddle/PaddleOCR-VL-1.8..."
  V_PADDLE_HF=$(make_sys_venv paddleocr_vl_hf)
  if uv pip install --python "$V_PADDLE_HF/bin/python" --upgrade transformers accelerate huggingface_hub pymupdf pillow rapidfuzz; then
    "$V_PADDLE_HF/bin/python" "$WORK_DIR/benchmark_worker_v2.py" \
      --engine paddleocr-vl \
      --samples-dir "$OUT_DIR" \
      --out-json "$OUT_DIR/results/paddleocr-vl.json" || true
  else
    record_failure paddleocr-vl "pip install paddleocr-vl deps failed"
  fi
fi
cleanup_caches

echo "=========================================="
echo "[4/6] Engine 2/4: chandra (datalab-to/chandra-ocr-2, 5.3B Qwen3.5-VL, OpenRAIL-M)"
echo "=========================================="
# Chandra-OCR-2 uses Qwen3_5ForConditionalGeneration (native in transformers>=5.2.0)
V_CHANDRA=$(make_sys_venv chandra)
if uv pip install --python "$V_CHANDRA/bin/python" --upgrade transformers accelerate huggingface_hub pymupdf pillow rapidfuzz qwen-vl-utils; then
  uv pip install --python "$V_CHANDRA/bin/python" --no-deps chandra-ocr || true
  uv pip install --python "$V_CHANDRA/bin/python" beautifulsoup4 markdownify filetype pypdfium2 pydantic pydantic-settings || true
  uv pip install --python "$V_CHANDRA/bin/python" --upgrade "transformers>=5.2.0" || true
  "$V_CHANDRA/bin/python" "$WORK_DIR/benchmark_worker_v2.py" \
    --engine chandra \
    --samples-dir "$OUT_DIR" \
    --out-json "$OUT_DIR/results/chandra.json" || true
else
  record_failure chandra "pip install chandra deps failed"
fi
cleanup_caches

echo "=========================================="
echo "[5/6] Engine 3/4: dots-ocr (rednote-hilab/dots.ocr, 3.0B unified VLM, MIT)"
echo "=========================================="
# dots.ocr config pins transformers 4.51.x + qwen-vl-utils in clean Python 3.12 CUDA venv
V_DOTS=$(make_py312_cuda_venv dots_ocr)
if uv pip install --python "$V_DOTS/bin/python" "transformers==4.51.3" accelerate qwen-vl-utils huggingface_hub pymupdf pillow rapidfuzz; then
  "$V_DOTS/bin/python" "$WORK_DIR/benchmark_worker_v2.py" \
    --engine dots-ocr \
    --samples-dir "$OUT_DIR" \
    --out-json "$OUT_DIR/results/dots-ocr.json" || true
else
  record_failure dots-ocr "pip install dots-ocr deps failed"
fi
cleanup_caches

echo "=========================================="
echo "[6/6] Engine 4/4: olmocr-2 (allenai/olmOCR-2-7B-1025, 7B Qwen2.5-VL, Apache-2.0)"
echo "=========================================="
# olmOCR-2 uses standard Qwen2_5_VLForConditionalGeneration (bf16 on L4, 4-bit bitsandbytes OOM fallback)
V_OLM=$(make_sys_venv olmocr2)
if uv pip install --python "$V_OLM/bin/python" --upgrade transformers accelerate bitsandbytes huggingface_hub qwen-vl-utils pymupdf pillow rapidfuzz; then
  "$V_OLM/bin/python" "$WORK_DIR/benchmark_worker_v2.py" \
    --engine olmocr-2 \
    --samples-dir "$OUT_DIR" \
    --out-json "$OUT_DIR/results/olmocr-2.json" || true
else
  record_failure olmocr-2 "pip install olmocr-2 deps failed"
fi
cleanup_caches

echo "=========================================="
echo "SUMMARY OF V2 BENCHMARK RESULTS (4 NEW ENGINES)"
echo "=========================================="
python3 - <<'PYEOF'
import glob, json
for p in sorted(glob.glob("/content/out/results/*.json")):
    d = json.load(open(p, encoding="utf-8"))
    m = d.get("metrics", {})
    print(f"{d['engine']:15s} | status={d['status']:11s} | sec/p={m.get('secPerPage','-')} | vram={m.get('peakVramGb','-')}GB | acc={m.get('charAccuracyPct','-')}% | scan={m.get('scannedAccuracyPct','-')}% | tbl={m.get('tableAccuracyPct','-')}% | err={d.get('error','')[:80]}")
PYEOF

echo "[remote] Packing new results into /content/out_v2.tar.gz"
tar -czf /content/out_v2.tar.gz -C /content/out hardware_v2.json results
ls -lh /content/out_v2.tar.gz
