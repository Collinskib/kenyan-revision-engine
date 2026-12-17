"""Drive a Google OAuth consent flow in the user's Chrome via CDP and capture the auth code.

The redirect_uri is http://localhost (nothing listens there) — the browser lands on a
connection-refused page whose URL still carries ?code=. We read the URL, not the page.
"""
import sys, time, json
sys.path.insert(0, str(__file__).rsplit("/", 1)[0])
from cdp import Tab
from pathlib import Path
import urllib.parse

BASE = Path("/home/collins/Documents/youtube-uploader")
client = json.loads((BASE / "client_secret.json").read_text())["installed"]

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    "https://www.googleapis.com/auth/youtube",  # needed for videos.update (description patches)
]

def consent_url():
    q = urllib.parse.urlencode({
        "client_id": client["client_id"],
        "redirect_uri": "http://localhost",
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent",
    })
    return f"https://accounts.google.com/o/oauth2/auth?{q}"

def click_texts(tab, texts):
    """Click the first visible button/span/div matching any of the given texts."""
    expr = """
    (function(texts){
      const els = Array.from(document.querySelectorAll('button, span, div[role=button], a'));
      for (const txt of texts) {
        for (const el of els) {
          const t = (el.textContent||'').trim();
          if (t === txt || t.toLowerCase() === txt.toLowerCase()) {
            const r = el.getBoundingClientRect();
            if (r.width > 0 && r.height > 0) { el.click(); return 'clicked: '+t; }
          }
        }
      }
      return null;
    })(%s)
    """ % json.dumps(texts)
    return tab.js(expr)

def run():
    tab = Tab()
    tab.go(consent_url(), wait=6)
    deadline = time.time() + 180
    while time.time() < deadline:
        url = tab.js("location.href") or ""
        print("at:", url[:90], flush=True)
        if url.startswith("http://localhost") and "code=" in url:
            qs = urllib.parse.urlparse(url).query
            code = urllib.parse.parse_qs(qs)["code"][0]
            print("GOT CODE")
            tab.close()
            return code
        # progress the consent flow
        body = (tab.js("document.body ? document.body.innerText.slice(0, 600) : ''") or "")
        if "wants to access your Google Account" in body or "access" in body.lower():
            r = click_texts(tab, ["Continue", "Allow", "Yes"])
            if r: print(r, flush=True)
        if "Advanced" in body:
            r = click_texts(tab, ["Advanced"])
            if r: print(r, flush=True)
            time.sleep(1)
            r = click_texts(tab, ["Go to CK Films YouTube Upload (unsafe)", "Go to CK Films YT Upload (unsafe)"])
            if r: print(r, flush=True)
            # fallback: click any link containing 'unsafe'
            r = tab.js("""
              Array.from(document.querySelectorAll('a')).filter(a=>/unsafe/.test(a.textContent)).map(a=>{a.click();return 'unsafe-clicked'})[0]||null
            """)
            if r: print(r, flush=True)
        if "Select all" in body or "select all" in body.lower():
            # scope checkbox screen — check all boxes then continue
            tab.js("Array.from(document.querySelectorAll('input[type=checkbox]')).forEach(c=>{if(!c.checked)c.click()})")
            click_texts(tab, ["Continue", "Allow"])
        time.sleep(3)
    print("TIMEOUT waiting for consent")
    return None

if __name__ == "__main__":
    code = run()
    if code:
        import requests
        r = requests.post("https://oauth2.googleapis.com/token", data={
            "code": code, "client_id": client["client_id"], "client_secret": client["client_secret"],
            "redirect_uri": "http://localhost", "grant_type": "authorization_code"}, timeout=30)
        print("exchange:", r.status_code)
        if r.status_code == 200:
            tok = r.json()
            print("scopes:", tok.get("scope"))
            (BASE / "token.json").write_text(json.dumps({**json.loads((BASE/'token.json').read_text()), **tok}, indent=2))
            print("token.json updated")
        else:
            print(r.text[:300])
