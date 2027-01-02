#!/usr/bin/env python3
"""Read-only discovery of public Turkish-TV catalogue repository metadata.

This does not retrieve playlists, stream manifests, media, tokens, or channel
addresses. A catalogue candidate is not publisher permission or playback proof.
"""
import argparse
import ast
import datetime as dt
import hashlib
import json
import os
from functools import partial
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import unicodedata
from pathlib import Path

QUERIES = (
    "iptv turkey", "iptv turkiye", "iptv türkçe", "m3u türk",
    "turkish tv playlist", "türk tv almanya", "türkçe tv kktc",
    "turkish tv diaspora", "türk tv avrupa",
    "tr iptv m3u", "tr iptv m3u8", "türkiye iptv m3u",
    "türkiye iptv m3u8", "türk iptv", "türkçe m3u8",
    "turkish iptv m3u", "turkish live tv m3u8", "türk kanalları",
    "türk tv isveç", "türkiye tv kanalları",
    "iptv türkiye", "iptv turkce", "m3u turk", "turk tv almanya", "turkce tv kktc",
    "turk tv avrupa", "turkiye iptv m3u", "turkiye iptv m3u8", "turk iptv",
    "turkce m3u8", "turk kanallari", "turk tv isvec", "turkiye tv kanallari",
)
MAX_REPOS_PER_QUERY = 20
MAX_GITHUB_TREES = 12
MAX_GITHUB_SEARCHES = 4
MAX_GITLAB_SEARCHES = 9
MAX_GITLAB_TREES = 12
GITLAB_TREE_PAGE_SIZE = 100
MAX_SCAN_SECONDS = 300
MAX_CATALOG_FILES_PER_REPO = 20
MAX_FILE_HISTORY_REQUESTS = 30
MAX_FILE_HISTORY_SECONDS = 120
UA = "MADSC-TV public catalogue metadata discovery"
DENIED = re.compile(r"(^|[/ _.-])(radio|radyo|sifreli|ucretli|yabanci|abonelik|vod|movies?|adult|xxx|premium|xtream|cccam|iptv-?panel|mac-?portal)([/ _.-]|$)", re.I)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_json(url, github_token=None):
    """Allow only documented public repository metadata API endpoints."""
    parts = urllib.parse.urlsplit(url)
    allowed = (
        parts.netloc == "api.github.com"
        and (parts.path == "/search/repositories"
             or re.fullmatch(r"/repos/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/git/trees/[A-Za-z0-9_.%/-]+", parts.path))
        or parts.netloc == "gitlab.com"
        and (parts.path == "/api/v4/projects"
             or re.fullmatch(r"/api/v4/projects/[A-Za-z0-9_.-]+(?:%2F[A-Za-z0-9_.-]+)+/repository/tree", parts.path))
    )
    # List-commits metadata only: no individual commit/diff endpoint or file body.
    github_history = parts.netloc == "api.github.com" and bool(re.fullmatch(
        r"/repos/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/commits", parts.path))
    gitlab_history = parts.netloc == "gitlab.com" and bool(re.fullmatch(
        r"/api/v4/projects/[A-Za-z0-9_.-]+(?:%2F[A-Za-z0-9_.-]+)+/repository/commits", parts.path))
    if github_history or gitlab_history:
        params = urllib.parse.parse_qs(parts.query, keep_blank_values=True)
        ref_key = "sha" if github_history else "ref_name"
        allowed = (set(params) == {"path", "per_page", ref_key}
                   and all(len(v) == 1 for v in params.values())
                   and params.get("per_page") == ["1"]
                   and bool(params.get(ref_key, [""])[0])
                   and len(params[ref_key][0]) <= 128
                   and safe_catalog_path(params.get("path", [""])[0]))
    if parts.scheme != "https" or not allowed:
        raise ValueError("Metadata endpoint not permitted")
    headers = {"User-Agent": UA, "Accept": "application/json"}
    if parts.netloc == "api.github.com" and github_token:
        if parts.path == "/search/repositories" and "is:public" not in urllib.parse.parse_qs(parts.query).get("q", [""])[0].split():
            raise ValueError("Authenticated search must be public-only")
        headers["Authorization"] = "Bearer " + github_token
    req = urllib.request.Request(url, headers=headers)
    # Official read-only Actions token is optional, GitHub only; no fallback or retries.
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=12) as response:
        if urllib.parse.urlsplit(response.geturl()).netloc != parts.netloc:
            raise ValueError("Unexpected metadata redirect")
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Metadata response too large")
        return json.loads(raw)


