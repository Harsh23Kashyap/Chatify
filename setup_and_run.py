#!/usr/bin/env python3
"""One command setup and run for Chatify.

    python3 setup_and_run.py            # first time: installs, asks for a key, starts the app
    python3 setup_and_run.py --port 8080 --app apps/minimal/app.yaml

What it does: makes a private virtual environment (.venv), installs the requirements, lets you pick an
AI provider and paste its API key (typed hidden, saved only on this computer in the app's data folder with
file mode 0600, never printed, never sent anywhere except to that provider), then starts the app and opens
the browser. Run it again any time; finished steps are skipped. Press Enter at the key prompt to skip it
(the offline Demo provider still works). Standard library only.
"""
import argparse, getpass, hashlib, os, shutil, socket, subprocess, sys, venv, webbrowser, threading, time, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
VENV = os.path.join(ROOT, ".venv")
PROVIDERS = [("openai", "OpenAI"), ("claude", "Claude (Anthropic)"), ("gemini", "Gemini"), ("deepseek", "DeepSeek"),
             ("groq", "Groq"), ("mistral", "Mistral"), ("openrouter", "OpenRouter"), ("minimax", "MiniMax"),
             ("mimo", "Xiaomi MiMo"), ("ollama", "Ollama (local, no key)")]


def say(m):
    print(m, flush=True)


def is_wsl():
    """True inside Windows Subsystem for Linux (1 or 2)."""
    try:
        return "microsoft" in open("/proc/version").read().lower()
    except OSError:
        return False


def port_free(port, host="127.0.0.1"):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def pick_port(want, tries=20):
    for p in range(want, want + tries):
        if port_free(p):
            return p
    sys.exit("Ports %d-%d are all busy. Close the other program or pass --port." % (want, want + tries - 1))


