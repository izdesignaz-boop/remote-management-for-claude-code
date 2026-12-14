"""Remote management for Claude Code: a tap on a phone or tablet pastes a command into the
Claude desktop app input (it never presses Enter). Windows only, standard library only."""
import ctypes, json, os, re, secrets, shutil, socket, subprocess, tempfile, threading, time
from ctypes import wintypes
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8765
CLAUDE = Path.home() / ".claude"
HERE = Path(__file__).parent

# Commands every Claude Code installation has.
COMMANDS = ("compact", "clear", "context")
# The few phrases that are inserted as words, per interface language.
PHRASES = {"en": {"agent": "Use the agent {}: ", "connector": "Use {}: ", "short": "Answer briefly. "},
           "ru": {"agent": "Используй агента {}: ", "connector": "Используй {}: ", "short": "Отвечай коротко. "},
           "tr": {"agent": "Şu ajanı kullan: {}. ", "connector": "Kullan: {}. ", "short": "Kısa cevap ver. "}}
# MCP server key in tool names -> button name, for servers that ship with the Claude app.
BUILT_IN_SERVERS = {"claude-in-chrome": "Claude in Chrome", "Claude_Browser": "Browser",
                    "computer-use": "Computer use", "claude-artifacts": "Artifacts",
                    "scheduled-tasks": "Scheduled tasks"}


def meta(path, fallback):
    head = path.read_text(encoding="utf-8", errors="ignore")[:3000]
    name = re.search(r"^name:\s*[\"']?([\w:.\-]+)", head, re.M)
    desc = re.search(r"^description:\s*[\"'>|]*\s*(.+)$", head, re.M)
    return (name.group(1) if name else fallback), (desc.group(1).strip("\"' ")[:160] if desc else "")


def app_sessions():
    """Session files of the Claude desktop app, wherever this installation keeps them."""
    for var, pattern in (("LOCALAPPDATA", "Claude-Data/*/claude-code-sessions/*/*/local_*.json"),
                         ("APPDATA", "Claude/claude-code-sessions/*/*/local_*.json")):
        if os.environ.get(var):
            yield from Path(os.environ[var]).glob(pattern)


session_files = {}  # path -> (mtime, parsed)


def read_session(path):
    stamp = path.stat().st_mtime
    if session_files.get(path, (0,))[0] != stamp:
        data = json.loads(path.read_text(encoding="utf-8"))
        slim = {k: data.get(k) for k in ("cliSessionId", "lastFocusedAt")}
        slim["names"] = {x["uuid"]: x["name"] for x in data.get("remoteMcpServersConfig") or []}
        session_files[path] = (stamp, slim)
    return session_files[path][1]


def latest_session():
    best = {}
    for path in app_sessions():
        try:
            data = read_session(path)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if (data["lastFocusedAt"] or 0) > (best.get("lastFocusedAt") or 0):
            best = data
    return best


def connectors():
    """Connectors of the latest session, plus MCP servers from the user's Claude config."""
    names = set(latest_session().get("names", {}).values())
    try:
        names |= set(json.loads((Path.home() / ".claude.json").read_text(encoding="utf-8")).get("mcpServers", {}))
    except (OSError, ValueError, AttributeError):
        pass
    return sorted(names, key=str.lower)


