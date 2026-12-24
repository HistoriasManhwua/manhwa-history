# Sonda: comprueba GPU, internet y librerías en Kaggle.
import json, subprocess, time, sys
r = {"inicio": time.time()}
def sh(c):
    try:
        return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=600).stdout[-3000:]
    except Exception as e:
        return f"ERROR {e}"
r["nvidia_smi"] = sh("nvidia-smi --query-gpu=name,memory.total --format=csv")
r["python"] = sys.version
r["torch"] = sh("python -c 'import torch;print(torch.__version__, torch.cuda.is_available(), torch.cuda.device_count())'")
r["pip_libs"] = sh("pip list 2>/dev/null | grep -i -E '^(torch|diffusers|transformers|accelerate|xformers|opencv) '")
r["internet_hf"] = sh("curl -sI https://huggingface.co | head -1")
r["internet_pypi"] = sh("pip download --no-deps -d /tmp/x tqdm -q && echo OK")
r["disco"] = sh("df -h /kaggle/working /tmp | tail -2")
r["ram"] = sh("free -g | head -2")
r["fin"] = time.time()
json.dump(r, open("/kaggle/working/sonda.json", "w"), indent=1)
print(json.dumps(r, indent=1))
