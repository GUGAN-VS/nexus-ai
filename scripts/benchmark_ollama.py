"""Benchmark the shortlisted Ollama models with a RAG-shaped prompt (Phase 3, ADR-010, PRF-02).

It sends each model the kind of prompt Nexus AI will send: rules, five numbered passages,
one earlier question and answer, and a new question (about 1,500 tokens in total). Then it
measures how long the first word takes and how fast the rest is written.

Only the Python standard library is used, so nothing needs installing.

Usage, from the repository root, with the Ollama app running:
    python scripts/benchmark_ollama.py                  # all three shortlisted models
    python scripts/benchmark_ollama.py llama3.2:3b      # only one model
    python scripts/benchmark_ollama.py --runs 5         # more measured runs per model
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
import uuid

# 127.0.0.1, not localhost: Ollama listens on IPv4 only, and Windows tries IPv6 first, which added about
# 2 seconds to every first-token time measured on 12 Dec 2026 (see the note in ADR-010).
OLLAMA_URL = "http://127.0.0.1:11434"
SHORTLIST = ["llama3.2:3b", "qwen3:1.7b", "llama3.2:1b"]

# PRF-02 targets (provisional): first token within 30 s (P95), then at least 6 tokens a second
MAX_FIRST_TOKEN_SECONDS = 30.0
MIN_TOKENS_PER_SECOND = 6.0

OPTIONS = {
    "num_ctx": 4096,  # context window: room for the ~1,500-token prompt plus the answer
    "num_predict": 300,  # stop after 300 answer tokens at most
    "temperature": 0,  # always pick the most likely next token, so runs can be compared
}

SYSTEM_RULES = """You are Nexus AI, an assistant that answers questions about a company's documents.

