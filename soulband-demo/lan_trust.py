"""LAN invitations: public trust data and optional short-lived one-use login code."""
import base64
import binascii
import json
import math
import re
import ssl
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit

from cryptography import x509
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization

PREFIX = "soulband://join/"
CONNECTION_REVISION = "20261210-join3"


def tls_failure(error):
    """Preserve OpenSSL's actual reason through httpx/httpcore exception wrappers."""
    pending=[error];seen=set();detail=str(error);code=None
    while pending:
        current=pending.pop()
        if id(current) in seen:continue
        seen.add(id(current))
        if isinstance(current,ssl.SSLCertVerificationError):
            detail=current.verify_message;code=current.verify_code;break
        pending.extend(v for v in (current.__cause__,current.__context__,*current.args) if isinstance(v,BaseException))
    if code is None and 'CERTIFICATE_VERIFY_FAILED' not in detail:return None
    text=detail.lower()
    if 'expired' in text:reason='证书已过期，请检查两台电脑时间并让宿主续期证书'
    elif 'not yet valid' in text:reason='证书尚未生效，请检查两台电脑的日期和时间'
    elif 'hostname mismatch' in text or 'ip address mismatch' in text:reason='地址与证书不匹配，请宿主关闭后重新开启联机并重新复制连接信息'
    elif 'issuer certificate' in text or 'self-signed' in text or 'unable to verify' in text:reason='证书签发者不受信任'
    else:reason='证书校验未通过'
    return {'reason':reason,'verify_code':code,'verify_detail':detail}


def address(value):
    value = value.strip()
    try:
        parsed = urlsplit(value)
        hostname, port = parsed.hostname, parsed.port
        if (parsed.scheme != "https" or not hostname or parsed.username is not None
                or parsed.password is not None or parsed.path not in ("", "/")
                or parsed.query or parsed.fragment or re.search(r"[\s<>\\]", value)):
            raise ValueError()
        hostname = hostname.encode("idna").decode("ascii").lower()
        if ":" in hostname:hostname = "[" + hostname + "]"
        return "https://" + hostname + (":" + str(port) if port is not None else "")
    except (ValueError, UnicodeError) as exc:
        raise ValueError("连接信息需要有效的 HTTPS 宿主地址") from exc


def certificate(pem):
    if not isinstance(pem, str) or len(pem) > 12000 or pem.count("-----BEGIN CERTIFICATE-----") != 1 or "PRIVATE KEY" in pem:
        raise ValueError("连接信息必须只包含宿主的单个公有 CA 证书")
    try:
        cert = x509.load_pem_x509_certificate(pem.encode("ascii"))
        if not cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca:
            raise ValueError("连接信息中的证书不是 CA")
        if not cert.extensions.get_extension_for_class(x509.KeyUsage).value.key_cert_sign:
            raise ValueError("证书不允许签发宿主证书")
        now = datetime.now(timezone.utc)
        if not cert.not_valid_before_utc <= now < cert.not_valid_after_utc:
            raise ValueError("宿主 CA 尚未生效或已过期")
        cert.verify_directly_issued_by(cert)
        return {"ca": cert.public_bytes(serialization.Encoding.PEM).decode("ascii"),
                "ca_sha256": cert.fingerprint(hashes.SHA256()).hex()}
    except (ValueError, TypeError, UnicodeError, x509.ExtensionNotFound, InvalidSignature, UnsupportedAlgorithm) as exc:
        raise ValueError("宿主公有 CA 无效、未生效或已过期") from exc


def invitation(base, pem):
    value = {"version": 1, "address": address(base), "ca": certificate(pem)["ca"]}
    return PREFIX + base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).decode()


def join_invitation(bases, pem, code, expires_at):
    bases=list(dict.fromkeys(address(v) for v in bases))
    if not bases or len(bases)>8 or not re.fullmatch(r'[A-Fa-f0-9]{10}',code):
        raise ValueError('加入邀请缺少有效地址或登录码')
    value={'version':2,'address':bases[0],'addresses':bases,'ca':certificate(pem)['ca'],
           'code':code.upper(),'expires_at':expires_at}
    return PREFIX+base64.urlsafe_b64encode(json.dumps(value,separators=(',',':')).encode()).decode()


def parse(value):
    value = value.strip()
    if not value.startswith(PREFIX) or len(value) > 20000:
        raise ValueError("请粘贴宿主在设备联机页复制的完整连接信息")
    try:
        payload = json.loads(base64.b64decode(value[len(PREFIX):], altchars=b"-_", validate=True))
        if not isinstance(payload,dict):raise ValueError()
        version=payload.get('version')
        expected={'version','address','ca'} if version==1 else {'version','address','addresses','ca','code','expires_at'}
        if set(payload)!=expected or type(version) is not int or version not in (1,2):
            raise ValueError()
        result={"address": address(payload["address"]), **certificate(payload["ca"])}
        if version==2:
            bases=payload['addresses'];code=payload['code'];expiry=payload['expires_at']
            if not isinstance(bases,list) or not 1<=len(bases)<=8 or not isinstance(code,str) or not re.fullmatch(r'[A-Fa-f0-9]{10}',code):raise ValueError()
            if not isinstance(expiry,(int,float)) or isinstance(expiry,bool) or not math.isfinite(expiry):raise ValueError()
            if expiry<=time.time():raise ValueError('expired invitation')
            bases=list(dict.fromkeys(address(v) for v in bases))
            if result['address']!=bases[0]:raise ValueError()
            result.update(addresses=bases,code=code.upper(),expires_at=expiry)
        return result
    except (ValueError, TypeError, AttributeError, binascii.Error) as exc:
        if str(exc)=='expired invitation':raise ValueError('加入邀请已过期，请宿主重新复制加入邀请') from exc
        raise ValueError("加入邀请不完整或证书无效，请让宿主重新复制") from exc


def context(pem):
    # Trust only the explicitly confirmed room CA for this connection, never the
    # member's local host CA or a globally modified/system trust store.
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cadata=certificate(pem)["ca"])
    return ctx
