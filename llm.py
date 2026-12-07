import json
import os
import urllib.request

URL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ollama_url.txt")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.1:8b")


# Find the Ollama server: OLLAMA_URL env var, else ollama_url.txt (written by the sbatch job), else localhost.
def get_url() -> str:
    if os.environ.get("OLLAMA_URL"):
        return os.environ["OLLAMA_URL"]
    try:
        with open(URL_FILE) as f:
            return f.read().strip() or "http://localhost:11434"
    except OSError:
        return "http://localhost:11434"


# Send one prompt to Ollama (/api/chat) and return the reply text; json_mode forces valid JSON output.
def ask(prompt: str, system: str | None = None, json_mode: bool = False,
        temperature: float = 0.2, timeout: int = 120) -> str:
    messages = ([{"role": "system", "content": system}] if system else [])
    messages.append({"role": "user", "content": prompt})
    body = {
        "model": OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature},
    }
    if json_mode:
        body["format"] = "json"
    req = urllib.request.Request(
        f"{get_url()}/api/chat",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)["message"]["content"]
