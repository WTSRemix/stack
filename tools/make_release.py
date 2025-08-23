#!/usr/bin/env python3
import os, sys, zipfile, hashlib, json, urllib.request, subprocess, pathlib

REPO_DIR = pathlib.Path(__file__).resolve().parents[1]
OWNER = os.environ.get("GITHUB_OWNER","WTSRemix")
NAME  = os.environ.get("REPO_NAME","stack")
TOKEN = os.environ.get("GITHUB_TOKEN","")
TAG   = os.environ.get("PSOK_TAG","v1.1.2")
OUT   = REPO_DIR.parent / f"{NAME}_{TAG}.zip"

def zip_repo():
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for dp,_,fs in os.walk(REPO_DIR):
            if "/.git" in dp: continue
            for f in fs:
                p = os.path.join(dp,f)
                z.write(p, arcname=os.path.relpath(p, REPO_DIR))
    print("ZIP:", OUT)
    print("SHA256:", hashlib.sha256(open(OUT,"rb").read()).hexdigest())

def sh(cmd):
    subprocess.run(cmd, shell=True, cwd=str(REPO_DIR), check=True)

def gh(method, url, data=None, headers=None, raw=False):
    h={"Authorization":f"token {TOKEN}","Accept":"application/vnd.github+json"}
    if headers: h.update(headers)
    body=None
    if data is not None and not raw:
        body=json.dumps(data).encode(); h["Content-Type"]="application/json"
    elif data is not None and raw:
        body=data
    req=urllib.request.Request(url, method=method, headers=h, data=body)
    try:
        with urllib.request.urlopen(req) as r: return r.getcode(), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()

def main():
    if not TOKEN:
        print("❌ Set GITHUB_TOKEN in env"); sys.exit(1)
    zip_repo()
    sh(f"git tag -f {TAG}")
    sh(f"git push origin {TAG}")
    code, body = gh("POST", f"https://api.github.com/repos/{OWNER}/{NAME}/releases",
                    {"tag_name": TAG, "name": f"Power Stack Operational Kit {TAG}", "draft": False, "prerelease": False})
    if code not in (201,):
        # load existing
        code, body = gh("GET", f"https://api.github.com/repos/{OWNER}/{NAME}/releases/tags/{TAG}")
        if code != 200: print("Release error:", code, body[:200]); sys.exit(1)
    rel = json.loads(body.decode())
    upload = rel["upload_url"].split("{")[0]
    # delete same-named asset if exists
    a_code,a_raw = gh("GET", rel["assets_url"])
    if a_code==200:
        for a in json.loads(a_raw.decode()):
            if a.get("name")==OUT.name:
                gh("DELETE", a["url"])
    blob = open(OUT,"rb").read()
    up_code, up_raw = gh("POST", f"{upload}?name={OUT.name}", data=blob,
                         headers={"Content-Type":"application/zip"}, raw=True)
    print("Upload:", up_code)
if __name__=="__main__": main()
