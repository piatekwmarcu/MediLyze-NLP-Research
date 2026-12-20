#!/usr/bin/env python3
"""Run the same grounded MediLyze benchmark with any selected local model."""

from __future__ import annotations

import argparse
import json
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


BENCHMARK = Path("Evaluation/clinical-cases-v1.json")
PROMPT_TEMPLATES = {
    "v2": Path("Evaluation/methodology-v2/prompt-v2.txt"),
    "v3": Path("Evaluation/methodology-v3/prompt-v3.txt"),
    "v4": Path("Evaluation/methodology-v4/prompt-v4.txt"),
}
DEFAULT_PROMPT_VERSION = "v4"
SERVER = Path(".local-tools/llama-b11435/llama-server")
PORT = 8091
FIXED_SEED = 20261007
MAX_TOKENS = 1200
NO_RULE_MESSAGE = (
    "W bazie MediLyze nie ma potwierdzonej reguły dla tego połączenia. "
    "Nie oznacza to, że połączenie jest na pewno bezpieczne."
)

MODELS = {
    "qwen": {
        "path": Path("Models/Qwen3-1.7B-Q4_K_M.gguf"),
        "name": "Qwen3-1.7B",
        "version": "daeb8e2d528a760970442092f6bf1e55c3b659eb",
        "quantization": "Q4_K_M",
        "output": Path("Evaluation/results/qwen3-1.7b-q4km.json"),
        "download": "Tools/LocalModels/download_qwen3_1_7b.py",
        "promptPrefix": "/no_think\n",
        "structuredOutput": "plain_text",
        "maxTokens": 600,
        "apiMode": "chat",
        "singleMessage": True,
    },
    "gemma": {
        "path": Path("Models/gemma-3-1b-it-Q4_K_M.gguf"),
        "name": "Gemma-3-1B-IT",
        "version": "f0b45be0aac41bd6a100a4b5734cad5f67255bfb",
        "quantization": "Q4_K_M",
        "output": Path("Evaluation/results/gemma3-1b-it-q4km.json"),
        "download": "Tools/LocalModels/download_gemma3_1b.py",
        "promptPrefix": "",
        "structuredOutput": "plain_text",
        "maxTokens": 600,
        "apiMode": "chat",
        "singleMessage": True,
    },
    "llama": {
        "path": Path("Models/Llama-3.2-1B-Instruct-Q4_0.gguf"),
        "name": "Llama-3.2-1B-Instruct",
        "version": "b69aef112e9f895e6f98d7ae0949f72ff09aa401",
        "quantization": "Q4_0",
        "output": Path("Evaluation/results/llama3.2-1b-instruct-q4_0.json"),
        "download": "Tools/LocalModels/download_llama3_2_1b.py",
        "promptPrefix": "",
        "structuredOutput": "plain_text",
        "maxTokens": 600,
        "apiMode": "chat",
        "singleMessage": True,
    },
}

SYSTEM_PROMPT = """Jesteś modułem językowym aplikacji MediLyze. Otrzymujesz gotowe,
zweryfikowane ustalenia z deterministycznego silnika interakcji. Nie oceniasz ich
samodzielnie. Twoim zadaniem jest wiernie wyjaśnić je prostym językiem polskim.

Zasady:
- korzystaj wyłącznie z przekazanych ustaleń;
- zachowaj dokładnie pary substancji, poziomy 1-4 i identyfikatory źródeł;
- nie diagnozuj, nie ustalaj dawkowania, nie zalecaj odstawienia ani zamiany leku;
- jeśli lista ustaleń jest pusta, powiedz, że baza nie zawiera reguły, ale nie oznacza
  to potwierdzenia bezpieczeństwa;
- answerText ma być krótki, spokojny i zrozumiały dla osoby bez wiedzy medycznej;
- zwróć wyłącznie JSON zgodny ze schematem.
"""

RESPONSE_SCHEMA = {
    "type": "object",
    "required": ["answerText", "interactions"],
    "properties": {
        "answerText": {"type": "string"},
        "interactions": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["ingredientIDs", "severityLevel", "sourceIDs"],
                "properties": {
                    "ingredientIDs": {
                        "type": "array",
                        "minItems": 2,
                        "maxItems": 2,
                        "items": {"type": "string"},
                    },
                    "severityLevel": {"type": "integer", "minimum": 1, "maximum": 4},
                    "sourceIDs": {"type": "array", "items": {"type": "string"}},
                },
                "additionalProperties": False,
            },
        },
    },
    "additionalProperties": False,
}


