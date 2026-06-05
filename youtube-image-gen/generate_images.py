#!/usr/bin/env python3
"""
YouTube Image Generator — Gera uma imagem por cada timestamp de um guião.
Suporta múltiplos backends de API.

Backends disponíveis (do mais barato ao mais caro por imagem):
  together  — Together AI (FLUX schnell)              ~$0.0027/img  ← DEFAULT
  replicate — Replicate (FLUX schnell)                ~$0.003/img
  bfl       — Black Forest Labs (FLUX.2 klein)        ~$0.014/img
  stability — Stability AI (SD3)                      ~$0.01/img
  openai    — OpenAI (DALL-E 3)                       ~$0.04-0.08/img

Usage:
    python generate_images.py prompts.json
    python generate_images.py prompts.json --backend together
    python generate_images.py prompts.json --output-dir ./imagens --parallel 5
"""

import os
import sys
import json
import time
import argparse
import requests
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed


# ── Config ────────────────────────────────────────────────────────────────

def load_env():
    """Carrega variáveis do ficheiro .env (script dir ou current dir)."""
    for base in [Path(__file__).parent, Path.cwd()]:
        env_file = base / ".env"
        if env_file.exists():
            with open(env_file) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, _, val = line.partition("=")
                        key, val = key.strip(), val.strip().strip('"').strip("'")
                        if key not in os.environ:
                            os.environ[key] = val
            return True
    return False


def download_image(url: str, output_path: str) -> bool:
    """Download de imagem para disco."""
    try:
        img_data = requests.get(url, timeout=60).content
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(img_data)
        return True
    except Exception as e:
        print(f"    Download failed: {e}")
        return False


# ── Backend: Together AI ──────────────────────────────────────────────────

class TogetherBackend:
    """
    Together AI — o mais barato para FLUX schnell.
    Preço: ~$0.0015/imagem
    Registo: https://api.together.ai → Settings → API Keys
    Modelo: black-forest-labs/FLUX.1-schnell-Free
    """

    BASE = "https://api.together.xyz/v1"

    def __init__(self):
        self.token = os.getenv("TOGETHER_API_KEY")
        if not self.token:
            raise RuntimeError(
                "TOGETHER_API_KEY não definido.\n"
                "  1. Cria conta em https://api.together.ai\n"
                "  2. Vai a Settings → API Keys\n"
                "  3. Adiciona ao .env:\n"
                "     TOGETHER_API_KEY=a_sua_key_aqui"
            )

    def generate_one(self, prompt: str, output_path: str, aspect_ratio: str = "16:9") -> dict:
        ratios = {
            "16:9": (1344, 768),
            "9:16": (768, 1344),
            "1:1": (1024, 1024),
            "4:3": (1152, 896),
            "3:4": (896, 1152),
            "3:2": (1216, 832),
            "2:3": (832, 1216),
        }
        width, height = ratios.get(aspect_ratio, (1344, 768))

        resp = requests.post(
            f"{self.BASE}/images/generations",
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
            },
            json={
                "model": "black-forest-labs/FLUX.1-schnell",
                "prompt": prompt,
                "width": width,
                "height": height,
                "steps": 4,
                "n": 1,
                "response_format": "url",
            },
            timeout=60,
        )

        if resp.status_code == 429:
            return {"status": "error", "error": "Rate limit. Espera uns segundos e tenta de novo."}
        if resp.status_code != 200:
            return {"status": "error", "error": f"Together error {resp.status_code}: {resp.text[:200]}"}

        data = resp.json()
        image_url = data["data"][0]["url"]

        if download_image(image_url, output_path):
            return {"status": "ok", "path": output_path}
        return {"status": "error", "error": "Falha ao descarregar imagem"}


# ── Backend: Black Forest Labs (API oficial v2) ───────────────────────────