def collect():
    """Every button: what is installed on this computer."""
    items = {}

    def add(kind, ident, label, desc=""):
        items[ident] = {"id": ident, "kind": kind, "label": label, "desc": desc}

    for f in sorted(CLAUDE.glob("skills/*/SKILL.md")):
        name, desc = meta(f, f.parent.name)
        add("skill", name, name, desc)
    registry = CLAUDE / "plugins" / "installed_plugins.json"
    if registry.exists():
        for key, installs in json.loads(registry.read_text(encoding="utf-8"))["plugins"].items():
            plugin = key.split("@")[0]
            root = Path(installs[-1]["installPath"])
            found = [(f, f.parent.name) for f in root.glob("skills/*/SKILL.md")]
            found += [(f, f.stem) for f in root.glob("commands/*.md")]
            for f, fallback in sorted(found):
                add("skill", f"{plugin}:{fallback}", fallback, meta(f, fallback)[1])
    # Plugins synced by the Claude app: one button per skill not listed yet.
    have = {k.split(":")[-1] for k in items}
    for f in sorted(CLAUDE.glob("plugins/synced/*/*/skills/*/SKILL.md")):
        name = f.parent.name
        if "~" in str(f) or name in have:
            continue
        have.add(name)
        add("skill", f"{f.parts[-4]}:{name}", name, meta(f, name)[1])
    agents = [meta(f, f.stem) for f in sorted(CLAUDE.glob("agents/*.md"))]
    for name, desc in agents + [("Explore", ""), ("Plan", ""), ("general-purpose", "")]:
        add("agent", "a:" + name, name, desc)
    for name in connectors():
        add("connector", "c:" + name, name)
    for name in COMMANDS:
        add("command", name, name)
    add("command", "t:short", "short")
    return items


def insert_text(item, lang):
    words = PHRASES.get(lang, PHRASES["en"])
    if item["id"] == "t:short":
        return words["short"]
    if item["kind"] in ("agent", "connector"):
        return words[item["kind"]].format(item["label"])
    return f"/{item['id']} "


ITEMS = collect()
user32 = ctypes.WinDLL("user32")
kernel32 = ctypes.WinDLL("kernel32")
kernel32.GlobalAlloc.restype = kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalLock.argtypes = kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
kernel32.OpenProcess.restype = wintypes.HANDLE
user32.SetClipboardData.argtypes = [wintypes.UINT, ctypes.c_void_p]


def claude_window():
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            handle = kernel32.OpenProcess(0x1000, False, pid.value)
            buf, size = ctypes.create_unicode_buffer(520), wintypes.DWORD(520)
            if handle and kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                if Path(buf.value).name.lower() == "claude.exe":
                    found.append(hwnd)
            if handle:
                kernel32.CloseHandle(handle)
        return True

    user32.EnumWindows(visit, 0)
    return found[0] if found else None


def set_clipboard(text):
    data = text.encode("utf-16-le") + b"\0\0"
    mem = kernel32.GlobalAlloc(2, len(data))
    ctypes.memmove(kernel32.GlobalLock(mem), data, len(data))
    kernel32.GlobalUnlock(mem)
    for _ in range(20):
        if user32.OpenClipboard(None):
            user32.EmptyClipboard()
            user32.SetClipboardData(13, mem)
            user32.CloseClipboard()
            return True
        time.sleep(0.05)
    return False


def key(vk, up=False):
    user32.keybd_event(vk, 0, 2 if up else 0, 0)


def focus_claude():
    hwnd = claude_window()
    if not hwnd:
        return False
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)
    if user32.GetForegroundWindow() != hwnd:
        # Alt lets a background process take the foreground; the dummy key 0xE8 stops
        # that Alt from opening the app menu, which would swallow the paste.
        key(0x12); key(0xE8); key(0xE8, True)
        user32.SetForegroundWindow(hwnd)
        key(0x12, True)
    time.sleep(0.25)
    return user32.GetForegroundWindow() == hwnd


def paste_into_claude(text):
    """Returns a status code the page translates."""
    if not set_clipboard(text):
        return "busy"
    if not focus_claude():
        return "copied"
    key(0x11); key(0x56); key(0x56, True); key(0x11, True)
    return "inserted"


KEY_FILE = HERE / "key.txt"
if not KEY_FILE.exists():
    KEY_FILE.write_text(secrets.token_urlsafe(32), encoding="utf-8")
ACCESS_KEY = KEY_FILE.read_text(encoding="utf-8").strip()
CODE = f"{secrets.randbelow(10**6):06d}"  # one-time pairing code, new on every start
tries = {}  # client ip -> (failed attempts, time of the last one)


