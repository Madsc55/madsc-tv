#!/usr/bin/env python3
"""HEAD-only diagnosis for exact pre-existing playlist records. Never reads media."""
import concurrent.futures
import csv
import io
import hashlib
import http.client
import ipaddress
import json
import socket
import ssl
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "raporlar/ULUSAL_YAYIN_DNS_TLS_KAPSAM_2027-01-02.json"

def classify(status):
    return ("HTTP_OK_HEADERS_ONLY" if 200 <= status < 300 else
            "AUTH_REQUIRED" if status == 401 else
            "ACCESS_FORBIDDEN" if status == 403 else
            "ADDRESS_NOT_FOUND" if status in (404, 410) else
            "HEAD_NOT_SUPPORTED" if status in (405, 501) else
            "REDIRECT_NOT_FOLLOWED" if 300 <= status < 400 else
            "SERVER_ERROR" if 500 <= status < 600 else "OTHER_HTTP")

def inspect(row, lines, resolver=socket.getaddrinfo, connection=http.client.HTTPSConnection):
    result = {"name":row["name"],"host":row["host"],"line":row["line"],"playback_verified":False}
    if row.get("skip"):
        return {**result,"classification":"SKIPPED","reason":row["skip"]}
    i = row["line"] - 1
    if i < 0 or i+1 >= len(lines) or not lines[i].startswith("#EXTINF") or lines[i].rsplit(",",1)[-1] != row["name"]:
        raise ValueError("Playlist record changed")
    parts=urlsplit(lines[i+1])
    if (parts.scheme != "https" or parts.hostname != row["host"] or parts.port not in (None,443)
            or parts.username is not None or parts.password is not None or parts.query or parts.fragment
            or "[GEO-BLOCKED]" in row["name"]):
        return {**result,"classification":"SKIPPED","reason":"UNEXPECTED_SCOPE"}
    try:
        answers=resolver(parts.hostname,443,type=socket.SOCK_STREAM)
        if not answers or any(not ipaddress.ip_address(a[4][0]).is_global for a in answers):
            return {**result,"classification":"SKIPPED","reason":"NONPUBLIC_OR_EMPTY_DNS"}
        conn=connection(parts.hostname,443,timeout=6,context=ssl.create_default_context())
        try:
            conn.request("HEAD",parts.path or "/")
            response=conn.getresponse()
            try:
                status=response.status
                mime=(response.getheader("Content-Type") or "").split(";",1)[0]
                return {**result,"classification":classify(status),"http_status":status,"content_type":mime}
            finally:
                response.close()  # no read(), no redirects, no body or segment requests
        finally:
            conn.close()
    except ssl.SSLCertVerificationError:
        return {**result,"classification":"CERTIFICATE_INVALID"}
    except socket.gaierror:
        return {**result,"classification":"DNS_ERROR"}
    except (OSError,http.client.HTTPException):
        return {**result,"classification":"CONNECTION_UNAVAILABLE"}

def historical_rows(scope, data):
    """Only exact owner-history references from the verified existing CSV."""
    blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\x00" + data).hexdigest()
    if blob != scope["historical_blob"]:
        raise ValueError("Historical report snapshot mismatch")
    history = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    selected = []
    for item in scope["historical_metadata"]:
        host = item["host"]
        if not host.endswith(".trt.com.tr"):
            raise ValueError("Historical target is not an official TRT domain")
        matches = [r for r in history if r.get("Kanal") == item["name"]
                   and urlsplit(r.get("URL") or "").hostname == host]
        if len(matches) != 1:
            raise ValueError("Missing or duplicate historical record")
        selected.append(({"name":item["name"], "host":host, "line":1, "skip":None},
                         ["#EXTINF:-1," + item["name"], matches[0]["URL"]]))
    return selected

def main():
    scope=json.loads(SCOPE.read_text(encoding="utf-8"))
    data=(ROOT/"CALISANLAR.m3u").read_bytes()
    # The git object hash is the exact snapshot identity.
    blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()
    if blob != scope["playlist_blob"]:
        raise ValueError("Playlist snapshot mismatch")
    lines=data.decode("utf-8").splitlines()
    rows=scope["endpoint_metadata"]
    if len(rows)>25 or len({row["line"] for row in rows})!=len(rows):
        raise ValueError("Unexpected diagnostic scope")
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        results=list(pool.map(lambda row:inspect(row,lines),rows))
    if scope.get("historical_metadata"):
        historical = historical_rows(scope, (ROOT/"TEST_RAPORU.csv").read_bytes())
        if len(historical) > 5:
            raise ValueError("Unexpected historical scope")
        for row, historical_lines in historical:
            result = inspect(row, historical_lines)
            result["source"] = "historical_owner_report"
            results.append(result)
    report={"scope":"existing_playlist_and_exact_historical_HEAD_only","playlist_blob":blob,"results":results,
            "http_method":"HEAD","redirects_followed":0,"body_reads":0,"playback_verified":False}
    (ROOT/"ulusal_head_sonuc.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":
    main()