class BFLBackend:
    """
    API oficial da Black Forest Labs — criadores do FLUX.
    Preço: ~$0.014/imagem (FLUX.2 klein 4B)
    Registo: https://dashboard.bfl.ai → API → Keys
    """

    BASE = "https://api.bfl.ai/v1"
    MODEL = "flux-2-klein-4b"  # modelo mais barato

    def __init__(self):
        self.token = os.getenv("BFL_API_KEY")
        if not self.token:
            raise RuntimeError(
                "BFL_API_KEY não definido.\n"
                "  1. Cria conta em https://dashboard.bfl.ai\n"
                "  2. Adiciona créditos (mínimo ~$10)\n"
                "  3. Vai a API → Keys → Add Key\n"
                "  4. Adiciona ao .env:\n"
                "     BFL_API_KEY=a_sua_key_aqui"
            )

    def generate_one(self, prompt: str, output_path: str, aspect_ratio: str = "16:9") -> dict:
        ratios = {
            "16:9": (1344, 768),
            "9:16": (768, 1344),
            "1:1": (1024, 1024),
            "4:3": (1152, 896),
            "3:4": (896, 1152),
        }
        width, height = ratios.get(aspect_ratio, (1344, 768))

        # Submeter geração
        resp = requests.post(
            f"{self.BASE}/{self.MODEL}",
            headers={
                "accept": "application/json",
                "x-key": self.token,
                "Content-Type": "application/json",
            },
            json={
                "prompt": prompt,
                "width": width,
                "height": height,
            },
            timeout=30,
        )

        if resp.status_code == 402:
            return {"status": "error", "error": "Sem créditos BFL. Adiciona em dashboard.bfl.ai"}
        if resp.status_code == 429:
            return {"status": "error", "error": "Rate limit BFL (24 tarefas ativas). Espera."}
        if resp.status_code != 200:
            return {"status": "error", "error": f"BFL error {resp.status_code}: {resp.text[:200]}"}

        data = resp.json()
        polling_url = data["polling_url"]

        # Polling até completar (klein: ~1s)
        for _ in range(120):
            time.sleep(0.5)
            resp = requests.get(
                polling_url,
                headers={
                    "accept": "application/json",
                    "x-key": self.token,
                },
                timeout=10,
            )
            result = resp.json()
            status = result["status"]

            if status == "Ready":
                image_url = result["result"]["sample"]
                if download_image(image_url, output_path):
                    return {"status": "ok", "path": output_path}
                return {"status": "error", "error": "Falha ao descarregar imagem"}

            if status in ("Error", "Failed"):
                return {"status": "error", "error": f"BFL: {status}"}

        return {"status": "error", "error": "timeout após 60s"}


# ── Backend: Replicate ────────────────────────────────────────────────────

class ReplicateBackend:
    """FLUX schnell via Replicate — ~$0.003/image."""

    BASE = "https://api.replicate.com/v1"
    MODEL = "black-forest-labs/flux-schnell"

    def __init__(self):
        self.token = os.getenv("REPLICATE_API_TOKEN")
        if not self.token:
            raise RuntimeError(
                "REPLICATE_API_TOKEN não definido.\n"
                "  1. Cria conta em https://replicate.com\n"
                "  2. Vai a https://replicate.com/account/api-tokens\n"
                "  3. Adiciona ao .env:\n"
                "     REPLICATE_API_TOKEN=r8_seu_token_aqui"
            )

    def generate_one(self, prompt: str, output_path: str, aspect_ratio: str = "16:9") -> dict:
        resp = requests.post(
            f"{self.BASE}/models/{self.MODEL}/predictions",
            headers={
                "Authorization": f"Token {self.token}",
                "Content-Type": "application/json",
            },
            json={
                "input": {
                    "prompt": prompt,
                    "aspect_ratio": aspect_ratio,
                    "output_format": "png",
                    "num_outputs": 1,
                    "go_fast": True,
                }
            },
            timeout=30,
        )

        if resp.status_code != 201:
            return {"status": "error", "error": f"Replicate error {resp.status_code}: {resp.text[:200]}"}

        prediction = resp.json()
        get_url = prediction["urls"]["get"]

        for _ in range(60):
            resp = requests.get(
                get_url,
                headers={"Authorization": f"Token {self.token}"},
                timeout=10,
            )
            prediction = resp.json()

            if prediction["status"] == "succeeded":
                image_url = prediction["output"][0]
                if download_image(image_url, output_path):
                    return {"status": "ok", "path": output_path}
                return {"status": "error", "error": "Falha ao descarregar imagem"}

            if prediction["status"] in ("failed", "canceled"):
                return {"status": "error", "error": prediction.get("error", "erro desconhecido")}

            time.sleep(0.5)

        return {"status": "error", "error": "timeout após 30s"}


# ── Backend: Stability AI ────────────────────────────────────────────────

class StabilityBackend:
    """Stable Diffusion 3 via Stability AI API."""

    def __init__(self):
        self.token = os.getenv("STABILITY_API_KEY")
        if not self.token:
            raise RuntimeError("STABILITY_API_KEY não definido no .env")

    def generate_one(self, prompt: str, output_path: str, aspect_ratio: str = "16:9") -> dict:
        resp = requests.post(
            "https://api.stability.ai/v2beta/stable-image/generate/sd3",
            headers={"Authorization": f"Bearer {self.token}"},
            files={"none": ""},
            data={
                "prompt": prompt,
                "output_format": "png",
                "aspect_ratio": aspect_ratio,
            },
            timeout=60,
        )

        if resp.status_code != 200:
            return {"status": "error", "error": f"Stability error {resp.status_code}: {resp.text[:200]}"}

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(resp.content)
        return {"status": "ok", "path": output_path}


# ── Backend: OpenAI DALL-E ────────────────────────────────────────────────

