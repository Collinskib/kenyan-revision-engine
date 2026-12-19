"""Drive a visible ChatGPT tab over CDP: open/focus tab, ask a prompt, wait for the full answer.

Usage:
    python3 tools/chatgpt_driver.py ask "prompt text" [--timeout 240]
    python3 tools/chatgpt_driver.py read          # read last assistant message
Never closes the user's tabs — only detaches.
"""
import sys, time, json
sys.path.insert(0, "tools")
from cdp import Tab, list_tabs, new_tab

def find_or_open():
    for t in list_tabs():
        if t.get("type") == "page" and "chatgpt.com" in t.get("url", ""):
            return Tab(tab_id=t["id"])
    info = new_tab("https://chatgpt.com/")
    time.sleep(6)
    return Tab(tab_id=info["id"])

def wait_ready(tab, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        ok = tab.js('!!(document.querySelector("#prompt-textarea") || document.querySelector(".ProseMirror[contenteditable]"))')
        if ok:
            return True
        time.sleep(1)
    raise RuntimeError("prompt textarea never appeared")

def ask(tab, prompt):
    # Focus and insert text via execCommand so React state updates
    tab.js("""
    (() => {
      const el = (document.querySelector('#prompt-textarea') || document.querySelector('.ProseMirror[contenteditable]'));
      el.focus();
      document.execCommand('selectAll', false, null);
      document.execCommand('insertText', false, %s);
      return true;
    })()
    """ % json.dumps(prompt))
    time.sleep(1)
    clicked = tab.js("""
    (() => {
      const btn = document.querySelector('button[data-testid="send-button"]')
        || document.querySelector('button[aria-label*="Send"]');
      if (btn && !btn.disabled) { btn.click(); return true; }
      return false;
    })()
    """)
    if not clicked:
        # fallback: Enter key
        tab.js("""
        (() => {
          const el = (document.querySelector('#prompt-textarea') || document.querySelector('.ProseMirror[contenteditable]'));
          el.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', code:'Enter', keyCode:13, bubbles:true, cancelable:true}));
          return true;
        })()
        """)
    return True

def streaming(tab):
    return tab.js("""
    (() => {
      if (document.querySelector('button[data-testid="stop-button"]')) return true;
      if (document.querySelector('[data-testid*="stop"]')) return true;
      return false;
    })()
    """)

def last_assistant(tab):
    return tab.js("""
    (() => {
      const msgs = document.querySelectorAll('[data-message-author-role="assistant"]');
      if (!msgs.length) return '';
      return msgs[msgs.length-1].innerText;
    })()
    """)

def wait_done(tab, timeout=300):
    time.sleep(4)
    end = time.time() + timeout
    last = ""
    stable = 0
    while time.time() < end:
        txt = last_assistant(tab) or ""
        is_streaming = streaming(tab)
        if not is_streaming and txt and txt == last:
            stable += 1
            if stable >= 3:
                return txt
        else:
            stable = 0
        last = txt
        time.sleep(2)
    return last

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "read"
    tab = find_or_open()
    try:
        if cmd == "ask":
            prompt = sys.argv[2]
            timeout = int(sys.argv[4]) if len(sys.argv) > 4 else 300
            wait_ready(tab)
            ask(tab, prompt)
            print("[sent] waiting for answer...", flush=True)
            txt = wait_done(tab, timeout=timeout)
            print("===ANSWER===")
            print(txt)
        elif cmd == "read":
            print(last_assistant(tab) or "(no assistant message yet)")
        elif cmd == "status":
            print("streaming:", streaming(tab))
    finally:
        tab.detach()  # never close the user's tab
