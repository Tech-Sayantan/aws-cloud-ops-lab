"""Optional real TLS over a local socket pair. Requires the OpenSSL 3 CLI."""
import socket
import ssl
import subprocess
import tempfile
from pathlib import Path
from threading import Thread

from demo import OLD, NEW, WILDCARD


def make_context(folder, label, name):
    cert, key = folder / (label + ".crt"), folder / (label + ".key")
    subprocess.run([
        "openssl", "req", "-new", "-x509", "-newkey", "rsa:2048",
        "-nodes", "-days", "1", "-subj", "/CN=" + name,
        "-addext", "subjectAltName=DNS:" + name,
        "-keyout", str(key), "-out", str(cert),
    ], check=True, capture_output=True)
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(cert, key)
    return server, cert


def try_request(server, client, host):
    left, right = socket.socketpair()
    left.settimeout(4)
    right.settimeout(4)
    seen = []
    errors = []

    def serve():
        try:
            with left, server.wrap_socket(left, server_side=True) as stream:
                request = stream.recv(1024)
                if request.startswith(b"GET /inventory "):
                    seen.append(True)
                    stream.sendall(b"HTTP/1.0 200 OK\r\nContent-Length: 2\r\n\r\nok")
        except OSError as error:
            errors.append(error)

    worker = Thread(target=serve)
    worker.start()
    try:
        with right, client.wrap_socket(right, server_hostname=host) as stream:
            stream.sendall(f"GET /inventory HTTP/1.0\r\nHost: {host}\r\n\r\n".encode())
            result = stream.recv(1024).split(b"\r\n")[0].decode()
    except ssl.SSLCertVerificationError as error:
        if "hostname mismatch" not in error.verify_message.lower():
            raise
        result = "hostname mismatch"
    finally:
        worker.join()
    if errors and result != "hostname mismatch":
        raise errors[0]
    return result, bool(seen)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        default, old_cert = make_context(Path(tmp), "old", WILDCARD)
        staging, new_cert = make_context(Path(tmp), "new", NEW)
        client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        for cert in (old_cert, new_cert):
            client.load_verify_locations(cafile=str(cert))

        def choose(stream, name, initial_context):
            if name == NEW:
                stream.context = staging

        for phase in ("before", "after"):
            if phase == "after":
                default.sni_callback = choose
            for name in (OLD, NEW):
                result = try_request(default, client, name)
                print(phase, name, result)
                mismatch = phase == "before" and name == NEW
                expected = ("hostname mismatch", False) if mismatch else ("HTTP/1.0 200 OK", True)
                if result != expected:
                    raise AssertionError((name, result, expected))


if __name__ == "__main__":
    main()
