#!/usr/bin/env bash
set -uo pipefail

WORK_DIR="/content/work"
OUT_DIR="/content/out"
VENV_ROOT="/content/venvs"
mkdir -p "$OUT_DIR/results" "$VENV_ROOT"

echo "=========================================="
echo "[1/8] Capturing NVIDIA L4 Hardware Telemetry"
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
with open("/content/out/hardware.json", "w", encoding="utf-8") as f:
    json.dump(hw, f, indent=2)
print(json.dumps(hw, indent=2))
PYEOF

echo "=========================================="
echo "[2/8] Installing CJK Fonts & Base Tools"
echo "=========================================="
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq && apt-get install -y -qq fonts-noto-cjk fonts-wqy-zenhei poppler-utils || true
fc-cache -f || true

pip install -q --upgrade pip uv
uv pip install --system --quiet reportlab pymupdf pymupdf4llm pillow numpy rapidfuzz || \
  pip install -q reportlab pymupdf pymupdf4llm pillow numpy rapidfuzz

echo "=========================================="
echo "[3/8] Generating 4 Real Benchmark PDFs + Previews"
echo "=========================================="
python3 "$WORK_DIR/generate_samples.py" --out-dir "$OUT_DIR"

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

# Create fast uv venv inheriting Colab system PyTorch+CUDA (Python 3.13)
make_sys_venv() {
  local name="$1"
  local vdir="$VENV_ROOT/$name"
  rm -rf "$vdir"
  uv venv --seed --system-site-packages "$vdir" >&2
  echo "$vdir"
}

# Create clean standalone Python 3.12 venv with CUDA PyTorch for engines needing Python 3.12 wheels
make_py312_cuda_venv() {
  local name="$1"
  local vdir="$VENV_ROOT/$name"
  rm -rf "$vdir"
  uv venv --python 3.12 --seed "$vdir" >&2
  uv pip install --python "$vdir/bin/python" --quiet torch torchvision --index-url https://download.pytorch.org/whl/cu124 >&2
  echo "$vdir"
}

echo "=========================================="
echo "[4/8] Engine 1/6: pymupdf4llm (CPU pure text-layer baseline)"
echo "=========================================="
python3 "$WORK_DIR/benchmark_worker.py" \
  --engine pymupdf4llm \
  --samples-dir "$OUT_DIR" \
  --out-json "$OUT_DIR/results/pymupdf4llm.json" || true

echo "=========================================="
echo "[5/8] Engine 2/6: docling (IBM, MIT, L4 CUDA)"
echo "=========================================="
V_DOCLING=$(make_sys_venv docling)
if uv pip install --python "$V_DOCLING/bin/python" docling rapidocr rapidocr-onnxruntime rapidfuzz; then
  "$V_DOCLING/bin/python" "$WORK_DIR/benchmark_worker.py" \
    --engine docling \
    --samples-dir "$OUT_DIR" \
    --out-json "$OUT_DIR/results/docling.json" || true
else
  echo "[docling] Retrying in standalone Python 3.12 CUDA venv..."
  V_DOCLING=$(make_py312_cuda_venv docling312)
  if uv pip install --python "$V_DOCLING/bin/python" docling rapidocr rapidocr-onnxruntime rapidfuzz; then
    "$V_DOCLING/bin/python" "$WORK_DIR/benchmark_worker.py" \
      --engine docling \
      --samples-dir "$OUT_DIR" \
      --out-json "$OUT_DIR/results/docling.json" || true
  else
    record_failure docling "pip install docling failed"
  fi
fi

echo "=========================================="
echo "[6/8] Engine 3/6: glm-ocr (zai-org/GLM-OCR 0.9B, MIT)"
echo "=========================================="
V_GLM=$(make_sys_venv glm_ocr)
if uv pip install --python "$V_GLM/bin/python" --upgrade --reinstall-package transformers transformers accelerate huggingface_hub pymupdf pillow rapidfuzz; then
  if ! "$V_GLM/bin/python" -c "from transformers import GlmOcrForConditionalGeneration" 2>/dev/null; then
    echo "[glm-ocr] Installing transformers from HF git main for GlmOcr support..."
    uv pip install --python "$V_GLM/bin/python" --upgrade "git+https://github.com/huggingface/transformers.git" || true
  fi
  "$V_GLM/bin/python" -c "import transformers; print('[glm-ocr] transformers:', transformers.__version__, transformers.__file__)"
  "$V_GLM/bin/python" "$WORK_DIR/benchmark_worker.py" \
    --engine glm-ocr \
    --samples-dir "$OUT_DIR" \
    --out-json "$OUT_DIR/results/glm-ocr.json" || true