def turkish_fold(text):
    """Match Turkish letter variants without losing original catalogue names."""
    normalized = unicodedata.normalize("NFKD", text.casefold().replace("ı", "i"))
    return "".join(c for c in normalized if not unicodedata.combining(c))


def safe_catalog_path(path):
    path = str(path)
    lower = path.lower()
    if not lower.endswith((".m3u", ".m3u8")):
        return False
    if path.startswith("/") or ".." in path.split("/") or DENIED.search(turkish_fold(path)):
        return False
    # Individual generated stream manifests are not catalogues.
    if lower.startswith("segments/"):
        return False
    if lower.startswith("streams/") and not re.fullmatch(r"streams/[a-z]{2,3}\.m3u", lower):
        return False
    return len(path) <= 200


def query_plan(today, budget, query_batch=0):
    """Cover every rotating term across consecutive days, without raising request limits."""
    if not isinstance(query_batch, int) or isinstance(query_batch, bool) or not 0 <= query_batch <= 10:
        raise ValueError("Invalid bounded query batch")
    remainder = QUERIES[1:]
    width = min(budget - 1, len(remainder))
    start = (today.toordinal() + query_batch) * width % len(remainder)
    return (QUERIES[0],) + tuple(remainder[(start + i) % len(remainder)] for i in range(width))


def turkish_filename_hint(path):
    """A name hint only: it does not prove catalogue content, language or authorization."""
    text = turkish_fold(path)
    return bool(re.search(r"(^|[^a-z0-9])(tr|tur|turk|turkiye|turkce|turkish|turkey|kktc|turkkanallari|turkcekanallar(?:i)?|turktv|turkiyetv|turkiptv|turkiyeiptv|turkceiptv)([^a-z0-9]|$)", text))


def turkish_character_hint(path):
    """Accent preference is limited to already recognized Turkish name hints."""
    return turkish_filename_hint(path) and bool(re.search(r"[çğıİöşüÇĞÖŞÜ]", unicodedata.normalize("NFC", path)))


def metadata_date(stamp):
    """Parse an API date strictly, avoiding lexicographic malformed/future dates."""
    if not isinstance(stamp, str):
        return None
    try:
        if len(stamp) == 10:
            return dt.date.fromisoformat(stamp)
        value = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if value.tzinfo is None:
            return None
        return value.astimezone(dt.timezone.utc).date()
    except (ValueError, OverflowError):
        return None


def declared_upstream_hints(description, registered_projects):
    """Recognize stated dependencies on registered project names, not content proof."""
    if not isinstance(description, str):
        return []
    text = turkish_fold(description)[:2000]
    # Require explicit provenance wording; a casual mention or comparison is insufficient.
    clues = r"(?:rebuilt|built|generated|derived|copied|sourced|mirrored|forked)\s+(?:daily\s+)?from|based\s+on|matched\s+to|mirror\s+of|fork\s+of|turetilmis|kaynak\s+olarak"
    results = []
    for project in sorted(registered_projects):
        owner_repo = project.partition(":")[2]
        owner = owner_repo.split("/")[0]
        if not owner:
            continue
        name = r"(?<![a-z0-9])" + re.escape(owner) + r"(?![a-z0-9])"
        if re.search(r"(?:" + clues + r")[^\n]{0,80}" + name, text):
            results.append(project)
    return results


def catalogue_blob_identity(entry, platform):
    """Use only the Git tree's ordinary-file blob ID as an exact-content hint.

    GitHub uses 'sha', GitLab uses 'id'. A missing, invalid, zero or symbolic
    link ID cannot establish equality. Hash lengths distinguish algorithms.
    No blob or playlist content is fetched.
    """
    if entry.get("type") != "blob" or entry.get("mode") not in (None, "100644", "100755"):
        return None
    if platform not in ("github", "gitlab"):
        return None
    raw = entry.get("sha" if platform == "github" else "id")
    if not isinstance(raw, str) or not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", raw):
        return None
    if set(raw) == {"0"}:
        return None
    return ("git-sha1:" if len(raw) == 40 else "git-sha256:") + raw.lower()


