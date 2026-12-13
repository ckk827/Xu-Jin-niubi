"""Download TLS regressions with a local HTTPS server, without model downloads."""
from datetime import datetime, timedelta, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import ssl
import sys
import tempfile
import threading
import unittest
import urllib.error
from unittest.mock import Mock, patch
import zipfile
import uuid

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prepare_model


class RuntimeSetupTests(unittest.TestCase):
    def setUp(self):
        config = Path(__file__).parent / ".data" / ("prepare-cache-" + uuid.uuid4().hex) / "preferences.json"
        cache_env = patch.dict("os.environ", {"SOULBAND_CACHE_CONFIG": str(config)})
        cache_env.start()
        self.addCleanup(cache_env.stop)

    def test_verified_legacy_archive_is_extracted_to_user_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory) / "user-runtime"
            legacy = Path(directory) / "project-runtime"
            runtime.mkdir()
            legacy.mkdir()
            archive = legacy / prepare_model.ARCHIVE_NAME
            with zipfile.ZipFile(archive, "w") as zipped:
                zipped.writestr("ollama.exe", "test executable")
                zipped.writestr("lib/test.dll", "test dependency")
            (legacy / "source.json").write_text(json.dumps({"version": "v1.2.3"}), encoding="utf-8")
            checked = "https://example.invalid/verified.zip", hashlib.sha256(archive.read_bytes()).hexdigest()
            with patch.multiple(prepare_model, RUNTIME=runtime, PROJECT_RUNTIME=legacy), \
                    patch.object(prepare_model, "release_archive", return_value=checked) as release, \
                    patch.object(prepare_model, "open_download") as download:
                prepare_model.install_runtime()
            release.assert_called_once_with("v1.2.3")
            download.assert_not_called()
            self.assertEqual((runtime / "ollama.exe").read_text(), "test executable")
            self.assertEqual((runtime / "lib/test.dll").read_text(), "test dependency")

    def test_early_ollama_exit_reports_permission_failure_without_waiting(self):
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory)
            executable = runtime / "ollama.exe"
            executable.touch()

            def failing_process(*args, stdout, **kwargs):
                stdout.write(b"Error: open id_ed25519: Access is denied.\n")
                stdout.flush()
                return Mock(pid=123, poll=Mock(return_value=1))

            with patch.multiple(prepare_model, RUNTIME=runtime, PROJECT_RUNTIME=runtime), \
                    patch.object(prepare_model.shutil, "which", return_value=None), \
                    patch.object(prepare_model, "request", side_effect=ConnectionRefusedError) as request, \
                    patch.object(prepare_model.subprocess, "Popen", side_effect=failing_process), \
                    patch.object(prepare_model.time, "sleep") as sleep:
                with self.assertRaisesRegex(RuntimeError, "没有写入权限"):
                    prepare_model.ensure_service()
            request.assert_called_once()
            sleep.assert_not_called()


class DownloadTlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix="soulband-download-tls-")
        root = Path(cls.directory.name)
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
        now = datetime.now(timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(minutes=1))
                .not_valid_after(now + timedelta(days=1))
                .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
                .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
                .sign(key, hashes.SHA256()))
        cls.ca = root / "test-ca.pem"
        cls.ca.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        private = root / "test-key.pem"
        private.write_bytes(key.private_bytes(serialization.Encoding.PEM,
                                             serialization.PrivateFormat.PKCS8,
                                             serialization.NoEncryption()))

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/redirect":
                    self.send_response(302)
                    self.send_header("Location", "/asset")
                else:
                    self.send_response(200)
                self.end_headers()
                if self.path != "/redirect":
                    self.wfile.write(b"verified asset")

            def log_message(self, *args):
                pass

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server_context.load_cert_chain(cls.ca, private)
        cls.server.socket = server_context.wrap_socket(cls.server.socket, server_side=True)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls.directory.cleanup()

    def test_ca_bundle_works_when_default_store_has_no_issuer_and_after_redirect(self):
        empty_store = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        with patch.object(prepare_model.ssl, "create_default_context", return_value=empty_store), \
                patch.object(prepare_model.certifi, "where", return_value=str(self.ca)):
            with prepare_model.open_download(f"https://localhost:{self.port}/redirect", timeout=3) as response:
                self.assertEqual(response.read(), b"verified asset")
                self.assertTrue(response.url.endswith("/asset"))
        self.assertEqual(empty_store.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(empty_store.check_hostname)

    def test_untrusted_certificate_is_rejected(self):
        with self.assertRaises(urllib.error.URLError) as caught:
            prepare_model.open_download(f"https://localhost:{self.port}/asset", timeout=3)
        self.assertIsInstance(caught.exception.reason, ssl.SSLCertVerificationError)

    def test_trusted_certificate_with_wrong_hostname_is_rejected(self):
        with patch.object(prepare_model.certifi, "where", return_value=str(self.ca)):
            with self.assertRaises(urllib.error.URLError) as caught:
                prepare_model.open_download(f"https://127.0.0.1:{self.port}/asset", timeout=3)
        self.assertIsInstance(caught.exception.reason, ssl.SSLCertVerificationError)


if __name__ == "__main__":
    unittest.main()