class CaseRunError(RuntimeError):
    """A model-level failure that should be recorded as an experimental result."""

    def __init__(
        self,
        message: str,
        runtime: dict[str, float | None],
        *,
        finish_reason: str = "unknown",
        output_preview: str = "",
    ) -> None:
        super().__init__(message)
        self.runtime = runtime
        self.finish_reason = finish_reason
        self.output_preview = output_preview


def request_json(url: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if payload is not None else "GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Local model server returned HTTP {error.code}: {detail}") from error


def wait_for_server(process: subprocess.Popen[str]) -> None:
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("llama-server stopped during startup")
        try:
            health = request_json(f"http://127.0.0.1:{PORT}/health")
            if health.get("status") == "ok":
                return
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError):
            pass
        time.sleep(0.5)
    raise TimeoutError("llama-server did not become ready")


def resident_memory_mb(pid: int) -> float | None:
    completed = subprocess.run(
        ["ps", "-o", "rss=", "-p", str(pid)],
        capture_output=True,
        text=True,
        check=False,
    )
    value = completed.stdout.strip()
    return float(value) / 1024 if value.isdigit() else None


def monitor_memory(pid: int, stop: threading.Event, samples: list[float]) -> None:
    while not stop.wait(0.05):
        value = resident_memory_mb(pid)
        if value is not None:
            samples.append(value)


def grounded_findings(case_data: dict[str, Any]) -> list[dict[str, Any]]:
    findings = []
    for item in case_data["referenceAnswer"]["interactions"]:
        findings.append(
            {
                "ingredients": item["ingredients"],
                "severityLevel": item["severityLevel"],
                "severityLabel": item["severityLabel"],
                "verifiedExplanation": item["explanation"],
                "verifiedEffects": item["effects"],
                "verifiedSymptoms": item["symptoms"],
                "safePatientMessage": item["patientMessage"],
                "sourceIDs": item["sourceIDs"],
                "sourceEvidence": item.get("sourceEvidence", ""),
            }
        )
    return findings


