"""Real portable Ollama, two isolated cache roots; no models are downloaded."""
import importlib
import json
import os
from pathlib import Path
import sys
import uuid
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    executable = ROOT.parent / "output/runtime/ollama/ollama.exe"
    if not executable.is_file(): raise RuntimeError("This live check requires the existing portable Ollama executable")
    folder = ROOT / "tests/.data" / ("cache-runtime-live-" + uuid.uuid4().hex)
    folder.mkdir(parents=True)
    checks = []
    with patch.dict(os.environ, {"SOULBAND_CACHE_CONFIG": str(folder / "preferences.json")}):
        import cache_settings
        import managed_ollama
        cache_settings.save(str(folder / "第一个缓存"))
        import prepare_model
        importlib.reload(prepare_model)
        previous = prepare_model.request("http://127.0.0.1:11434/api/tags")
        try:
            with patch.object(prepare_model.shutil, "which", return_value=str(executable)):
                result = prepare_model.ensure_service()
            assert result["models"] == [], result
            first_models = cache_settings.root() / "ollama/models"
            assert first_models.is_dir(), first_models
            checks.append("real_ollama_empty_library_in_selected_directory")
            sentinel = first_models / "keep-user-file.bin"; sentinel.write_bytes(b"retain old cache")
            first_pid = json.loads(managed_ollama.record_path().read_text())["pid"]
            cache_settings.save(str(folder / "第二个缓存"))
            importlib.reload(prepare_model)
            with patch.object(prepare_model.shutil, "which", return_value=str(executable)):
                result = prepare_model.ensure_service()
            assert result["models"] == [], result
            assert (cache_settings.root() / "ollama/models").is_dir()
            assert json.loads(managed_ollama.record_path().read_text())["pid"] != first_pid
            checks.append("directory_switch_restarts_only_owned_ollama")
            assert sentinel.read_bytes() == b"retain old cache"
            checks.append("old_cache_preserved")
            assert prepare_model.request("http://127.0.0.1:11434/api/tags") == previous
            checks.append("existing_system_service_unchanged")
            report = {"checks": checks, "count": len(checks), "real_ollama_process": True, "models_downloaded": False, "runtime_executable": str(executable), "cache_directory": str(cache_settings.root())}
            (folder / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(report, ensure_ascii=False, indent=2))
        finally:
            managed_ollama.ensure_destination(folder / "stopped")


if __name__ == "__main__": main()
