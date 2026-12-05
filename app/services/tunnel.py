import io
import re
import subprocess
import zipfile
from pathlib import Path

import requests

CLOUDFLARED_URL = (
    "https://github.com/cloudflare/cloudflared/releases/latest/download/"
    "cloudflared-windows-amd64.exe"
)
TUNNEL_RE = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
NGROK_ZIP_URL = "https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip"
NGROK_RE = re.compile(r"https://[a-zA-Z0-9.-]+\.ngrok(?:-free)?\.(?:app|io)")


def binary_path(base_dir):
    return Path(base_dir) / "bin" / "cloudflared.exe"


def ensure_binary(base_dir):
    path = binary_path(base_dir)
    if path.exists() and path.stat().st_size > 1000000:
        return path

    path.parent.mkdir(parents=True, exist_ok=True)
    response = requests.get(
        CLOUDFLARED_URL,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=180,
        stream=True,
    )
    response.raise_for_status()
    with path.open("wb") as handle:
        for chunk in response.iter_content(chunk_size=128 * 1024):
            if chunk:
                handle.write(chunk)
    return path


def run_tunnel(executable, port):
    command = [
        str(executable),
        "tunnel",
        "--no-autoupdate",
        "--url",
        f"http://127.0.0.1:{port}",
    ]
    return subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )


def ngrok_binary_path(base_dir):
    return Path(base_dir) / "bin" / "ngrok.exe"


def ensure_ngrok(base_dir):
    path = ngrok_binary_path(base_dir)
    if path.exists() and path.stat().st_size > 1000000:
        return path

    path.parent.mkdir(parents=True, exist_ok=True)
    last_error = None
    for _ in range(3):
        try:
            response = requests.get(NGROK_ZIP_URL, timeout=180, stream=True)
            response.raise_for_status()
            payload = b"".join(chunk for chunk in response.iter_content(128 * 1024) if chunk)
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                path.write_bytes(archive.read("ngrok.exe"))
            return path
        except (requests.RequestException, zipfile.BadZipFile, KeyError) as exc:
            last_error = exc
    if last_error:
        raise last_error


def configure_ngrok(executable, token):
    result = subprocess.run(
        [str(executable), "config", "add-authtoken", token],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "ngrok error")


def run_ngrok(executable, port, domain=None):
    command = [str(executable), "http"]
    if domain:
        command += ["--domain", domain]
    command += [str(port)]
    return subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
