"""Read local capabilities only. No endpoints beyond literal loopback."""
import argparse
import json
import os
import re
import shutil
import subprocess
import threading
import http.client
import urllib.request

CLIS = ("claude", "codex", "gemini", "opencode", "pi", "cursor", "cursor-agent", "agy")
PROVIDERS = ("OPENROUTER", "OPENAI", "ANTHROPIC", "GEMINI", "DEEPSEEK")
TOKEN = re.compile(r"(?i)\b(?:sk-[\w-]{10,}|AIza[\w-]{20,}|gh[pousr]_[\w-]{16,}|github_pat_[\w-]+|Bearer\s+[^\s\"']+)")


def sanitize(text):
    for key, value in os.environ.items():
        if value and key.upper().endswith(("KEY", "TOKEN", "SECRET", "PASSWORD")):
            text = text.replace(value, "[redacted]")
    return TOKEN.sub("[redacted]", text)


def safe_names(values):
    return sorted({s for s in values if isinstance(s, str) and
                   re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/+-]{0,127}", s)
                   and sanitize(s) == s})


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def direct(request, timeout):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(request, timeout=timeout) as response:
        return json.loads(response.read(2_000_000))


def installed():
    try:
        proc = subprocess.run(["orca", "agent", "installed", "--json"], shell=False,
                              timeout=1.3, capture_output=True, check=True,
                              env={k: v for k, v in os.environ.items()
                                   if not k.upper().endswith(("_KEY", "_TOKEN", "_SECRET", "_PASSWORD"))})
        data = json.loads(proc.stdout)
        if isinstance(data, dict):
            data = data.get("result", data)
        if isinstance(data, dict):
            data = data["agents"]
        return safe_names(a.get("id") if isinstance(a, dict) else a for a in data)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


def tags():
    try:
        data = direct("http://127.0.0.1:11434/api/tags", 0.6)
        return safe_names(m["name"] for m in data["models"])
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        return None


def discover():
    result = {"cli": [name for name in CLIS if shutil.which(name)],
              "providers": {p.lower(): {"configured": bool(os.getenv(p + "_API_KEY"))}
                            for p in PROVIDERS},
              "orca": {"installed": bool(shutil.which("orca")), "agents": None},
              "ollama": {"installed": bool(shutil.which("ollama")), "models": None}}
    # A trickling local response must not hold the first-use prompt open.
    models = []
    thread = threading.Thread(target=lambda: models.append(tags()), daemon=True)
    thread.start()
    if result["orca"]["installed"]:
        result["orca"]["agents"] = installed()
    thread.join(0.7)
    if models:
        result["ollama"]["models"] = models[0]
    return result


class Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error("Invalid arguments. See --help")


if __name__ == "__main__":
    parser = Parser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    options = parser.parse_args()
    print(json.dumps(discover(), indent=None if options.json else 2))
