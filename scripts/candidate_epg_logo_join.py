#!/usr/bin/env python3
"""Join existing discovery, artwork and XMLTV evidence; never approve or edit playlists."""
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

try:
    from .candidate_logo_report import candidate_identity, public_artwork_url
except ImportError:
    from candidate_logo_report import candidate_identity, public_artwork_url

ROOT=Path(__file__).resolve().parents[1]
DISCOVERY=ROOT/"madsc_kesif"
def load(path,default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default
def join_candidates(candidates, logos, guide, programmes):
    """Join metadata only. A shared stream digest is not a logo match."""
    by_identity = {}
    for row in logos:
        identity = candidate_identity(row)
        if identity is not None:
            by_identity.setdefault(identity, []).append(row)
    out=[]
    for c in candidates:
        if not isinstance(c, dict):
            continue
        raw_cid=c.get("channel_id","")
        cid=raw_cid.strip() if isinstance(raw_cid,str) else ""
        h=c.get("stream_sha256","")
        identity=candidate_identity(c)
        source=c.get("logo_url","")
        source=source.strip() if isinstance(source,str) else ""
        # A previous PNG for another URL or missing station identity is not evidence.
        expected_source=source if public_artwork_url(source) else ""
        matches=[row for row in by_identity.get(identity, [])
                 if row.get("source_logo","")==expected_source] if identity is not None else []
        logo=matches[0] if len(matches)==1 else {}
        if len(matches)>1:
            logo={"status":"AMBIGUOUS_LOGO_EVIDENCE","visual_match":"NOT_VERIFIED"}
        if identity is None:
            logo={"status":"IDENTITY_REVIEW_REQUIRED","visual_match":"NOT_VERIFIED"}
        epg_status=("PILOT_MATCH_WITH_PROGRAMMES" if cid in guide and programmes[cid]>0
                    else "PILOT_ID_NO_PROGRAMMES" if cid in guide
                    else "NOT_IN_FIVE_CHANNEL_PILOT")
        logo_status=logo.get("status","NOT_PREPARED")
        out.append({"channel":c.get("channel",""),"stream_sha256":h,"channel_id":cid,
                    "epg_pilot_status":epg_status,"logo_status":logo_status,
                    "logo_visual_match":logo.get("visual_match","NOT_VERIFIED"),
                    "broadcast_status":"SEE_EXISTING_DISCOVERY_AND_CONTINUITY_REPORTS",
                    "sweden_ibo_status":"NOT_DEVICE_VERIFIED",
                    "playlist_approved":False,
                    "ready_for_playlist":False})
    return out


def main():
    logos=load(DISCOVERY/"candidate_logos.json",{}).get("results",[])
    candidates=load(DISCOVERY/"logo_candidates.json",[])
    epg=ROOT/"epg/ibo-test-epg.xml"
    if not epg.exists(): raise RuntimeError("EPG pilot missing")
    root=ET.parse(epg).getroot()
    if root.tag!="tv": raise RuntimeError("Invalid XMLTV")
    guide={x.get("id") for x in root.findall("channel")}
    programmes=Counter(x.get("channel") for x in root.findall("programme"))
    out=join_candidates(candidates,logos,guide,programmes)
    report={"checked_utc":datetime.now(timezone.utc).isoformat(),
            "source_candidates":len(candidates),"candidate_results":out,
            "pilot_epg_channels":len(guide),
            "notes":["Five-channel XMLTV pilot is not full production EPG coverage.",
                     "Logo PNG preparation does not prove on-air identity.",
                     "Broadcast evidence remains in existing test reports; no implicit pass.",
                     "Never changes playlists, logos, EPG or approval decisions."]}
    target=DISCOVERY/"candidate_epg_logo_join.json"
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"candidates":len(out),"report":str(target),"approved":0}))
if __name__=="__main__":main()