else
  record_failure glm-ocr "pip install transformers/glm-ocr deps failed"
fi

echo "=========================================="
echo "[7/8] Engine 4/6: marker (marker-pdf, Datalab, L4 CUDA)"
echo "=========================================="
V_MARKER=$(make_sys_venv marker)
if uv pip install --python "$V_MARKER/bin/python" marker-pdf rapidfuzz; then
  "$V_MARKER/bin/python" "$WORK_DIR/benchmark_worker.py" \
    --engine marker \
    --samples-dir "$OUT_DIR" \
    --out-json "$OUT_DIR/results/marker.json" || true
else
  echo "[marker] Retrying in standalone Python 3.12 CUDA venv..."
  V_MARKER=$(make_py312_cuda_venv marker312)
  if uv pip install --python "$V_MARKER/bin/python" marker-pdf rapidfuzz; then
    "$V_MARKER/bin/python" "$WORK_DIR/benchmark_worker.py" \
      --engine marker \
      --samples-dir "$OUT_DIR" \
      --out-json "$OUT_DIR/results/marker.json" || true
  else
    record_failure marker "pip install marker-pdf failed"
  fi
fi

echo "=========================================="
echo "[8/8] Engine 5/6: deepseek-ocr (DeepSeek-OCR-2 / DeepSeek-OCR, MIT)"
echo "=========================================="
# DeepSeek-OCR pins transformers==4.46.3 + tokenizers==0.20.3 which have clean prebuilt cp312 wheels
V_DS=$(make_py312_cuda_venv deepseek_ocr)
if uv pip install --python "$V_DS/bin/python" \
    "transformers==4.46.3" "tokenizers==0.20.3" \
    einops addict easydict accelerate pymupdf pillow rapidfuzz huggingface_hub; then
  "$V_DS/bin/python" -c "import torch, transformers; print('[deepseek-ocr] torch:', torch.__version__, 'cuda:', torch.cuda.is_available(), 'transformers:', transformers.__version__)"
  "$V_DS/bin/python" "$WORK_DIR/benchmark_worker.py" \
    --engine deepseek-ocr \
    --samples-dir "$OUT_DIR" \
    --out-json "$OUT_DIR/results/deepseek-ocr.json" || true
else
  record_failure deepseek-ocr "pip install deepseek-ocr deps failed"
fi

echo "=========================================="
echo "[BONUS 6/6] Engine 6/6: mineru (OpenDataLab, L4 CUDA)"
echo "=========================================="
# MinerU officially recommends Python 3.12
V_MINERU=$(make_py312_cuda_venv mineru)
if uv pip install --python "$V_MINERU/bin/python" -U "mineru[core]" rapidfuzz || \
   uv pip install --python "$V_MINERU/bin/python" -U mineru rapidfuzz; then
  PATH="$V_MINERU/bin:$PATH" "$V_MINERU/bin/python" "$WORK_DIR/benchmark_worker.py" \
    --engine mineru \
    --samples-dir "$OUT_DIR" \
    --out-json "$OUT_DIR/results/mineru.json" || true
else
  record_failure mineru "pip install mineru failed"
fi

echo "=========================================="
echo "SUMMARY OF ALL BENCHMARK RESULTS"
echo "=========================================="
python3 - <<'PYEOF'
import glob, json
for p in sorted(glob.glob("/content/out/results/*.json")):
    d = json.load(open(p, encoding="utf-8"))
    m = d.get("metrics", {})
    print(f"{d['engine']:15s} | status={d['status']:11s} | sec/p={m.get('secPerPage','-')} | vram={m.get('peakVramGb','-')}GB | acc={m.get('charAccuracyPct','-')}% | scan={m.get('scannedAccuracyPct','-')}% | tbl={m.get('tableAccuracyPct','-')}% | err={d.get('error','')[:80]}")
PYEOF

echo "[remote] Packing /content/out into /content/out.tar.gz"
tar -czf /content/out.tar.gz -C /content/out .
ls -lh /content/out.tar.gz