def req_hash(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def open_browser(url):
    """Open the default browser. Plain webbrowser.open does nothing useful inside WSL, so use the Windows side."""
    if is_wsl():
        for cmd in (["wslview", url], ["explorer.exe", url], ["cmd.exe", "/c", "start", "", url]):
            if shutil.which(cmd[0]):
                try:
                    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return True
                except OSError:
                    continue
        say("Open %s in your Windows browser." % url)
        return False
    return webbrowser.open(url)


def wait_ready(url, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        try:
            urllib.request.urlopen(url + "/api/health", timeout=1).read()
            return True
        except Exception:
            time.sleep(0.4)
    return False


def venv_python():
    return os.path.join(VENV, "Scripts" if os.name == "nt" else "bin", "python.exe" if os.name == "nt" else "python")


def venv_ok():
    """True when the .venv Python can actually run."""
    try:
        return subprocess.run([venv_python(), "-c", "import sys"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def ensure_env():
    if sys.version_info < (3, 10):
        sys.exit("Chatify needs Python 3.10 or newer. You have %s." % sys.version.split()[0])
    if is_wsl() and ROOT.startswith("/mnt/"):
        say("Note: this folder is on the Windows drive (%s). It works but is slow. For speed, clone the repo inside the Linux home folder (~/chatify)." % ROOT)
    if os.path.exists(venv_python()) and not venv_ok():
        say("The .venv folder is broken (the folder was probably moved or Python was updated). Rebuilding it ...")
        shutil.rmtree(VENV, ignore_errors=True)
    if not os.path.exists(venv_python()):
        say("Creating a private Python environment (.venv) ...")
        try:
            venv.EnvBuilder(with_pip=True).create(VENV)
        except Exception as e:
            shutil.rmtree(VENV, ignore_errors=True)
            hint = "On Ubuntu/Debian/WSL run: sudo apt install python3-venv python3-pip" if os.name != "nt" else "Reinstall Python from python.org with pip included."
            sys.exit("Could not create the environment (%s).\n%s\nThen run this again." % (e, hint))
    stamp = os.path.join(VENV, ".req-stamp")
    req = os.path.join(ROOT, "requirements.txt")
    want = req_hash(req)
    if not os.path.exists(stamp) or open(stamp).read() != want:
        say("Installing requirements ...")
        r = subprocess.run([venv_python(), "-m", "pip", "install", "--disable-pip-version-check", "--timeout", "30", "--retries", "3", "-r", req], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        if r.returncode:
            say("\n".join(r.stdout.strip().splitlines()[-8:]))
            sys.exit("Could not install the requirements. Check your internet connection and run this again.")
        open(stamp, "w").write(want)



def ask_key(app):
    try:
        _ask_key(app)
    except (EOFError, KeyboardInterrupt):
        say("\nSkipped the key step. You can add a key later on the Configuration page, Model tab.")


def _ask_key(app):
    from_env = [k for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "DEEPSEEK_API_KEY") if os.environ.get(k)]
    if from_env:
        say("Found %s in your environment; it will be used. Skipping the key prompt." % ", ".join(from_env))
        return
    say("\nWhich AI provider will answer questions?")
    for i, (_, n) in enumerate(PROVIDERS, 1):
        say("  %d. %s" % (i, n))
    say("  Enter. Skip for now (offline Demo)")
    ch = input("Number: ").strip()
    if not ch.isdigit() or not 1 <= int(ch) <= len(PROVIDERS):
        say("Skipped. You can add a key later on the Configuration page, Model tab.")
        return
    kind, name = PROVIDERS[int(ch) - 1]
    if kind == "ollama":
        say("Ollama needs no key. Install it from ollama.com, then pick Ollama on the Model tab.")
        return
    key = getpass.getpass("Paste your %s API key (hidden): " % name).strip()
    if not key:
        say("No key entered. Skipped.")
        return
    sys.path.insert(0, ROOT)
    from chatify import secrets
    folder = os.path.join(os.path.dirname(os.path.abspath(app)), "data")
    try:
        secrets.SecretStore(folder).set(kind, key)
    except ValueError as e:
        say("That key was not accepted: %s" % e)
        return
    say("Saved on this computer only. Pick %s on the Model tab and press Test connection." % name)


def check(app):
    """Plain report for support: nothing is changed."""
    ok = True
    def line(good, text):
        nonlocal ok
        ok = ok and good
        say(("OK    " if good else "FIX   ") + text)
    line(sys.version_info >= (3, 10), "Python %s (needs 3.10 or newer)" % sys.version.split()[0])
    line(os.path.exists(venv_python()) and venv_ok(), ".venv present and working (run setup_and_run.py to create it)")
    stamp = os.path.join(VENV, ".req-stamp")
    line(os.path.exists(stamp) and open(stamp).read() == req_hash(os.path.join(ROOT, "requirements.txt")), "requirements installed and up to date")
    line(os.path.exists(app), "app file found: %s" % app)
    line(port_free(8095), "port 8095 is free (another port is picked automatically if not)")
    folder = os.path.join(os.path.dirname(app), "data")
    line(os.access(folder if os.path.isdir(folder) else os.path.dirname(app), os.W_OK), "data folder is writable")
    say("Everything looks fine." if ok else "Fix the lines marked FIX, then run: python3 setup_and_run.py")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description="Set up and run Chatify")
    ap.add_argument("--app", default=os.path.join("apps", "minimal", "app.yaml"))
    ap.add_argument("--port", type=int, default=8095)
    ap.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to reach it from other devices")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--no-key-prompt", action="store_true")
    ap.add_argument("--lock-config", action="store_true", help="hide the Configuration page (for a public deployment)")
    ap.add_argument("--check", action="store_true", help="print what is installed and what is missing, then exit")
    a = ap.parse_args()
    app = a.app if os.path.isabs(a.app) else os.path.join(ROOT, a.app)
    if not os.path.exists(app):
        sys.exit("App file not found: %s" % app)
    if a.check:
        sys.exit(check(app))
    ensure_env()
    if not a.no_key_prompt and sys.stdin.isatty():
        ask_key(app)
    port = pick_port(a.port)
    if port != a.port:
        say("Port %d is busy, using %d." % (a.port, port))
    url = "http://127.0.0.1:%d" % port
    if not a.no_browser:
        threading.Thread(target=lambda: wait_ready(url) and open_browser(url), daemon=True).start()
    say("\nStarting Chatify at %s  (Ctrl+C to stop)" % url)
    env = dict(os.environ, PYTHONPATH=ROOT)
    if a.lock_config:
        env["CHATIFY_CONFIG"] = "off"
        say("Configuration page is hidden.")
    try:
        sys.exit(subprocess.call([venv_python(), "-m", "chatify", "run", app, "--host", a.host, "--port", str(port)], cwd=ROOT, env=env))
    except KeyboardInterrupt:
        say("\nStopped.")


if __name__ == "__main__":
    main()
