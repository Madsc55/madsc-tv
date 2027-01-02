#!/usr/bin/env python3
"""Read-only resolver / TLS handshake diagnostics. No HTTP or stream requests."""
import concurrent.futures
import datetime as dt
import ipaddress
import json
import socket
import ssl
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "raporlar/ULUSAL_YAYIN_DNS_TLS_KAPSAM_2027-01-02.json"
CONTROLS = ("www.szctv.com.tr", "www.akittv.com.tr", "github.com")
TIMEOUT = 5

def inspect_host(host, resolver=socket.getaddrinfo, connector=socket.create_connection,
                 context_factory=ssl.create_default_context):
    try:
        resolved = resolver(host, 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        kind = "DNS_TEMPORARY_FAILURE" if exc.errno == socket.EAI_AGAIN else (
            "DNS_NAME_NOT_FOUND" if exc.errno == socket.EAI_NONAME else "DNS_ERROR")
        return {"host": host, "dns": kind, "tls": "NOT_ATTEMPTED"}
    except OSError:
        return {"host": host, "dns": "DNS_ERROR", "tls": "NOT_ATTEMPTED"}
    # Never establish a connection to a nonpublic address or follow a redirect.
    addresses = list(dict.fromkeys(row[4][0] for row in resolved))
    if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
        return {"host": host, "dns": "NONPUBLIC_OR_EMPTY_ANSWER", "tls": "NOT_ATTEMPTED"}
    try:
        with connector((addresses[0], 443), timeout=TIMEOUT) as connection:
            with context_factory().wrap_socket(connection, server_hostname=host):
                return {"host": host, "dns": "RESOLVED", "tls": "CERTIFICATE_VALID"}
    except ssl.SSLCertVerificationError as exc:
        return {"host": host, "dns": "RESOLVED", "tls": "CERTIFICATE_INVALID",
                "verify_code": exc.verify_code, "verify_message": exc.verify_message}
    except ssl.SSLError:
        return {"host": host, "dns": "RESOLVED", "tls": "TLS_HANDSHAKE_ERROR"}
    except (TimeoutError, OSError):
        return {"host": host, "dns": "RESOLVED", "tls": "CONNECTION_UNAVAILABLE"}

def main():
    scope = json.loads(SCOPE.read_text(encoding="utf-8"))
    targets = scope["hosts"]
    names = [row["host"] for row in targets]
    if len(names) != len(set(names)) or len(names) > 25 or any(
            not host.isascii() or not host.replace(".", "").replace("-", "").isalnum()
            or "." not in host for host in names):
        raise ValueError("Unexpected diagnostic scope")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(inspect_host, [*CONTROLS, *names]))
    report = {"scope": "dns_tls_metadata_only", "source_playlist_blob": scope["playlist_blob"],
              "observed_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
              "controls": results[:len(CONTROLS)], "targets": results[len(CONTROLS):],
              "stream_requests": 0, "media_access": False, "playlist_modified": False,
              "playback_verified": False}
    output = ROOT / "ulusal_dns_tls_sonuc.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    if any(row["dns"] != "RESOLVED" for row in report["controls"]):
        raise SystemExit("Control DNS unavailable; do not interpret target failures as publisher outage.")

if __name__ == "__main__":
    main()
