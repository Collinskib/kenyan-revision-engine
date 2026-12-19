"""Minimal Chrome DevTools Protocol driver — navigate, evaluate JS, screenshot."""
import json, time, base64
import websocket
import urllib.request

DEBUG = "http://localhost:9222"

def browser_ws():
    v = json.loads(urllib.request.urlopen(f"{DEBUG}/json/version", timeout=5).read())
    return v["webSocketDebuggerUrl"]

def new_tab(url="about:blank"):
    req = urllib.request.Request(f"{DEBUG}/json/new?{url}", method="PUT")
    r = urllib.request.urlopen(req, timeout=5)
    return json.loads(r.read())

def list_tabs():
    return json.loads(urllib.request.urlopen(f"{DEBUG}/json/list", timeout=5).read())

class Tab:
    def __init__(self, tab_id=None, url="about:blank"):
        info = new_tab(url) if tab_id is None else [t for t in list_tabs() if t["id"] == tab_id][0]
        self.id = info["id"]
        self.ws = websocket.create_connection(info["webSocketDebuggerUrl"], timeout=30, suppress_origin=True)
        self.mid = 0

    def cmd(self, method, params=None, timeout=30):
        self.mid += 1
        mid = self.mid
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        end = time.time() + timeout
        while time.time() < end:
            try:
                msg = json.loads(self.ws.recv())
            except websocket.WebSocketTimeoutException:
                continue
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
        raise TimeoutError(method)

    def go(self, url, wait=8):
        self.cmd("Page.enable")
        self.cmd("Page.navigate", {"url": url})
        time.sleep(wait)

    def js(self, expr, timeout=30):
        r = self.cmd("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True}, timeout)
        res = r.get("result", {})
        if res.get("subtype") == "error":
            raise RuntimeError(res.get("description", "js error"))
        return res.get("value")

    def shot(self, path):
        r = self.cmd("Page.captureScreenshot", {"format": "png"})
        with open(path, "wb") as f:
            f.write(base64.b64decode(r["data"]))

    def detach(self):
        """Detach from the tab WITHOUT closing it in the browser."""
        try:
            self.ws.close()
        except Exception:
            pass

    def close(self):
        """Close the actual browser tab — only use for tabs you created."""
        self.detach()
        urllib.request.urlopen(f"{DEBUG}/json/close/{self.id}", timeout=5)

if __name__ == "__main__":
    t = Tab()
    print("tab", t.id)
