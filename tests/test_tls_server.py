# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Him-Wang
"""test_tls_server.py — 自签证书生成与 TLS 握手（纯标准库）。"""

import os
import ssl
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
AGENT = os.path.normpath(os.path.join(HERE, "..", "agent"))
if AGENT not in sys.path:
    sys.path.insert(0, AGENT)

import tls_server  # noqa: E402

passed = 0
failed = 0


def check(name, condition):
    global passed, failed
    if condition:
        passed += 1
        print("  ok   %s" % name)
    else:
        failed += 1
        print("  FAIL %s" % name)


def main():
    print("\n" + "=" * 46)
    print(" tls_server.py 局域网 HTTPS 自查")
    print("=" * 46)

    d = tempfile.mkdtemp(prefix="olivia-tls-")
    cert_path = os.path.join(d, "cert.pem")
    key_path = os.path.join(d, "key.pem")
    cert, key = tls_server.generate_self_signed(
        host="127.0.0.1", lan_ip="192.168.1.7", days=30,
        cert_path=cert_path, key_path=key_path)

    check("证书 PEM 格式", cert.startswith("-----BEGIN CERTIFICATE-----"))
    check("私钥 PEM 格式", key.startswith("-----BEGIN RSA PRIVATE KEY-----"))
    check("证书落盘", os.path.isfile(cert_path) and os.path.getsize(cert_path) > 0)
    check("私钥落盘", os.path.isfile(key_path) and os.path.getsize(key_path) > 0)

    ctx = tls_server.ssl_context(cert_path, key_path)
    check("TLS 上下文 TLSv1.2+", ctx.minimum_version == ssl.TLSVersion.TLSv1_2)

    # 边界：若 p-1 被 e=65537 整除，phi 与 e 不互质，_modinv 会抛
    # "no modular inverse"——约 1/65537 概率下证书生成失败。
    # 修复后 _generate_prime_for_e 必须拒绝这种素数并重新生成。
    check("存在 e/phi 互质保障函数", hasattr(tls_server, "_generate_prime_for_e"))
    _orig_prime = tls_server._prime
    _calls = {"n": 0}
    def _patched_prime(bits):
        _calls["n"] += 1
        if _calls["n"] == 1:
            return 3395209823  # 32 位素数，已验证 (p-1)%65537==0
        return _orig_prime(bits)
    tls_server._prime = _patched_prime
    try:
        _k = tls_server._generate_rsa(64)
        _ok = (3395209823 not in (_k["p"], _k["q"]) and
               (_k["e"] * _k["d"]) % ((_k["p"] - 1) * (_k["q"] - 1)) == 1)
        check("e/phi 不互质素数被拒并重新生成（证书生成不偶发失败）", _ok)
    except Exception:
        check("e/phi 不互质素数被拒并重新生成（证书生成不偶发失败）", False)
    finally:
        tls_server._prime = _orig_prime

    # 真实握手：本地起一个 TLS 服务器，客户端连上拿一下证书
    import socket
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]

    def serve():
        try:
            conn, _ = listener.accept()
            with ctx.wrap_socket(conn, server_side=True) as s:
                s.recv(1)
        except Exception:
            pass
        finally:
            listener.close()

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    client_ctx = ssl.create_default_context()
    client_ctx.check_hostname = False
    client_ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=3) as raw:
            with client_ctx.wrap_socket(raw, server_hostname="localhost") as s:
                peer = s.getpeercert(binary_form=True)
                check("TLS 握手成功且拿到证书", bool(peer))
                check("握手证书非空", len(peer) > 100)
    except Exception as exc:
        check("TLS 握手成功且拿到证书", False)
        print("       handshake error: %s" % exc)
    t.join(timeout=3)

    print("\n" + "=" * 46)
    print(" 局域网 HTTPS 自查：%d 通过 / %d 失败" % (passed, failed))
    print("=" * 46 + "\n")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
