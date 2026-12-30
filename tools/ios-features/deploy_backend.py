#!/usr/bin/env python3
"""Manual, isolated Cloudflare deployment. Never prints credentials or game data."""
from pathlib import Path
import argparse, json, os, re, shutil, subprocess, tempfile, urllib.request, urllib.parse, urllib.error, time

DB_NAME="megabonk-ios-leaderboard"
WORKER_NAME=DB_NAME
PLACEHOLDER="00000000-0000-0000-0000-000000000000"
ACCOUNT=re.compile(r"^[0-9a-fA-F]{32}$")
UUID=re.compile(r"^[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$")
LABEL=re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")

class ServiceHttpError(RuntimeError):
    def __init__(self,status):
        self.status=status
        super().__init__(f"HTTP {status} from the requested service")

def request(method,url,token=None,data=None):
    headers={"User-Agent":"MegabonkIOS-Leaderboard-Deployment/1","Accept":"application/json"}
    if token:headers["Authorization"]="Bearer "+token
    if data is not None:headers["Content-Type"]="application/json"
    req=urllib.request.Request(url,method=method,headers=headers,data=json.dumps(data).encode() if data is not None else None)
    try:
        with urllib.request.urlopen(req,timeout=30) as resp:
            body=resp.read(2_000_000)
        return json.loads(body)
    except urllib.error.HTTPError as exc:
        raise ServiceHttpError(exc.code) from None

def cf_api(account,token,method,path,data=None):
    r=request(method,"https://api.cloudflare.com/client/v4/accounts/"+account+path,token,data)
    if not isinstance(r,dict) or not r.get("success"):raise RuntimeError("Cloudflare API request unsuccessful")
    return r["result"]

def confirmed_subdomain(api, account, token, expected):
    expected=expected.strip().lower()
    if expected.endswith(".workers.dev"): expected=expected[:-len(".workers.dev")]
    if expected and not LABEL.fullmatch(expected):
        raise ValueError("Enter only the account's confirmed workers.dev subdomain label.")
    try:
        result=api(account,token,"GET","/workers/subdomain")
        discovered=result.get("subdomain","")
    except ServiceHttpError as exc:
        if exc.status!=404 or not expected: raise
        print("Cloudflare subdomain discovery returned HTTP 404; using the confirmed dashboard subdomain.",flush=True)
        return expected
    if not isinstance(discovered,str) or not LABEL.fullmatch(discovered):
        if expected: return expected
        raise ValueError("Create a workers.dev subdomain in Cloudflare or supply the confirmed dashboard label.")
    if expected and discovered!=expected:
        raise ValueError("The token/account's workers.dev subdomain differs from the supplied dashboard label; verify the account ID.")
    return discovered

def database_id(records):
    matches=[r for r in records if r.get("name")==DB_NAME]
    if len(matches)>1:raise ValueError("Multiple exact database matches; select one in the dashboard")
    if not matches:return None
    db=matches[0].get("uuid") or matches[0].get("id")
    if not isinstance(db,str) or not UUID.fullmatch(db) or db==PLACEHOLDER:raise ValueError("Invalid database UUID")
    return db

def configure(original, db):
    if not UUID.fullmatch(db) or db==PLACEHOLDER:raise ValueError("Invalid database ID")
    d=json.loads(original)
    if d.get("name")!=WORKER_NAME or d.get("workers_dev") is not True or len(d.get("d1_databases",[]))!=1:raise ValueError("Unexpected deployment configuration")
    cfg=d["d1_databases"][0]
    if cfg.get("binding")!="DB" or cfg.get("database_name")!=DB_NAME or cfg.get("database_id")!=PLACEHOLDER:raise ValueError("Expected single placeholder D1 binding")
    if any(k in d for k in ("routes","route","kv_namespaces","r2_buckets","durable_objects")):raise ValueError("Unexpected resource; abort deployment")
    cfg["database_id"]=db
    return json.dumps(d,indent=2)+"\n"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("backend",type=Path)
    a=p.parse_args()
    # Validate the exact source config before making any remote changes.
    configure((a.backend/"wrangler.json").read_text(),"12345678-0000-4000-8000-123456789abc")
    token=os.environ.get("CLOUDFLARE_API_TOKEN","");account=os.environ.get("CLOUDFLARE_ACCOUNT_ID","")
    if not ACCOUNT.fullmatch(account) or not token:raise SystemExit("Missing or invalid Cloudflare Actions secrets.")
    print("Checking existing workers.dev subdomain.",flush=True)
    sub=confirmed_subdomain(cf_api,account,token,os.environ.get("CLOUDFLARE_WORKERS_SUBDOMAIN",""))
    path="/d1/database?"+urllib.parse.urlencode({"name":DB_NAME,"per_page":1000})
    try:
        db=database_id(cf_api(account,token,"GET",path))
    except ServiceHttpError as exc:
        raise RuntimeError(f"Cloudflare D1 database lookup failed (HTTP {exc.status}); verify the account ID and token's D1 access.") from None
    if not db:
        print("Creating dedicated D1 database.",flush=True)
        result=cf_api(account,token,"POST","/d1/database",{"name":DB_NAME})
        db=database_id([result])
        if not db:raise RuntimeError("D1 database creation did not return an exact match")
    else:print("Reusing existing dedicated D1 database.",flush=True)
    with tempfile.TemporaryDirectory(prefix="megabonk-worker-") as tmp:
        root=Path(tmp)/"backend";shutil.copytree(a.backend,root)
        config=root/"wrangler.json";config.write_text(configure(config.read_text(),db))
        # Config never enters Git or artifacts; account and token are passed only as env vars.
        subprocess.run(["npx","--yes","wrangler@4.36.0","d1","migrations","apply",DB_NAME,"--remote"],cwd=root,check=True)
        subprocess.run(["npx","--yes","wrangler@4.36.0","deploy"],cwd=root,check=True)
    url=f"https://{WORKER_NAME}.{sub}.workers.dev"
    for attempt in range(8):
        try:
            h=request("GET",url+"/health")
            board=request("GET",url+"/api/v1/leaderboard?period=weekly&modded=0&limit=50")
            if h.get("ok") is True and isinstance(board.get("entries"),list):
                break
        except (RuntimeError,ValueError,OSError) as e: pass
        time.sleep(min(2**attempt,15))
    else:raise RuntimeError("Deployment was attempted, but the read-only health/rankings checks did not pass.")
    print("Read-only leaderboard health and ranking API checks passed.",flush=True)
    print("Leaderboard URL:",url,flush=True)
    summary=os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a") as f:f.write("## Leaderboard deployment verified\n\nUse this origin as the `leaderboard_api_url` input for the feature IPA build:\n\n`"+url+"`\n")
if __name__=="__main__":main()