def catalogue_content_summary(rows):
    """Equal valid Git blob IDs identify copies, not independent/authorized sources.

    Retain every path and report its aliases. Unidentified files remain separate
    provisional candidates; they must never be treated as known distinct content.
    """
    groups = {}
    unknown = 0
    total = 0
    for row in rows:
        for path in row["catalogue_paths"]:
            total += 1
            identity = row.get("catalogue_blob_identities", {}).get(path)
            if identity is None:
                unknown += 1
                continue
            groups.setdefault(identity, []).append({
                "platform": row["platform"], "repository": row["repository"],
                "branch": row["branch"], "path": path})
    aliases = [{"blob_identity": identity, "members": sorted(members, key=lambda x: (
                    x["platform"], x["repository"].casefold(), x["branch"], x["path"]))}
               for identity, members in sorted(groups.items()) if len(members) > 1]
    duplicates = sum(len(group["members"]) - 1 for group in aliases)
    return {"scope": "git_tree_blob_metadata_only", "candidate_paths": total,
            "identified_paths": total - unknown, "unidentified_paths": unknown,
            "known_distinct_blob_ids": len(groups), "exact_duplicate_paths": duplicates,
            "duplicate_group_count": len(aliases),
            "distinct_content_upper_bound": len(groups) + unknown,
            "duplicate_groups": aliases, "independence_verified": False,
            "source_or_playback_verified": False}