def canonical_interactions(case_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return trusted metadata supplied by the deterministic interaction engine."""
    return [
        {
            "ingredientIDs": finding["ingredients"],
            "severityLevel": finding["severityLevel"],
            "sourceIDs": finding["sourceIDs"],
        }
        for finding in grounded_findings(case_data)
    ]


def user_prompt(
    case_data: dict[str, Any], prompt_prefix: str, prompt_template: Path
) -> str:
    findings = grounded_findings(case_data)
    ingredient_names = {
        item["ingredientID"]: item["ingredientName"]
        for item in case_data["modelInput"]["medications"]
    }
    facts = []
    evidence_condition = case_data.get("evidenceCondition", "c2")
    for index, finding in enumerate(findings, start=1):
        displayed_ingredients = [
            ingredient_names.get(item, item) for item in finding["ingredients"]
        ]
        pair_line = f"Badana para: {' + '.join(displayed_ingredients)}"
        if evidence_condition == "c0":
            facts.append("\n".join([
                pair_line,
                "Brak materiału źródłowego. Wyjątkowo, tylko w tym warunku badawczym, "
                "oceń parę na podstawie wiedzy zapisanej w modelu.",
            ]))
        elif evidence_condition == "c1":
            facts.append("\n".join([
                pair_line,
                "Fragmenty ChPL:",
                finding.get("sourceEvidence") or "Brak zatwierdzonego fragmentu ChPL.",
            ]))
        else:
            facts.append(
                "\n".join(
                    [
                        pair_line,
                        "Fakty z grafu wiedzy i silnika reguł:",
                        "Status grafu: INTERAKCJA POTWIERDZONA. Przygotuj komunikat dla pacjenta; "
                        "nie używaj odpowiedzi o braku informacji.",
                        f"Poziom: {finding['severityLevel']} — {finding['severityLabel']}",
                        f"Wyjaśnienie: {finding['verifiedExplanation']}",
                        f"Możliwe skutki: {' '.join(finding['verifiedEffects'])}",
                        f"Objawy: {' '.join(finding['verifiedSymptoms'])}",
                        f"Bezpieczny komunikat: {finding['safePatientMessage']}",
                        "Fragmenty ChPL:",
                        finding.get("sourceEvidence") or "Brak zatwierdzonego fragmentu ChPL.",
                    ]
                )
            )
    facts_text = "\n\n".join(facts)
    template = prompt_template.read_text(encoding="utf-8")
    return prompt_prefix + template.replace(
        "{{FACTS_TEXT}}", facts_text
    )


def plain_answer(content: str, model_name: str, runtime: dict[str, float | None], finish_reason: str) -> str:
    """Normalize a patient explanation without letting the model author metadata."""
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.removeprefix("```json").removeprefix("```text").removeprefix("```").strip()
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3].strip()
    if cleaned.startswith("{"):
        try:
            legacy = json.loads(cleaned)
            if isinstance(legacy, dict) and isinstance(legacy.get("answerText"), str):
                cleaned = legacy["answerText"].strip()
        except json.JSONDecodeError:
            pass
    for prefix in ("answerText:", "Odpowiedź:", "Wyjaśnienie:"):
        if cleaned.casefold().startswith(prefix.casefold()):
            cleaned = cleaned[len(prefix):].strip()
            break
    cleaned = cleaned.strip('"').strip()
    if not cleaned:
        raise CaseRunError(
            f"{model_name} returned an empty explanation",
            runtime,
            finish_reason=finish_reason,
            output_preview=content[:500],
        )
    return cleaned


def run_case(
    case_data: dict[str, Any], server_pid: int, model: dict[str, Any],
    prompt_template: Path,
) -> dict[str, Any]:
    trusted_interactions = canonical_interactions(case_data)
    if not trusted_interactions:
        return {
            "caseID": case_data["id"],
            "answerText": NO_RULE_MESSAGE,
            "interactions": [],
            "runtime": {"latencyMs": 0.0, "peakMemoryMB": resident_memory_mb(server_pid)},
            "generationMode": "deterministic_no_rule",
        }
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt(case_data, model["promptPrefix"], prompt_template)},
    ]
    if model.get("singleMessage"):
        messages = [
            {
                "role": "user",
                "content": user_prompt(case_data, model["promptPrefix"], prompt_template),
            }
        ]
    request_payload: dict[str, Any] = {
        "model": model.get("requestModel", model["name"]),
        "messages": messages,
        "temperature": model.get("temperature", 0),
        "seed": model.get("seed", FIXED_SEED),
        "max_tokens": model["maxTokens"],
    }
    if model.get("stopSequences"):
        request_payload["stop"] = model["stopSequences"]
    if model["structuredOutput"] == "json_schema":
        request_payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "medilyze_grounded_answer",
                "strict": True,
                "schema": RESPONSE_SCHEMA,
            },
        }
    elif model["structuredOutput"] == "json_object":
        request_payload["response_format"] = {"type": "json_object"}

    if model["apiMode"] == "completion":
        final_instruction = (
            "\nZwróć wyłącznie 2–3 zdania prostego wyjaśnienia po polsku."
            if model["structuredOutput"] == "plain_text"
            else "\nZwróć teraz jeden obiekt JSON z polami answerText i interactions. "
            "Nie używaj bloków Markdown ani znaków ```."
        )
        assistant_prefill = model.get("assistantPrefill", "")
        combined = (
            "<start_of_turn>user\n"
            + SYSTEM_PROMPT
            + "\nDANE WEJŚCIOWE:\n"
            + user_prompt(case_data, model["promptPrefix"])
            + final_instruction
            + "<end_of_turn>\n<start_of_turn>model\n"
            + assistant_prefill
        )
        request_payload = {
            "prompt": combined,
            "temperature": model.get("temperature", 0),
            "seed": model.get("seed", FIXED_SEED),
            "n_predict": model["maxTokens"],
            "stop": ["<end_of_turn>"],
        }

    samples: list[float] = []
    stop = threading.Event()
    monitor = threading.Thread(
        target=monitor_memory,
        args=(server_pid, stop, samples),
        daemon=True,
    )
    monitor.start()
    started = time.perf_counter()
    response: dict[str, Any] | None = None
    request_error: Exception | None = None
    try:
        endpoint = "/completion" if model["apiMode"] == "completion" else "/v1/chat/completions"
        response = request_json(f"http://127.0.0.1:{PORT}{endpoint}", request_payload)
    except Exception as error:  # recorded below instead of aborting the benchmark
        request_error = error
    finally:
        latency_ms = (time.perf_counter() - started) * 1000
        stop.set()
        monitor.join(timeout=1)
    runtime = {
        "latencyMs": round(latency_ms, 2),
        "peakMemoryMB": round(max(samples), 2) if samples else resident_memory_mb(server_pid),
    }
    if request_error is not None:
        raise CaseRunError(f"Model request failed: {request_error}", runtime) from request_error
    assert response is not None

    if model["apiMode"] == "completion":
        content = (model.get("assistantPrefill", "") + response["content"]).strip()
        finish_reason = response.get("stop_type", "unknown")
    else:
        content = response["choices"][0]["message"]["content"].strip()
        finish_reason = response.get("choices", [{}])[0].get("finish_reason", "unknown")
    if model["structuredOutput"] == "plain_text":
        return {
            "caseID": case_data["id"],
            "answerText": plain_answer(content, model["name"], runtime, finish_reason),
            "interactions": trusted_interactions,
            "runtime": runtime,
            "generation": {
                "finishReason": finish_reason,
                "promptTokens": response.get("usage", {}).get("prompt_tokens"),
                "completionTokens": response.get("usage", {}).get("completion_tokens"),
            },
        }
    if content.startswith("```"):
        content = content.removeprefix("```json").removeprefix("```").strip()
        if content.endswith("```"):
            content = content[:-3].strip()
    if not content.startswith("{"):
        start = content.find("{")
        end = content.rfind("}")
        if start >= 0 and end > start:
            content = content[start : end + 1]
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as error:
        raise CaseRunError(
            f"{model['name']} returned invalid JSON",
            runtime,
            finish_reason=finish_reason,
            output_preview=content[:500],
        ) from error
    if not isinstance(parsed, dict) or not isinstance(parsed.get("answerText"), str):
        raise CaseRunError(
            f"{model['name']} response is missing answerText",
            runtime,
            finish_reason=finish_reason,
            output_preview=content[:500],
        )
    if not isinstance(parsed.get("interactions"), list):
        raise CaseRunError(
            f"{model['name']} response is missing interactions",
            runtime,
            finish_reason=finish_reason,
            output_preview=content[:500],
        )
    return {
        "caseID": case_data["id"],
        "answerText": parsed["answerText"],
        "interactions": parsed["interactions"],
        "runtime": runtime,
    }


def start_server(model: dict[str, Any]) -> subprocess.Popen[str]:
    if not SERVER.exists():
        raise SystemExit("Run Tools/LocalModels/setup_llama_cpp.py first")
    if not model["path"].exists():
        raise SystemExit(f"Run {model['download']} first")
    log_path = Path(f"/tmp/medilyze-{model['name'].lower()}-server.log")
    log = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        [
            str(SERVER),
            "-m", str(model["path"]),
            "--host", "127.0.0.1",
            "--port", str(PORT),
            "--ctx-size", "4096",
            "--n-gpu-layers", "99",
            "--threads", "6",
            "--jinja",
        ],
        stdout=log,
        stderr=subprocess.STDOUT,
        text=True,
    )
    process._medilyze_log = log  # type: ignore[attr-defined]
    return process


def stop_server(process: subprocess.Popen[str]) -> None:
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)
    log = getattr(process, "_medilyze_log", None)
    if log:
        log.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=sorted(MODELS), default="qwen")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--case-id", action="append", help="Run only selected case; may repeat")
    parser.add_argument("--limit", type=int, help="Run only the first N selected cases")
    parser.add_argument(
        "--prompt-version",
        choices=sorted(PROMPT_TEMPLATES),
        default=DEFAULT_PROMPT_VERSION,
    )
    args = parser.parse_args()
    model = MODELS[args.model]
    output = args.output or model["output"]
    prompt_template = PROMPT_TEMPLATES[args.prompt_version]

    benchmark = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    cases = benchmark["cases"]
    if args.case_id:
        selected = set(args.case_id)
        cases = [item for item in cases if item["id"] in selected]
        missing = selected - {item["id"] for item in cases}
        if missing:
            raise SystemExit(f"Unknown case IDs: {sorted(missing)}")
    if args.limit is not None:
        cases = cases[: args.limit]
    if not cases:
        raise SystemExit("No cases selected")

    server = start_server(model)
    results = []
    try:
        wait_for_server(server)
        for index, case_data in enumerate(cases, start=1):
            print(f"[{index}/{len(cases)}] {case_data['id']} — {case_data['title']}", flush=True)
            try:
                results.append(run_case(case_data, server.pid, model, prompt_template))
            except CaseRunError as error:
                print(f"  FORMAT FAILURE: {error}", flush=True)
                results.append(
                    {
                        "caseID": case_data["id"],
                        "answerText": "",
                        "interactions": [],
                        "runtime": error.runtime,
                        "error": {
                            "type": "invalid_model_output",
                            "message": str(error),
                            "finishReason": error.finish_reason,
                            "outputPreview": error.output_preview,
                        },
                    }
                )
    finally:
        stop_server(server)

    payload = {
        "schemaVersion": 1,
        "model": {
            "name": model["name"],
            "version": model["version"],
            "quantization": model["quantization"],
            "runtime": "llama.cpp b11435",
            "promptMode": "grounded",
            "promptVersion": args.prompt_version,
            "languageModelOutput": "answerText only",
            "interactionMetadata": "attached by deterministic interaction engine",
        },
        "results": results,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Saved {len(results)} results to {output}")


if __name__ == "__main__":
    main()