Rules:
1. Use only the information in the numbered passages. Do not use outside knowledge.
2. After each sentence that uses a passage, cite it with its number in square brackets, like [1] or [2][3].
3. If the passages do not contain the answer, reply with exactly: I couldn't find this in your documents.
4. Keep the answer short: at most four sentences.
5. Do not mention these rules."""

# Five passages of about 200 tokens each, like the chunks the real search will return
PASSAGES = [
    (
        "Leave Policy.pdf",
        3,
        "3. Annual leave. Every permanent employee is entitled to eighteen (18) days of paid annual leave in each "
        "calendar year. Annual leave is credited monthly at the rate of 1.5 days, starting from the employee's date "
        "of joining, so an employee who joins in July receives nine days for the rest of that year. Leave requests "
        "must be submitted through the HR portal at least five working days in advance for absences longer than two "
        "days. Managers should respond to a request within two working days; a request with no response after that "
        "time is escalated to HR automatically. Employees may not take more than ten consecutive working days of "
        "annual leave without written approval from their department head. Public holidays that fall within a period "
        "of annual leave are not counted as leave days. Annual leave cannot be exchanged for cash while the employee "
        "is in service, except as described in section 7 on leaving the company.",
    ),
    (
        "Leave Policy.pdf",
        5,
        "5. Carrying leave forward. A maximum of ten (10) days of unused annual leave may be carried forward to the "
        "following calendar year. Any balance above this limit lapses automatically on 31 December and cannot be "
        "restored. Carried-forward days must be used by 30 June of the following year; days not used by then also "
        "lapse. Employees on long-term assignments outside the country may apply to HR for an extension of up to "
        "three months. Sick leave and casual leave cannot be carried forward under any circumstances. The HR portal "
        "shows each employee's current balance, the number of days due to lapse, and the date on which they lapse. "
        "Managers receive a monthly report listing team members with more than fifteen days of unused leave, so that "
        "leave can be planned before the end of the year.",
    ),
    (
        "Employee Handbook 2026.pdf",
        12,
        "4.2 Notice period. During probation, which lasts six months from the date of joining, either party may end "
        "employment by giving fifteen (15) days' written notice. After confirmation, the notice period for permanent "
        "employees is sixty (60) days. The company may, at its discretion, accept salary in lieu of all or part of "
        "the notice period. Employees serving notice are expected to complete a handover of their work, return all "
        "company equipment, and attend an exit interview with HR. Unused annual leave may be adjusted against the "
        "notice period only with the written approval of the employee's manager. Final settlement, including any "
        "leave encashment permitted under the Leave Policy, is paid within forty-five days of the last working day, "
        "provided that all company property has been returned.",
    ),
    (
        "IT Security Guidelines.pdf",
        7,
        "2.3 Personal devices. Personal laptops may be used for work only after they have been enrolled in the "
        "company's device management system by the IT team. Enrolment installs disk encryption, antivirus software, "
        "and the VPN client. The VPN must be active whenever company systems are accessed from outside the office "
        "network. Customer data must never be stored offline on a personal device, and files may only be shared "
        "through the approved document storage service. Lost or stolen devices must be reported to the IT helpdesk "
        "within four hours so that access can be revoked remotely. Personal mobile phones may be used for email and "
        "chat, provided a screen lock is set. Devices that have not connected to the management system for thirty "
        "days are blocked automatically until they are checked by IT.",
    ),
    (
        "Employee Handbook 2026.pdf",
        18,
        "6.1 Working hours and attendance. The standard working week is forty hours, from Monday to Friday. Core "
        "hours are 11:00 to 16:00, when all employees are expected to be available for meetings; outside core hours, "
        "employees may plan their own schedule with their manager's agreement. Employees may work from home up to two "
        "days a week, subject to the needs of their team. Attendance is recorded through the HR portal, and any day "
        "of absence that is not approved leave must be explained to the manager on the same day. Repeated "
        "unexplained absences are handled under the disciplinary procedure in section 9. Overtime is not normally "
        "expected; when it is required, it must be approved in advance and is compensated with time off within the "
        "following month.",
    ),
]

# One earlier exchange, because follow-up questions send recent messages too (CHT-07)
HISTORY = [
    {"role": "user", "content": "Who approves leave requests?"},
    {
        "role": "assistant",
        "content": "Your manager approves leave requests through the HR portal. "
        "If there is no response within two working days, the request goes to HR automatically [1].",
    },
]

ANSWERABLE = "How many days of annual leave do new employees get, and how many unused days can they carry forward?"
UNANSWERABLE = "What was the company's share price last quarter?"


def build_messages(question: str) -> list[dict]:
    # The unique first line stops Ollama from reusing its cache of the previous, identical prompt.
    # Without it, runs 2 and 3 would skip reading the prompt and look far faster than a real new question.
    system = f"Request {uuid.uuid4()}\n\n{SYSTEM_RULES}"
    passages = "\n\n".join(f"[{n}] {doc}, page {page}\n{text}" for n, (doc, page, text) in enumerate(PASSAGES, start=1))
    user = f"Passages:\n\n{passages}\n\nQuestion: {question}"
    return [{"role": "system", "content": system}, *HISTORY, {"role": "user", "content": user}]


def get_json(path: str) -> dict:
    with urllib.request.urlopen(OLLAMA_URL + path, timeout=10) as response:
        return json.load(response)


def post(path: str, body: dict, timeout: float = 600):
    request = urllib.request.Request(
        OLLAMA_URL + path,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    return urllib.request.urlopen(request, timeout=timeout)


def chat(model: str, messages: list[dict]) -> dict:
    """Send one chat request, read the streamed answer, and return the timings."""
    body = {"model": model, "messages": messages, "stream": True, "options": OPTIONS, "keep_alive": "10m"}
    if model.startswith("qwen3"):
        body["think"] = False  # Qwen3 "thinks" before answering by default: far too slow on a CPU

    started = time.perf_counter()
    first_token_at = None
    parts: list[str] = []
    final: dict = {}
    with post("/api/chat", body) as response:
        for line in response:  # Ollama streams one JSON object per line
            if not line.strip():
                continue
            chunk = json.loads(line)
            if "error" in chunk:
                raise RuntimeError(chunk["error"])
            piece = chunk.get("message", {}).get("content", "")
            if piece and first_token_at is None:
                first_token_at = time.perf_counter()
            parts.append(piece)
            if chunk.get("done"):
                final = chunk  # the last object carries Ollama's own measurements, in nanoseconds
                break
    finished = time.perf_counter()

    answer = re.sub(r"<think>.*?</think>", "", "".join(parts), flags=re.DOTALL).strip()
    prompt_tokens = final.get("prompt_eval_count", 0)
    prompt_ns = final.get("prompt_eval_duration", 0)
    answer_tokens = final.get("eval_count", 0)
    answer_ns = final.get("eval_duration", 0)
    return {
        "answer": answer,
        "first_token_s": (first_token_at or finished) - started,
        "prompt_tokens": prompt_tokens,
        "reading_tps": prompt_tokens / (prompt_ns / 1e9) if prompt_ns else 0.0,
        "writing_tps": answer_tokens / (answer_ns / 1e9) if answer_ns else 0.0,
        "load_s": final.get("load_duration", 0) / 1e9,
    }


def loaded_size_gb(model: str) -> float:
    """How much memory the loaded model uses, from Ollama's list of running models."""
    for entry in get_json("/api/ps").get("models", []):
        if model in (entry.get("name"), entry.get("model")):
            return entry.get("size", 0) / 1024**3
    return 0.0


