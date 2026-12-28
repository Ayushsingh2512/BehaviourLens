"""Exercise signed delivery over an actual local TLS connection."""

import datetime as dt
import ipaddress
import json
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import operations
from db import Base, Record


def test_signed_outbox_reaches_controlled_tls_receiver(tmp_path, monkeypatch):
    private = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
    now = dt.datetime.now(dt.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(private.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(minutes=1))
        .not_valid_after(now + dt.timedelta(minutes=10))
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.DNSName("localhost"),
                    x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
                ]
            ),
            critical=False,
        )
        .sign(private, hashes.SHA256())
    )
    ca, keyfile = tmp_path / "local.crt", tmp_path / "local.key"
    ca.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    keyfile.write_bytes(
        private.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    key = "local-test-verification-key" * 2
    events: list[str] = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            identifier = self.headers["Idempotency-Key"]
            valid = operations.verify_signature(
                key,
                int(self.headers["X-BehaviourLens-Timestamp"]),
                identifier,
                body,
                self.headers["X-BehaviourLens-Signature"],
                now=int(time.time()),
            )
            if valid and identifier not in events:
                events.append(identifier)
            self.send_response(204 if valid else 403)
            self.end_headers()

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Receiver)
    listener = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    listener.load_cert_chain(ca, keyfile)
    httpd.socket = listener.wrap_socket(httpd.socket, server_side=True)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    engine = create_engine("sqlite:///" + str(tmp_path / "alerts.db"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)
    monkeypatch.setattr(operations, "Session", factory)
    monkeypatch.setenv("BL_KEY", Fernet.generate_key().decode())
    port = httpd.server_address[1]
    # Override destination admission in the fixture only. The production policy rejects loopback.
    monkeypatch.setattr(
        operations,
        "allowed",
        lambda *a, **kw: (f"https://127.0.0.1:{port}/", "localhost"),
    )
    client = httpx.Client
    trust = ssl.create_default_context(cafile=str(ca))
    monkeypatch.setattr(
        operations.httpx, "Client", lambda **kw: client(verify=trust, **kw)
    )
    settings = (
        operations.cipher()
        .encrypt(json.dumps({"key": key, "url": "https://approved.example/"}).encode())
        .decode()
    )
    try:
        with factory.begin() as session:
            run = Record(
                id="live-wire", project="lab", kind="run", data={"report": "CONFIRMED"}
            )
            session.add_all(
                [
                    run,
                    Record(
                        project="lab",
                        kind="hook",
                        data={"signing": True},
                        secret=settings,
                    ),
                ]
            )
            session.flush()
            operations.queue_alert(session, run)
        operations.deliver("alert-live-wire")
        operations.deliver("alert-live-wire")
        assert events == ["alert-live-wire"]
        with factory.begin() as session:
            assert session.get(Record, "live-wire").data["delivery"] == "Delivered"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=3)
        engine.dispose()
