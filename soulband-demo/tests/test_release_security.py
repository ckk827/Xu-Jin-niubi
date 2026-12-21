"""Release safeguards. All keys are isolated test fixtures."""
import json
import os
from pathlib import Path
import ssl
import sys
import uuid
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import serialization

ROOT = Path(__file__).resolve().parents[1]
ANDROID = ROOT.parent / "soulband-android"
sys.path.insert(0, str(ROOT))
import peer_desktop as peer
import prepare_tls


class ReleaseSecurityTests(unittest.TestCase):
    def test_copyable_error_does_not_echo_input(self):
        secrets = ["ABCDEF1234", "Bearer private-token", "Cookie: SID=secret",
                   "Authorization", "raw-form", r"C:\Users\private"]
        raw = " ".join(secrets)
        request = httpx.Request("POST", "https://host/?code=ABCDEF1234")
        response = httpx.Response(422, request=request, json={"detail": [{"input": raw}]})
        with self.assertRaises(httpx.HTTPStatusError) as error:
            response.raise_for_status()
        tls = ssl.SSLCertVerificationError(1, raw)
        tls.verify_code = 20
        tls.verify_message = "unable to get local issuer certificate " + raw
        for exc in (error.exception, RuntimeError(raw), tls, ValueError("CERTIFICATE_VERIFY_FAILED " + raw)):
            report = peer._safe_diagnostic_detail(exc)
            report["address"] = peer._diagnostic_address(str(request.url))
            for secret in secrets:
                self.assertNotIn(secret, json.dumps(report, ensure_ascii=False).replace("\\\\", "\\"))
        self.assertIn("422", peer._safe_diagnostic_detail(error.exception)["error"])
        result = peer._safe_diagnostic_detail(tls)["tls"]
        self.assertEqual(result["verify_code"], 20)
        self.assertEqual(result["verify_detail"], "unable to get local issuer certificate")
        self.assertEqual(peer._diagnostic_address("https://192.168.1.2:8766"), "https://192.168.1.2:8766")

    def test_transport(self):
        for frozen, edition in [(False, "user"), (True, "developer"), (True, ""), (False, "unknown")]:
            with self.subTest(frozen=frozen, edition=edition), patch.object(sys, "frozen", frozen, create=True), \
                    patch.dict(os.environ, SOULBAND_EDITION=edition, SOULBAND_ALLOW_HTTP="1"):
                peer._check_transport("https://192.168.1.1", False)
                with self.assertRaises(ValueError):
                    peer._check_transport("http://192.168.1.1", True)
        with patch.dict(os.environ, SOULBAND_EDITION="developer",
                        SOULBAND_DB=str(ROOT / "data/editions/user/room.sqlite3")):
            with self.assertRaises(ValueError):
                peer._check_transport("http://127.0.0.1", True)
        with patch.dict(os.environ, SOULBAND_EDITION="developer", SOULBAND_DB=""):
            peer._check_transport("http://192.168.1.1", True)
            for url, consent in [("http://192.168.1.1", False), ("http://8.8.8.8", True),
                                 ("http://user@127.0.0.1", True)]:
                with self.assertRaises(ValueError):
                    peer._check_transport(url, consent)

    def test_leaf_reuse_and_reissue(self):
        temp = ROOT / "tests/.data" / ("release-" + uuid.uuid4().hex)
        a, b = temp / "a", temp / "b"
        for folder in (a, b):
            prepare_tls.prepare(folder)
        cert, key = a / "server.crt", a / "server.key"
        original = cert.read_bytes()
        prepare_tls.prepare(a)
        self.assertEqual(original, cert.read_bytes())
        ca = x509.load_pem_x509_certificate((a / "ca.pem").read_bytes())
        for foreign_cert in (True, False):
            if foreign_cert:
                cert.write_bytes((b / cert.name).read_bytes())
            key.write_bytes((b / key.name).read_bytes())
            before = cert.read_bytes()
            prepare_tls.prepare(a)
            self.assertNotEqual(before, cert.read_bytes())
            leaf = x509.load_pem_x509_certificate(cert.read_bytes())
            leaf.verify_directly_issued_by(ca)
            self.assertEqual(leaf.public_key(), serialization.load_pem_private_key(key.read_bytes(), None).public_key())

    def test_export_user_ca_only(self):
        temp = ROOT / "tests/.data" / ("export-" + uuid.uuid4().hex)
        with patch.object(prepare_tls, "ROOT", temp):
            folder = temp / "data/editions/user/tls"
            target = temp / "package/ca.pem"
            with self.assertRaises(FileNotFoundError):
                prepare_tls.export_user_ca(target)
            prepare_tls.prepare(folder)
            prepare_tls.export_user_ca(target)
            public = (folder / "soulband-ca.crt").read_bytes()
            self.assertEqual(target.read_bytes(), public)
            (folder / "ca.pem").write_bytes(public + (folder / "ca.key").read_bytes())
            with self.assertRaises(ValueError):
                prepare_tls.export_user_ca(target)
            self.assertEqual(target.read_bytes(), public)

    def test_packaging(self):
        for path in (ROOT / "Build-Windows.ps1", ANDROID / "Build-APK.ps1"):
            script = path.read_text(encoding="utf-8")
            self.assertIn(r"data\editions\user\tls\ca.pem", script)
            self.assertIn("--export-user-ca", script)
            self.assertNotIn(r"data\tls", script)
            self.assertNotIn(".key", script)
        self.assertIn("Test-Path -LiteralPath $apkTarget", script)
        self.assertIn("$apkTarget, $false)", script)

    def test_launchers(self):
        for name in ("desktop.py", "Start-Secure.ps1", "Launch-MobileHost.ps1"):
            script = (ROOT / name).read_text(encoding="utf-8")
            self.assertRegex(script, r"uvicorn.*--no-proxy-headers")
        self.assertLess(script.index("-not $AllowInsecureDevTest"), script.index("Stop-SoulbandHost"))
        self.assertIn("$env:SOULBAND_EDITION -notin", script)
        self.assertIn("if ($env:SOULBAND_DB)", script)

    def test_android_policy(self):
        src = ANDROID / "app/src"
        for variant, expected in (("main", "false"), ("debug", "true")):
            config = ET.parse(src / variant / "res/xml/network_security_config.xml")
            self.assertEqual(config.find("base-config").get("cleartextTrafficPermitted"), expected)
        store = (src / "main/java/cn/soulband/app/Store.kt").read_text(encoding="utf-8")
        self.assertIn("NetworkSecurityPolicy.getInstance().isCleartextTrafficPermitted", store)
        self.assertIn("ApplicationInfo.FLAG_DEBUGGABLE", store)
        self.assertIn("require(Store.debugHttpEnabled())", store)
        self.assertIn("require(allowHttp)", store)
        self.assertLess(store.index("validateBase(base,"), store.index(".openConnection()"))