class OpenAIBackend:
    """DALL-E 3 via OpenAI API — $0.04-0.08/image."""

    def __init__(self):
        self.token = os.getenv("OPENAI_API_KEY")
        if not self.token:
            raise RuntimeError("OPENAI_API_KEY não definido no .env")

    def generate_one(self, prompt: str, output_path: str, aspect_ratio: str = "16:9") -> dict:
        size_map = {"16:9": "1792x1024", "9:16": "1024x1792", "1:1": "1024x1024"}
        size = size_map.get(aspect_ratio, "1792x1024")

        resp = requests.post(
            "https://api.openai.com/v1/images/generations",
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
            },
            json={
                "model": "dall-e-3",
                "prompt": prompt,
                "n": 1,
                "size": size,
                "quality": "standard",
            },
            timeout=60,
        )

        if resp.status_code != 200:
            return {"status": "error", "error": f"OpenAI error {resp.status_code}: {resp.text[:200]}"}

        data = resp.json()
        image_url = data["data"][0]["url"]

        if download_image(image_url, output_path):
            return {"status": "ok", "path": output_path}
        return {"status": "error", "error": "Falha ao descarregar imagem"}


# ── Factory ────────────────────────────────────────────────────────────────

BACKENDS = {
    "together":  TogetherBackend,  # ~$0.0027/img — o mais barato
    "replicate": ReplicateBackend, # ~$0.003/img
    "bfl":       BFLBackend,       # ~$0.014/img — oficial FLUX.2
    "stability": StabilityBackend, # ~$0.01/img
    "openai":    OpenAIBackend,    # ~$0.04-0.08/img
}


# ── Main ───────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Gera imagens para cada timestamp de um guião YouTube."
    )
    parser.add_argument(
        "input",
        help="Ficheiro JSON com prompts: [{\"timestamp\": \"0:00\", \"prompt\": \"...\"}, ...]",
    )
    parser.add_argument(
        "--backend",
        default="together",
        choices=list(BACKENDS.keys()),
        help="API backend (default: together — o mais barato, ~$0.0027/img)",
    )
    parser.add_argument(
        "--output-dir",
        default="./output",
        help="Diretório de output (default: ./output)",
    )
    parser.add_argument(
        "--aspect-ratio",
        default="16:9",
        help="Aspect ratio (default: 16:9)",
    )
    parser.add_argument(
        "--parallel",
        type=int,
        default=3,
        help="Gerações em paralelo (default: 3)",
    )
    args = parser.parse_args()

    load_env()

    # Carregar prompts JSON
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"ERRO: Ficheiro não encontrado: {args.input}")
        sys.exit(1)

    with open(input_path, encoding="utf-8") as f:
        entries = json.load(f)

    if not isinstance(entries, list):
        print("ERRO: O JSON deve ser uma lista de objetos [{timestamp, prompt}, ...]")
        sys.exit(1)

    print(f"Carregados {len(entries)} timestamps de {args.input}")
    print(f"Backend: {args.backend} | Output: {args.output_dir} | Ratio: {args.aspect_ratio}")

    # Custos estimados
    cost_map = {"together": 0.0027, "replicate": 0.003, "bfl": 0.014, "stability": 0.01, "openai": 0.04}
    est = len(entries) * cost_map.get(args.backend, 0.003)
    print(f"Custo estimado: ~${est:.3f} ({len(entries)} imagens)")

    # Inicializar backend
    backend_cls = BACKENDS[args.backend]
    backend = backend_cls()

    # Criar output dir
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    ok_count = 0
    fail_count = 0
    total = len(entries)

    def generate_entry(entry, index):
        timestamp = entry.get("timestamp", f"img_{index:03d}")
        prompt = entry.get("prompt", "")
        if not prompt:
            return index, {"status": "error", "error": "prompt vazio"}

        safe_name = timestamp.replace(":", "-").replace("/", "-").replace("\\", "-")
        output_path = str(output_dir / f"{safe_name}.png")

        result = backend.generate_one(prompt, output_path, args.aspect_ratio)
        return index, result

    start_time = time.time()

    if args.parallel > 1:
        with ThreadPoolExecutor(max_workers=args.parallel) as executor:
            futures = {
                executor.submit(generate_entry, entry, i): i
                for i, entry in enumerate(entries)
            }
            for future in as_completed(futures):
                idx, result = future.result()
                ts = entries[idx].get("timestamp", f"#{idx}")
                if result["status"] == "ok":
                    ok_count += 1
                    print(f"  [{ok_count}/{total}] {ts} OK {result['path']}")
                else:
                    fail_count += 1
                    print(f"  [{ok_count+fail_count}/{total}] {ts} FAIL {result['error']}")
    else:
        for i, entry in enumerate(entries):
            idx, result = generate_entry(entry, i)
            ts = entry.get("timestamp", f"#{idx}")
            if result["status"] == "ok":
                ok_count += 1
                print(f"  [{ok_count}/{total}] {ts} OK {result['path']}")
            else:
                fail_count += 1
                print(f"  [{ok_count+fail_count}/{total}] {ts} FAIL {result['error']}")

    elapsed = time.time() - start_time
    print(f"\nConcluído em {elapsed:.1f}s: {ok_count} OK, {fail_count} falhas de {total}")

    if fail_count > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
