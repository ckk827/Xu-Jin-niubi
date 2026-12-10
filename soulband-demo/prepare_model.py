"""Prepare an isolated official Ollama runtime; no installer, PATH edits or services."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import subprocess
import tempfile
import time
import urllib.request
import zipfile

import certifi
import cache_settings
import managed_ollama

ROOT = Path(__file__).resolve().parent
PROJECT_RUNTIME = ROOT.parent / "output" / "runtime" / "ollama"
LOCAL_APP_DATA = os.environ.get("LOCALAPPDATA") if os.name == "nt" else None
RUNTIME = cache_settings.root() / "ollama" if (LOCAL_APP_DATA or cache_settings.preferences().get("directory")) else PROJECT_RUNTIME
ARCHIVE_NAME = "ollama-windows-amd64.zip"
RELEASES = "https://github.com/ollama/ollama/releases"
VERSION = re.compile(r"v\d+\.\d+\.\d+(?:-[\w.\-]+)?", re.ASCII)
SERVICE = cache_settings.model_base_url()


def open_download(url, timeout=30):
    # Keep system/enterprise roots, and supplement Anaconda's default CA store.
    # Apply the same verified context to GitHub's redirected release assets.
    context = ssl.create_default_context()
    context.load_verify_locations(cafile=certifi.where())
    return urllib.request.urlopen(url, timeout=timeout, context=context)


def request(url, data=None, timeout=30):
    body = None if data is None else json.dumps(data).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data=body, headers={"User-Agent": "Soulband-local-setup", "Content-Type": "application/json"}), timeout=timeout) as response:
        return json.load(response)


def release_archive(version):
    if not VERSION.fullmatch(version):
        raise RuntimeError("无法确定 Ollama 官方发布版本")
    base = f"{RELEASES}/download/{version}/"
    with open_download(base + "sha256sum.txt") as response:
        for line in response.read().decode().splitlines():
            fields = line.split()
            if len(fields) == 2 and fields[1].lstrip("*./") == ARCHIVE_NAME:
                return base + ARCHIVE_NAME, fields[0].lower()
    raise RuntimeError("Ollama 官方校验文件缺少 Windows 运行包条目")


def matches_sha256(path, expected):
    if not path.is_file():
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest() == expected


def install_runtime():
    # Reuse an older installation's verified archive without launching its project-folder image.
    for folder in dict.fromkeys((RUNTIME, PROJECT_RUNTIME)):
        archive = folder / ARCHIVE_NAME
        if not archive.is_file():
            continue
        try:
            version = json.loads((folder / "source.json").read_text(encoding="utf-8"))["version"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if not isinstance(version, str) or not VERSION.fullmatch(version):
            continue
        url, expected = release_archive(version)
        if matches_sha256(archive, expected):
            print(f"复用已校验的 Ollama {version} 运行包", flush=True)
            break
    else:
        # Keep the archive and its checksum pinned to the same release.
        with open_download(f"{RELEASES}/latest") as response:
            version = response.geturl().rstrip("/").rsplit("/", 1)[-1]
        url, expected = release_archive(version)
        archive = RUNTIME / ARCHIVE_NAME
        if not matches_sha256(archive, expected):
            print(f"正在下载 Ollama {version} 官方运行包", flush=True)
            with tempfile.TemporaryDirectory(dir=RUNTIME, prefix="download-") as staging:
                partial = Path(staging) / ARCHIVE_NAME
                with open_download(url, timeout=60) as source, partial.open("wb") as target:
                    downloaded = 0
                    last_report = 0
                    while block := source.read(4 * 1024 * 1024):
                        target.write(block)
                        downloaded += len(block)
                        if downloaded - last_report >= 64 * 1024 * 1024:
                            print(f"Ollama 运行包已下载 {downloaded:,} 字节", flush=True)
                            last_report = downloaded
                if not matches_sha256(partial, expected):
                    raise RuntimeError("Ollama 官方运行包 SHA-256 校验失败")
                partial.replace(archive)
    print(f"正在解压 Ollama 到 {RUNTIME}", flush=True)
    with zipfile.ZipFile(archive) as zipped:
        names = zipped.namelist()
        resolved_runtime = RUNTIME.resolve()
        if "ollama.exe" not in names or any(not (RUNTIME / name).resolve().is_relative_to(resolved_runtime) for name in names):
            raise RuntimeError("Ollama 官方运行包内容异常")
        # The executable is the installation marker. Extract it after its dependencies.
        zipped.extractall(RUNTIME, (name for name in names if name != "ollama.exe"))
        with tempfile.TemporaryDirectory(dir=RUNTIME, prefix="install-") as staging:
            executable = Path(zipped.extract("ollama.exe", staging))
            executable.replace(RUNTIME / "ollama.exe")
    (RUNTIME / "source.json").write_text(json.dumps({"version": version, "url": url, "sha256": expected}), encoding="utf-8")


def ensure_service():
    custom = bool(cache_settings.preferences().get("directory"))
    models = RUNTIME / "models"
    if custom:
        managed_ollama.ensure_destination(models)
    try:
        available = request(SERVICE + "/api/tags", timeout=2)
        if custom and not managed_ollama.matches(models):
            raise RuntimeError("11435 已有非本软件管理的模型服务，无法确认下载目录；未开始下载，请先释放此端口")
        return available
    except OSError:
        pass
    RUNTIME.mkdir(parents=True, exist_ok=True)
    system_exe = shutil.which("ollama")
    exe = Path(system_exe) if system_exe else RUNTIME / "ollama.exe"
    if not exe.is_file():
        install_runtime()
    environment = os.environ.copy()
    environment["OLLAMA_HOST"] = SERVICE.removeprefix("http://")
    old_models = PROJECT_RUNTIME / "models"
    models = RUNTIME / "models"
    if not custom and not models.exists() and (old_models / "manifests").is_dir():
        models = old_models
    environment["OLLAMA_MODELS"] = str(models)
    if custom:
        temporary = cache_settings.root() / "tmp"; temporary.mkdir(parents=True, exist_ok=True)
        environment.update(OLLAMA_TMPDIR=str(temporary), TEMP=str(temporary), TMP=str(temporary))
    log_path = RUNTIME / "server.log"
    with log_path.open("ab") as log:
        log.seek(0, os.SEEK_END)
        log_start = log.tell()
        process = subprocess.Popen([str(exe), "serve"], cwd=exe.parent, env=environment, stdout=log, stderr=log,
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    (RUNTIME / "process.json").write_text(json.dumps({"pid": process.pid}), encoding="utf-8")
    if custom:
        managed_ollama.remember(process.pid, models)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        code = process.poll()
        if code is not None:
            with log_path.open("rb") as log:
                log.seek(log_start)
                output = log.read().decode("utf-8", errors="replace").lower()
            if "access is denied" in output or "permission denied" in output:
                raise RuntimeError(f"Ollama 启动时没有写入权限，请检查运行目录和用户目录。日志：{log_path}")
            raise RuntimeError(f"Ollama 启动退出（代码 {code}）。日志：{log_path}")
        try:
            return request(SERVICE + "/api/tags", timeout=2)
        except OSError:
            time.sleep(1)
    process.terminate()
    raise RuntimeError(f"Ollama 启动超时。日志：{log_path}")


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen2.5:7b")
    args = parser.parse_args()
    ensure_service()
    try:
        request(SERVICE + "/api/show", {"model": args.model})
        installed = True
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise
        installed = False
    if not installed:
        print("Pulling model:", args.model, flush=True)
        body = json.dumps({"model": args.model, "stream": True}).encode()
        with urllib.request.urlopen(urllib.request.Request(SERVICE + "/api/pull", data=body, headers={"Content-Type": "application/json"}), timeout=120) as response:
            last = ""
            last_percent = -5
            for line in response:
                value = json.loads(line)
                if "error" in value:
                    raise RuntimeError(value["error"])
                status = value.get("status", "")
                if status != last:
                    print(status, flush=True)
                    last = status
                    last_percent = -5
                total = value.get("total", 0)
                if total and (completed := value.get("completed")) is not None:
                    percent = min(100, completed * 100 // total)
                    if percent - last_percent >= 5 or (percent == 100 and last_percent < 100):
                        print(f"当前模型文件：{percent}%（{completed:,} / {total:,} 字节）", flush=True)
                        last_percent = percent
            if last != "success":
                raise RuntimeError("Model pull did not finish successfully")
        request(SERVICE + "/api/show", {"model": args.model})
    print(f"Ollama 已可使用模型 {args.model}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile) as exc:
        raise SystemExit(str(exc)) from None
