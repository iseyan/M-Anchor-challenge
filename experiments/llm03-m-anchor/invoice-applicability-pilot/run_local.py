"""Run fresh A/B calls against a local Ollama instance, then score A/B/C offline."""
import argparse
import http.client
import json
import sys
from pathlib import Path

from pilot import SCHEMA, jobs, score_file


def api(path, payload=None):
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=300)
    try:
        if payload is None:
            conn.request("GET", path)
        else:
            conn.request("POST", path, json.dumps(payload).encode("utf-8"),
                         {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            detail = response.read(512).decode("utf-8", "replace")
            raise RuntimeError(f"{path} returned HTTP {response.status} {detail}")
        data = json.loads(response.read())
        if not isinstance(data, dict) or data.get("error"):
            raise RuntimeError(f"Check Ollama's response to {path}")
        return data
    finally:
        conn.close()


def check_local(data):
    if data.get("remote_host") or data.get("remote_model"):
        raise RuntimeError("Remote model detected. Choose a local model.")


def local_digest(name):
    if any(word in name.lower() for word in ("cloud", "remote")):
        raise ValueError("Only local model tags are accepted.")
    matches = [m for m in api("/api/tags")["models"] if m.get("name") == name]
    if len(matches) != 1 or not matches[0].get("digest"):
        raise RuntimeError("Use an exact installed model tag from 'ollama list'.")
    check_local(matches[0])
    return matches[0]["digest"]


def run(model, out):
    if out.exists():
        raise FileExistsError(f"Choose a fresh output directory. Already exists at {out}")
    tasks = list(jobs())
    pairs = {(job["id"], job["arm"]) for job in tasks}
    expected = {(job["id"], arm) for job in tasks for arm in ("A", "B")}
    if len(tasks) != 36 or len(pairs) != 36 or pairs != expected:
        raise ValueError("Expected exactly 18 distinct cases with one A and one B each.")
    digest = local_digest(model)
    version = api("/api/version")["version"]
    out.mkdir(parents=True, exist_ok=False)
    log = out / "responses.jsonl"
    with log.open("x", encoding="utf-8", newline="\n") as stream:
        for index, job in enumerate(tasks, start=1):
            if index > 1 and local_digest(model) != digest:
                raise RuntimeError("Ollama model digest changed during this run.")
            request = {"model": model, "messages": job["messages"], "stream": False,
                       "format": SCHEMA, "options": {"temperature": 0, "seed": 8980}}
            reply = api("/api/chat", request)
            check_local(reply)
            content = reply["message"]["content"]
            if reply.get("done") is not True or not isinstance(content, str):
                raise RuntimeError(f"Incomplete response at call {index}.")
            row = {"id": job["id"], "arm": job["arm"], "content": content,
                   "model_digest": digest, "ollama_version": version, "request": request}
            for key in ("model", "created_at", "done", "done_reason", "total_duration",
                        "prompt_eval_count", "eval_count"):
                row[key] = reply.get(key)
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            print(f"{index}/{len(tasks)} saved", flush=True)
    score_file(log)
    print(f"Scored 54 decisions in {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Exact local tag, e.g. gemma3:4b")
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    args = parser.parse_args()
    try:
        run(args.model, args.out)
    except (OSError, http.client.HTTPException, KeyError, TypeError, ValueError,
            RuntimeError, KeyboardInterrupt) as exc:
        sys.exit(f"Stopped. {exc or 'Interrupted.'} Existing files retained. No retries.")