def lan_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("192.168.1.254", 9))  # sends nothing, only picks the interface
            return sock.getsockname()[0]
        except OSError:
            return "127.0.0.1"


usage_lock = threading.Lock()
last_try = 0.0


def reset_time(text, old):
    """'Dec 19, 7am' (local time of this PC) -> UTC string."""
    m = re.search(r"resets (?:([A-Z][a-z]{2}) (\d+),? (?:at )?)?(\d+)(?::(\d+))?(am|pm)", text)
    if not m:
        return old
    now = datetime.now()
    month = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split().index(m[1]) + 1 if m[1] else now.month
    when = now.replace(month=month, day=int(m[2] or now.day), hour=int(m[3]) % 12 + (12 if m[5] == "pm" else 0),
                       minute=int(m[4] or 0), second=0, microsecond=0)
    if when < now - timedelta(hours=1):
        when = when.replace(year=when.year + 1) if m[1] else when + timedelta(days=1)
    return when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def find_claude():
    """The claude.exe of the desktop app (newest), otherwise the CLI from PATH."""
    found = []
    for var, pattern in (("LOCALAPPDATA", "Claude-Data/*/claude-code/*/*/claude.exe"),
                         ("APPDATA", "Claude/claude-code/*/claude.exe")):
        if os.environ.get(var):
            found += Path(os.environ[var]).glob(pattern)
    return max(found, key=lambda p: p.stat().st_mtime) if found else shutil.which("claude")