def reviewed_catalogue_index(path):
    """Read the explicit prior provenance-review ledger, not candidate contents."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("scope") != "catalogue_path_and_public_repository_readme_metadata_only":
        raise ValueError("Invalid reviewed catalogue ledger scope")
    rows = data.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Invalid reviewed catalogue ledger rows")
    reviewed = set()
    reviewed_paths = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Malformed reviewed catalogue row")
        platform, repo = row.get("platform"), row.get("repo")
        if (platform not in ("github", "gitlab") or not isinstance(repo, str)
                or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+", repo)
                or any(part in (".", "..") for part in repo.split("/"))
                or (platform == "github" and len(repo.split("/")) != 2)):
            raise ValueError("Invalid reviewed repository identity")
        identity = platform + ":" + repo.casefold()
        path = row.get("path")
        if not isinstance(path, str) or not safe_catalog_path(path) or (identity, path) in reviewed_paths:
            raise ValueError("Invalid or duplicate reviewed catalogue path")
        reviewed_paths.add((identity, path))
        reviewed.add(identity)
    if data.get("reviewed_file_paths") != len(rows) or data.get("reviewed_repository_count") != len(reviewed):
        raise ValueError("Reviewed catalogue ledger count mismatch")
    return {"projects": reviewed, "paths": reviewed_paths}


def reviewed_project_hints(path):
    return reviewed_catalogue_index(path)["projects"]


def catalogue_path_growth(report, reviewed_index):
    """Count exact candidate file paths against the prior review ledger.

    Newly found path is not a newly approved catalogue or different content.
    A new path inside an already reviewed repository remains new.
    """
    prior = reviewed_index["paths"]
    current = {(row["platform"] + ":" + row["repository"].casefold(), path)
               for row in report["candidates"] for path in row["catalogue_paths"]}
    new = current - prior
    return {"previously_reviewed_paths": len(prior), "current_unique_candidate_paths": len(current),
            "previously_reviewed_in_current": len(current & prior),
            "new_candidate_paths": len(new), "cumulative_candidate_paths": len(prior | current),
            "new_paths_in_reviewed_repositories": sum(repo in reviewed_index["projects"] for repo, _ in new),
            "verified_new_sources":0, "registry_modified":False}


def collect(fetch=read_json, today=None, clock=time.monotonic, registered_projects=None, query_batch=0,
            reviewed_projects=None):
    today = today or dt.datetime.now(dt.timezone.utc).date()
    registered_projects = set(registered_projects or ())
    reviewed_projects = set(reviewed_projects or ())
    since = (today - dt.timedelta(days=90)).isoformat()
    repos = {}
    errors = []
    stopped = set()
    deadline = clock() + MAX_SCAN_SECONDS
    search_attempts = {"github": 0, "gitlab": 0}
    search_successes = {"github": 0, "gitlab": 0}
    # Keep the baseline on both platforms; rotate all remaining terms within existing budgets.
    plans = {"github": query_plan(today, MAX_GITHUB_SEARCHES, query_batch),
             "gitlab": query_plan(today, MAX_GITLAB_SEARCHES, query_batch)}
    for query in QUERIES:
        for platform in ("github", "gitlab"):
            if query not in plans[platform]:
                continue
            if platform in stopped or clock() >= deadline:
                continue
            if platform == "github":
                url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode(
                    {"q": query + " is:public pushed:>=" + since, "sort": "updated", "order": "desc",
                     "per_page": MAX_REPOS_PER_QUERY}
                )
            else:
                url = "https://gitlab.com/api/v4/projects?" + urllib.parse.urlencode(
                    {"search": query, "visibility": "public", "order_by": "last_activity_at",
                     "sort": "desc", "per_page": MAX_REPOS_PER_QUERY}
                )
            try:
                search_attempts[platform] += 1
                data = fetch(url)
                items = data.get("items", []) if platform == "github" and isinstance(data, dict) else data if platform == "gitlab" else None
                if not isinstance(items, list):
                    raise ValueError("Malformed repository response")
                search_successes[platform] += 1
                for item in items[:MAX_REPOS_PER_QUERY]:
                    if not isinstance(item, dict):
                        continue
                    if item.get("archived"):
                        continue
                    if platform == "github" and (item.get("private") is not False or item.get("visibility", "public") != "public"):
                        continue
                    if platform == "gitlab" and item.get("visibility") != "public":
                        continue
                    name = item.get("full_name") if platform == "github" else item.get("path_with_namespace")
                    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+", name):
                        continue
                    if platform == "github" and len(name.split("/")) != 2:
                        continue
                    if any(part in (".", "..") for part in name.split("/")) or DENIED.search(turkish_fold(name)):
                        continue
                    stamp = item.get("pushed_at") if platform == "github" else item.get("last_activity_at")
                    stamp_date = metadata_date(stamp)
                    if stamp_date is None or not dt.date.fromisoformat(since) <= stamp_date <= today:
                        continue
                    key = (platform, name.casefold())
                    if key not in repos:
                        repos[key] = {"platform": platform, "repository": name, "updated": stamp,
                                      "branch": item.get("default_branch", "main"),
                                      "repository_page": ("https://github.com/" if platform == "github" else "https://gitlab.com/") + name,
                                      "query_matches": [], "catalogue_paths": [], "turkish_filename_hints": [], "turkish_character_hints": [],
                                      "fork_or_mirror_hint": (item.get("fork") is True or bool(item.get("forked_from_project")) or bool(item.get("mirror_url"))),
                                      "declared_upstream_hints": declared_upstream_hints(item.get("description"), registered_projects),
                                      "previously_reviewed_project_hint": platform + ":" + name.casefold() in reviewed_projects,
                                      "status": "SOURCE_CANDIDATE_NOT_VERIFIED"}
                    if query not in repos[key]["query_matches"]:
                        repos[key]["query_matches"].append(query)
            except (OSError, ValueError, TypeError) as exc:
                errors.append({"platform": platform, "query": query, "error": type(exc).__name__,
                               "http_status": getattr(exc, "code", None)})
                if getattr(exc, "code", None) in (401, 403, 429):
                    stopped.add(platform)
    rows = sorted(repos.values(), key=lambda x: (x["updated"], x["repository"]), reverse=True)
    tree_attempts = {"github": 0, "gitlab": 0}
    for platform, maximum in (("github", MAX_GITHUB_TREES), ("gitlab", MAX_GITLAB_TREES)):
        platform_rows = [r for r in rows if r["platform"] == platform]
        # A reviewed project is deprioritized, never deleted from the results.
        # New projects receive scarce tree requests before rechecking known candidates.
        platform_rows.sort(key=lambda r: (r["platform"] + ":" + r["repository"].casefold() in registered_projects
                                         or bool(r["declared_upstream_hints"]) or r["fork_or_mirror_hint"],
                                         r["previously_reviewed_project_hint"],
                                         not turkish_filename_hint(r["repository"])))
        for row in platform_rows:
            if platform in stopped:
                row["tree_status"] = "NOT_CHECKED_PLATFORM_STOPPED"
                continue
            if clock() >= deadline:
                row["tree_status"] = "NOT_CHECKED_TIME_BUDGET"
                continue
            if tree_attempts[platform] >= maximum:
                row["tree_status"] = "NOT_CHECKED_REPO_LIMIT"
                continue
            branch = row["branch"]
            if not isinstance(branch, str) or not branch or len(branch) > 128:
                row["tree_status"] = "NOT_CHECKED_INVALID_BRANCH"
                continue
            if platform == "github":
                url = "https://api.github.com/repos/" + row["repository"] + "/git/trees/" + urllib.parse.quote(branch, safe="") + "?recursive=1"
            else:
                url = ("https://gitlab.com/api/v4/projects/" + urllib.parse.quote(row["repository"], safe="")
                       + "/repository/tree?" + urllib.parse.urlencode({"recursive": "true", "ref": branch,
                                                                       "per_page": GITLAB_TREE_PAGE_SIZE}))
            try:
                tree_attempts[platform] += 1
                data = fetch(url)
                entries = data.get("tree") if platform == "github" and isinstance(data, dict) else data if platform == "gitlab" else None
                if not isinstance(entries, list):
                    raise ValueError("Malformed tree")
                path_identities = {}
                for entry in entries:
                    if (not isinstance(entry, dict) or entry.get("type") != "blob"
                            or not isinstance(entry.get("path"), str) or not safe_catalog_path(entry["path"])):
                        continue
                    path = entry["path"]
                    identity = catalogue_blob_identity(entry, platform)
                    # Conflicting or incomplete metadata for one path is ambiguous.
                    path_identities.setdefault(path, set()).add(identity)
                paths = set(path_identities)
                row["catalogue_paths"] = sorted(paths, key=lambda p: (not turkish_filename_hint(p), not turkish_character_hint(p), turkish_fold(p), p))[:MAX_CATALOG_FILES_PER_REPO]
                row["catalogue_blob_identities"] = {
                    path: next(iter(path_identities[path])) if len(path_identities[path]) == 1 else None
                    for path in row["catalogue_paths"]}
                row["turkish_filename_hints"] = [p for p in row["catalogue_paths"] if turkish_filename_hint(p)]
                row["turkish_character_hints"] = [p for p in row["catalogue_paths"] if turkish_character_hint(p)]
                # A maximum-sized GitLab page may have more entries. Never call that exhaustive.
                row["tree_truncated"] = (bool(data.get("truncated")) if platform == "github"
                                         else len(entries) >= GITLAB_TREE_PAGE_SIZE)
                row["path_limit_reached"] = len(paths) > MAX_CATALOG_FILES_PER_REPO
                row["tree_status"] = "PARTIAL_METADATA" if row["tree_truncated"] or row["path_limit_reached"] else "METADATA_READ"
            except (OSError, ValueError, TypeError) as exc:
                row["tree_status"] = "TREE_ERROR"
                row["tree_error"] = type(exc).__name__
                row["tree_http_status"] = getattr(exc, "code", None)
                if getattr(exc, "code", None) in (401, 403, 429):
                    stopped.add(platform)
    return {"checked_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "scope": "public_repository_metadata_only", "lookback_days": 90, "query_batch": query_batch,
            "catalogue_repositories": len(rows),
            "reviewed_project_priority": {
                "ledger_repository_count": len(reviewed_projects),
                "reviewed_repository_candidates": sum(r["previously_reviewed_project_hint"] for r in rows),
                "unreviewed_repository_candidates": sum(not r["previously_reviewed_project_hint"] for r in rows),
                "reviewed_trees_read": sum(r["previously_reviewed_project_hint"] and r.get("tree_status") in
                                           ("METADATA_READ", "PARTIAL_METADATA") for r in rows),
                "unreviewed_trees_read": sum(not r["previously_reviewed_project_hint"] and r.get("tree_status") in
                                             ("METADATA_READ", "PARTIAL_METADATA") for r in rows),
                "source_or_playback_verified": False},
            "catalogue_paths_found": sum(len(x["catalogue_paths"]) for x in rows),
            "catalogue_content_identity": catalogue_content_summary(rows),
            "turkish_filename_hint_count": sum(len(x["turkish_filename_hints"]) for x in rows),
             "turkish_character_filename_hint_count": sum(len(x["turkish_character_hints"]) for x in rows),
            "search_coverage": {p: {"planned": len(plans[p]), "available_queries": len(QUERIES),
                                     "selected_queries": list(plans[p]), "attempted": search_attempts[p],
                                     "responses_read": search_successes[p], "trees_attempted": tree_attempts[p],
                                     "stopped": p in stopped} for p in search_attempts},
            "time_budget_reached": clock() >= deadline,
            "candidates": rows, "errors": errors,
            "channel_count": None, "playback_verified": False,
            "playlist_modified": False}


def catalogue_project_hint(url):
    """Infer a repository family from public catalogue URL structure.
    A Pages hosting convention is a hint, not proof of common authorship.
    Unrecognized hosts are grouped separately, not called independent projects.
    """
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").casefold()
    path = [x for x in parts.path.split("/") if x]
    valid = lambda x: bool(re.fullmatch(r"[A-Za-z0-9_.-]+", x)) and x not in (".", "..")
    if parts.scheme in ("https", "http") and not parts.username and not parts.password:
        if host == "raw.githubusercontent.com" and len(path) >= 4 and all(valid(x) for x in path[:2]):
            return "github:" + "/".join(path[:2]).casefold()
        if host.endswith(".github.io") and len(path) >= 2:
            owner = host[:-len(".github.io")]
            if valid(owner) and valid(path[0]):
                return "github:" + owner + "/" + path[0].casefold()
        if host == "gitlab.com" and "-" in path:
            i = path.index("-")
            if i >= 2 and path[i+1:i+2] == ["raw"] and len(path) >= i+4 and all(valid(x) for x in path[:i]):
                return "gitlab:" + "/".join(path[:i]).casefold()
    return None


def source_growth_summary(report, inventory, target=306):
    """Compare repository identity hints, never download catalogue contents.
    New paths in a registered project and forks must not inflate the target.
    No metadata-only candidate is counted as a verified new source.
    """
    groups = {}
    unknown = 0
    for row in inventory["sources"]:
        project = row["project_hint"]
        if project is None:
            unknown += 1
        else:
            groups[project] = groups.get(project, 0) + 1
    counts = {"REGISTERED_PROJECT_HINT": 0, "FORK_OR_MIRROR_HINT": 0, "DECLARED_REGISTERED_UPSTREAM_HINT": 0,
              "UNREGISTERED_REPOSITORY_NOT_VERIFIED": 0}
    path_counts = dict.fromkeys(counts, 0)
    for row in report["candidates"]:
        project = row["platform"] + ":" + row["repository"].casefold()
        if project in groups:
            relation = "REGISTERED_PROJECT_HINT"
        elif row.get("fork_or_mirror_hint") is True:
            relation = "FORK_OR_MIRROR_HINT"
        elif row.get("declared_upstream_hints"):
            relation = "DECLARED_REGISTERED_UPSTREAM_HINT"
        else:
            relation = "UNREGISTERED_REPOSITORY_NOT_VERIFIED"
        row["registry_relation"] = relation
        counts[relation] += 1
        path_counts[relation] += len(row["catalogue_paths"])
    return {"target_registered_catalogues": target,
            "current_registered_catalogues": inventory["registered"],
            "current_distinct_catalogue_addresses": inventory["distinct_catalogue_addresses"],
            "remaining_distinct_addresses_to_target": max(0, target - inventory["distinct_catalogue_addresses"]),
            "registered_project_hint_count": len(groups),
            "registered_project_hint_sizes": dict(sorted(groups.items())),
            "unresolved_registry_project_hints": unknown,
            "repository_relation_counts": counts,
            "catalogue_path_relation_counts": path_counts,
            "verified_new_sources": 0, "independence_verified": False,
            "registry_modified": False}


def configured_inventory(source_path):
    """Inspect the existing catalogue registry and selection literals without
    importing or executing the legacy scanner. No network access."""
    tree = ast.parse(Path(source_path).read_text(encoding="utf-8"))
    registries = [n.value for n in tree.body if isinstance(n, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "SOURCES" for t in n.targets)]
    selectors = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                 and n.name == "turkish_feed"]
    if len(registries) != 1 or len(selectors) != 1:
        raise ValueError("Unrecognized source registry or selection")
    sources = ast.literal_eval(registries[0])
    body = selectors[0].body
    if len(body) != 1 or not isinstance(body[0], ast.Return):
        raise ValueError("Unrecognized source selection")
    compare = body[0].value
    if (not isinstance(compare, ast.Compare) or len(compare.ops) != 1
            or not isinstance(compare.ops[0], ast.In) or len(compare.comparators) != 1
            or not isinstance(compare.left, ast.Name)
            or len(selectors[0].args.args) != 1
            or compare.left.id != selectors[0].args.args[0].arg):
        raise ValueError("Unrecognized source selection")
    selected = ast.literal_eval(compare.comparators[0])
    if (not isinstance(sources, dict) or not all(isinstance(k, str) and isinstance(v, str)
            for k, v in sources.items()) or not isinstance(selected, set)
            or not all(isinstance(x, str) for x in selected)):
        raise ValueError("Invalid registry metadata")
    rows = []
    for name, url in sorted(sources.items()):
        parts = urllib.parse.urlsplit(url)
        # Report source names and hosts only; never retrieve or copy stream URLs.
        rows.append({"source": name, "host": parts.hostname, "project_hint": catalogue_project_hint(url),
                     "legacy_selected": name in selected,
                     "coverage": "LEGACY_SELECTED" if name in selected else "REGISTERED_NOT_SELECTED"})
    return {"registered": len(sources), "distinct_catalogue_addresses": len(set(sources.values())),
            "legacy_selected": sum(row["legacy_selected"] for row in rows),
            "registered_not_selected": sum(not row["legacy_selected"] for row in rows),
            "selection_missing_from_registry": sorted(selected - sources.keys()),
            "network_reads": 0, "sources": rows}


def add_file_freshness(report, fetch=read_json, today=None, clock=time.monotonic, overall_deadline=None):
    """Sample commit-date metadata for newly discovered paths, one per repo first.
    File-change date is not a new working channel or permission proof.
    No file, diff, manifest or media bytes are requested.
    """
    today = today or dt.datetime.now(dt.timezone.utc).date()
    deadline = min(clock() + MAX_FILE_HISTORY_SECONDS, overall_deadline if overall_deadline is not None else float("inf"))
    stopped = {p for p, cov in report["search_coverage"].items() if cov["stopped"]}
    rows = [r for r in report["candidates"] if r.get("registry_relation") == "UNREGISTERED_REPOSITORY_NOT_VERIFIED"]
    queue = []
    seen_paths = set()
    for row in rows:
        row["catalogue_file_dates"] = []
        for i, path in enumerate(row["catalogue_paths"]):
            identity = (row["platform"], row["repository"].casefold(), row["branch"], path)
            if safe_catalog_path(path) and identity not in seen_paths:
                seen_paths.add(identity)
                queue.append((i, not turkish_filename_hint(path), not turkish_character_hint(path), row, path))
    queue.sort(key=lambda v: (v[0], v[1], v[2]))
    # Stable identity of the candidate set, without leaking any stream or file content.
    identities = sorted((row["platform"], row["repository"].casefold(), row["branch"], path)
                        for _, _, _, row, path in queue)
    candidate_set_sha256 = hashlib.sha256(json.dumps(identities, ensure_ascii=False,
                                                      separators=(",", ":")).encode("utf-8")).hexdigest()
    attempts = 0
    counts = {"RECENT_7_DAYS": 0, "RECENT_30_DAYS": 0, "RECENT_90_DAYS": 0, "OLDER_THAN_90_DAYS": 0,
              "DATE_UNAVAILABLE": 0, "METADATA_ERROR": 0, "NOT_CHECKED_LIMIT": 0,
              "NOT_CHECKED_TIME": 0, "NOT_CHECKED_PLATFORM_STOPPED": 0}
    for _, _, _, row, path in queue:
        platform = row["platform"]
        result = {"path": path, "last_commit_date": None, "age_days": None}
        if platform in stopped:
            state = "NOT_CHECKED_PLATFORM_STOPPED"
        elif clock() >= deadline:
            state = "NOT_CHECKED_TIME"
        elif attempts >= MAX_FILE_HISTORY_REQUESTS:
            state = "NOT_CHECKED_LIMIT"
        else:
            if platform == "github":
                url = "https://api.github.com/repos/" + row["repository"] + "/commits?" + urllib.parse.urlencode(
                    {"path": path, "sha": row["branch"], "per_page": 1})
            else:
                url = ("https://gitlab.com/api/v4/projects/" + urllib.parse.quote(row["repository"], safe="")
                       + "/repository/commits?" + urllib.parse.urlencode({"path": path, "ref_name": row["branch"], "per_page": 1}))
            attempts += 1
            try:
                data = fetch(url)
                stamp = None
                if isinstance(data, list) and data and isinstance(data[0], dict):
                    if platform == "github":
                        commit = data[0].get("commit")
                        committer = commit.get("committer") if isinstance(commit, dict) else None
                        stamp = committer.get("date") if isinstance(committer, dict) else None
                    else:
                        stamp = data[0].get("committed_date")
                date = metadata_date(stamp)
                if date is None or date > today:
                    state = "DATE_UNAVAILABLE"
                else:
                    age = (today - date).days
                    result.update(last_commit_date=date.isoformat(), age_days=age)
                    state = ("RECENT_7_DAYS" if age <= 7 else "RECENT_30_DAYS" if age <= 30
                             else "RECENT_90_DAYS" if age <= 90 else "OLDER_THAN_90_DAYS")
            except (OSError, ValueError, TypeError) as exc:
                state = "METADATA_ERROR"
                result["http_status"] = getattr(exc, "code", None)
                if result["http_status"] in (401, 403, 429):
                    stopped.add(platform)
        result["status"] = state
        row["catalogue_file_dates"].append(result)
        counts[state] += 1
    return {"scope": "public_commit_date_metadata_only", "candidate_paths": len(queue),
            "attempted": attempts, "request_limit": MAX_FILE_HISTORY_REQUESTS, "statuses": counts,
            "candidate_set_sha256": candidate_set_sha256,
            "dated_paths": sum(counts[k] for k in ("RECENT_7_DAYS", "RECENT_30_DAYS", "RECENT_90_DAYS", "OLDER_THAN_90_DAYS")),
            "recent_90_days": sum(counts[k] for k in ("RECENT_7_DAYS", "RECENT_30_DAYS", "RECENT_90_DAYS")),
            "source_or_playback_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="madsc_kesif/dynamic_catalogue_sources.json")
    parser.add_argument("--query-batch", type=int, choices=range(11), default=0,
                        help="Bounded explicit query rotation; no request-budget increase")
    args = parser.parse_args()
    output = Path(args.output)
    if output.name != "dynamic_catalogue_sources.json" or output.parent.name != "madsc_kesif":
        parser.error("Output must be madsc_kesif/dynamic_catalogue_sources.json")
    token = os.getenv("MADSC_METADATA_GITHUB_TOKEN", "")
    start = time.monotonic()
    fetch = partial(read_json, github_token=token or None)
    inventory = configured_inventory(Path(__file__).resolve().parents[1] / "madsc_akilli_kesif.py")
    known_projects = {row["project_hint"] for row in inventory["sources"] if row["project_hint"]}
    reviewed = reviewed_catalogue_index(Path(__file__).resolve().parents[1]
                                       / "raporlar/KATALOG_ADAY_KOKEN_INCELEMESI_20270102.json")
    report = collect(fetch=fetch, registered_projects=known_projects, query_batch=args.query_batch,
                     reviewed_projects=reviewed["projects"])
    report["catalogue_path_growth"] = catalogue_path_growth(report, reviewed)
    report["github_authentication"] = "ACTIONS_READ_ONLY" if token else "PUBLIC_UNAUTHENTICATED"
    report["configured_inventory"] = inventory
    report["source_growth"] = source_growth_summary(report, report["configured_inventory"])
    report["file_freshness"] = add_file_freshness(report, fetch=fetch, overall_deadline=start + MAX_SCAN_SECONDS)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("candidates", "errors", "configured_inventory")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