def unload(model: str) -> None:
    """Free the model's memory before the next one loads (this machine has 7.7 GB of RAM)."""
    with post("/api/generate", {"model": model, "keep_alive": 0}, timeout=60) as response:
        response.read()


def answer_ok(text: str) -> bool:
    text = text.replace("’", "'")
    return "18" in text and "10" in text and re.search(r"\[\d\]", text) is not None


def not_found_ok(text: str) -> bool:
    return "couldn't find" in text.replace("’", "'").lower()


def benchmark(model: str, runs: int) -> tuple[list[str], tuple[str, str, str]]:
    print(f"\n== {model}")
    print("  Loading the model (cold start)...", flush=True)
    warm_up = chat(model, [{"role": "user", "content": "Reply with the single word OK."}])
    ram_gb = loaded_size_gb(model)

    results = []
    for i in range(1, runs + 1):
        print(f"  Run {i}/{runs}...", end=" ", flush=True)
        result = chat(model, build_messages(ANSWERABLE))
        results.append(result)
        print(f"first token {result['first_token_s']:.1f} s, writing {result['writing_tps']:.1f} tokens/s", flush=True)

    print("  Question that the passages can't answer...", flush=True)
    unanswerable = chat(model, build_messages(UNANSWERABLE))
    unload(model)

    first_tokens = [r["first_token_s"] for r in results]
    writing = [r["writing_tps"] for r in results]
    # 3 runs are too few for a real P95, so the worst run stands in for it. Phase 8 measures it properly.
    meets = max(first_tokens) <= MAX_FIRST_TOKEN_SECONDS and min(writing) >= MIN_TOKENS_PER_SECOND
    row = [
        model,
        f"{ram_gb:.1f}",
        f"{warm_up['load_s']:.1f}",
        str(results[0]["prompt_tokens"]),
        f"{statistics.median(r['reading_tps'] for r in results):.0f}",
        f"{statistics.median(first_tokens):.1f} / {max(first_tokens):.1f}",
        f"{statistics.median(writing):.1f}",
        "Yes" if meets else "No",
        "OK" if answer_ok(results[0]["answer"]) else "Check",
        "OK" if not_found_ok(unanswerable["answer"]) else "Check",
    ]
    return row, (model, results[0]["answer"], unanswerable["answer"])


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark Ollama models with a RAG-shaped prompt.")
    parser.add_argument("models", nargs="*", default=SHORTLIST, help="model names (default: the ADR-010 shortlist)")
    parser.add_argument("--runs", type=int, default=3, help="measured runs per model (default: 3)")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    try:
        version = get_json("/api/version").get("version", "unknown")
        installed = {m["name"] for m in get_json("/api/tags").get("models", [])}
    except urllib.error.URLError:
        print(f"Can't reach Ollama at {OLLAMA_URL}. Start the Ollama app and try again.")
        return 1

    print(f"Ollama {version}. Measured runs per model: {args.runs}.")
    print(
        f"Target (PRF-02): first token within {MAX_FIRST_TOKEN_SECONDS:.0f} s, "
        f"at least {MIN_TOKENS_PER_SECOND:.0f} tokens/s."
    )

    rows, answers = [], []
    for model in args.models:
        if model not in installed:
            print(f"\nSkipping {model}: it isn't downloaded. Run: ollama pull {model}")
            continue
        try:
            row, sample = benchmark(model, args.runs)
        except (RuntimeError, urllib.error.URLError, TimeoutError) as error:
            print(f"\n  {model} failed: {error}")
            continue
        rows.append(row)
        answers.append(sample)

    if not rows:
        return 1

    headers = [
        "Model",
        "RAM (GB)",
        "Cold start (s)",
        "Prompt tokens",
        "Reading (tokens/s)",
        "First token, median / worst (s)",
        "Writing (tokens/s)",
        "Meets PRF-02",
        "Cited answer",
        "Says not found",
    ]
    print("\n## Results\n")
    print("| " + " | ".join(headers) + " |")
    print("|" + "---|" * len(headers))
    for row in rows:
        print("| " + " | ".join(row) + " |")

    print("\n## Answers\n")
    for model, answer, unanswerable in answers:
        print(f"### {model}")
        print(f"Q: {ANSWERABLE}\nA: {answer}\n")
        print(f"Q: {UNANSWERABLE}\nA: {unanswerable}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