def update_usage():
    """Ask Claude Code for the plan limits (/usage costs no tokens), at most once in 9 seconds."""
    global last_try
    with usage_lock:
        if time.time() - last_try < 9:
            return
        last_try = time.time()
        try:
            exe = find_claude()
            if not exe:
                return
            env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
            out = subprocess.run([str(exe), "-p", "/usage", "--no-session-persistence",
                                  # no user hooks, plugins or MCP: faster and leaves no files behind
                                  "--setting-sources", "project", "--strict-mcp-config"], env=env,
                                 cwd=tempfile.gettempdir(), capture_output=True, text=True, encoding="utf-8",
                                 errors="replace", timeout=90, stdin=subprocess.DEVNULL,
                                 creationflags=subprocess.CREATE_NO_WINDOW).stdout
            path = HERE / "usage.json"
            data = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
            for name, title in (("five", "Current session"), ("week", "Current week (all models)")):
                line = next(x for x in out.splitlines() if x.startswith(title))
                pct = int(re.search(r"(\d+)% used", line)[1])
                data[name] = {"pct": pct, "reset": reset_time(line, data.get(name, {}).get("reset", ""))}
            data["at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            path.write_text(json.dumps(data), encoding="utf-8")
        except (OSError, ValueError, KeyError, StopIteration, TypeError, subprocess.SubprocessError):
            pass  # not signed in or the text changed: keep the old numbers, the page shows their time


def keep_usage():
    while True:
        update_usage()
        time.sleep(300)


state_cache = {}  # transcript path -> (mtime, parsed)


def transcript_state(path):
    """Skills and MCP servers of one transcript: what is connected and what was already called."""
    stamp = path.stat().st_mtime
    if state_cache.get(path, (0,))[0] == stamp:
        return state_cache[path][1]
    skills, tools, used = set(), set(), set()
    with path.open(encoding="utf-8", errors="ignore") as lines:
        for line in lines:
            if not any(x in line for x in ('"skill_listing"', '"deferred_tools_delta"', '"tool_use"', "<command-name>")):
                continue
            try:
                row = json.loads(line)
                if row.get("type") == "attachment":
                    extra = row["attachment"]
                    if extra["type"] == "skill_listing":
                        skills.update(extra.get("names", []))
                    elif extra["type"] == "deferred_tools_delta":
                        tools.difference_update(extra.get("removedNames", []))
                        tools.update(extra.get("addedNames", []))
                    continue
                content = row["message"]["content"]
                if row.get("type") == "assistant" and isinstance(content, list):
                    for c in content:
                        if c.get("type") != "tool_use":
                            continue
                        if c.get("name") == "Skill":
                            used.add(str(c.get("input", {}).get("skill", "")))
                        elif c.get("name", "").startswith("mcp__"):
                            used.add("mcp:" + c["name"].split("__")[1])
                elif row.get("type") == "user" and isinstance(content, str) and content.startswith(("<command-message>", "<command-name>")):
                    used.update(re.findall(r"<command-name>/?([\w:.\-]+)</command-name>", content)[:1])
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    result = skills, {t.split("__")[1] for t in tools if t.startswith("mcp__")}, used
    state_cache[path] = (stamp, result)
    return result


def current_session():
    """Buttons of the session opened last in the Claude app: connected ("on") and already used."""
    best = latest_session()
    on, used = set(), set()
    if best.get("cliSessionId"):
        for path in CLAUDE.glob(f"projects/*/{best['cliSessionId']}.jsonl"):
            skills, servers, called = transcript_state(path)

            def button(server):
                name = BUILT_IN_SERVERS.get(server) or best["names"].get(server, server)
                return "c:" + name

            used = {button(u[4:]) if u.startswith("mcp:") else u for u in called}
            on = skills | {button(s) for s in servers} | used
    return {"on": sorted(x for x in on if x), "used": sorted(x for x in used if x)}


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def reply(self, code, body, kind="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def host_ok(self):
        # Only our own addresses: blocks DNS-rebinding pages.
        return self.headers.get("Host") in {f"127.0.0.1:{PORT}", f"{lan_ip()}:{PORT}"}

    def allowed(self):
        given = self.headers.get("X-Key", "").encode("latin-1", "ignore")
        # This computer itself (loopback or its own address) needs no key.
        return self.client_address[0] in ("127.0.0.1", lan_ip()) or secrets.compare_digest(given, ACCESS_KEY.encode())

    def body(self):
        return self.rfile.read(max(0, min(int(self.headers.get("Content-Length") or 0), 200))).decode("utf-8", "ignore")

    def do_GET(self):
        if not self.host_ok():
            return self.reply(403, {})
        if self.path == "/":
            return self.reply(200, (HERE / "index.html").read_bytes(), "text/html")
        if not self.allowed():
            return self.reply(401, {})
        if self.path == "/session":
            return self.reply(200, current_session())
        if self.path == "/usage":
            update_usage()
            if (HERE / "usage.json").exists():
                return self.reply(200, (HERE / "usage.json").read_bytes())
        if self.path == "/items":
            ITEMS.update(collect())
            return self.reply(200, list(ITEMS.values()))
        self.reply(404, {})

    def do_POST(self):
        # Custom header: other web pages cannot send it without permission we never give.
        if not self.host_ok() or self.headers.get("X-Dashboard") != "1":
            return self.reply(403, {})
        if self.path == "/pair":
            ip = self.client_address[0]
            count, last = tries.get(ip, (0, 0))
            if time.time() - last > 300:
                count = 0
            if count >= 5:
                return self.reply(429, {"msg": "locked"})
            if not secrets.compare_digest(self.body().strip().encode(), CODE.encode()):
                tries[ip] = (count + 1, time.time())
                return self.reply(401, {"msg": "wrong"})
            tries.pop(ip, None)
            return self.reply(200, {"key": ACCESS_KEY})
        if not self.allowed():
            return self.reply(401, {})
        item = ITEMS.get(self.body()) if self.path == "/insert" else None
        if not item:
            return self.reply(404, {"msg": "no_button"})
        self.reply(200, {"msg": paste_into_claude(insert_text(item, self.headers.get("X-Lang")))})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    (HERE / "connect.txt").write_text(
        f"Open on your phone or tablet:  http://{lan_ip()}:{PORT}\r\nCode:  {CODE}\r\n", encoding="utf-8-sig")
    threading.Thread(target=keep_usage, daemon=True).start()
    server.serve_forever()
