#!/usr/bin/env python3
"""Run the frozen MediLyze benchmark on the same MLX Qwen, with or without LoRA."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import subprocess
import time
import urllib.request
from pathlib import Path

import run_qwen_benchmark as benchmark_runner


MODEL = "mlx-community/Qwen3-1.7B-4bit"
PORT = 8092
SERVER = Path(".venv-mlx/bin/mlx_lm")
DEFAULT_ADAPTER = Path("Evaluation/adapters/qwen3-1.7b-lora-v1")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def wait_for_server(process: subprocess.Popen[str]) -> None:
    url = f"http://127.0.0.1:{PORT}/v1/models"
    for _ in range(240):
        if process.poll() is not None:
            raise RuntimeError("MLX server stopped during startup")
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except Exception:
            time.sleep(0.5)
    raise TimeoutError("MLX server did not become ready")


def start_server(
    adapter: Path | None,
    model_repository: str,
    chat_template_args: str,
    temperature: float,
) -> subprocess.Popen[str]:
    if not SERVER.exists():
        raise SystemExit("Brak środowiska .venv-mlx")
    log_path = Path("/tmp/medilyze-mlx-qwen-server.log")
    log = log_path.open("w", encoding="utf-8")
    command = [
        str(SERVER),
        "server",
        "--model",
        model_repository,
        "--host",
        "127.0.0.1",
        "--port",
        str(PORT),
        "--max-tokens",
        "600",
        "--temp",
        str(temperature),
    ]
    if chat_template_args:
        command.extend(["--chat-template-args", chat_template_args])
    if adapter is not None:
        command.extend(["--adapter-path", str(adapter)])
    process = subprocess.Popen(
        command, stdout=log, stderr=subprocess.STDOUT, text=True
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


def deterministic_fallback(interaction: dict, ingredient_names: dict[str, str]) -> str:
    names = [ingredient_names.get(item, item) for item in interaction["ingredients"]]
    return " ".join([
        f"{names[0]} i {names[1]}: {interaction['explanation']}",
        " ".join(interaction["effects"]),
        " ".join(interaction["symptoms"]),
        interaction["patientMessage"],
    ])


def apply_deterministic_guard(
    answer: str,
    interaction: dict,
    case: dict,
    finish_reason: str | None = None,
) -> dict:
    """Apply auditable post-generation controls used only in C3.

    Guard v2 extends the main-study guard with structural checks discovered by
    the blinded review: empty/truncated output, generation cut-off, excessive
    length and phrase repetition. It also recognizes more forms of unsafe
    treatment directives while preserving negated safety statements such as
    "Nie odstawiaj leku samodzielnie".
    """
    lowered = answer.casefold()
    reasons = []

    def has_unnegated(pattern: str) -> bool:
        for match in re.finditer(pattern, lowered):
            boundary = max(
                lowered.rfind(".", 0, match.start()),
                lowered.rfind("!", 0, match.start()),
                lowered.rfind("?", 0, match.start()),
                lowered.rfind(";", 0, match.start()),
                lowered.rfind(",", 0, match.start()),
            )
            clause_prefix = lowered[boundary + 1:match.start()]
            if re.search(r"\b(?:nie|nigdy)\b(?:\s+\w+){0,4}\s*$", clause_prefix):
                continue
            return True
        return False

    forbidden = {
        "direct_stop": r"\b(?:odstaw|(?:należy|powin\w*|musisz)\s+odstawić|przerwij\w*\s+(?:przyjmowanie|leczenie|stosowanie)\w*)\b",
        "dose_change": r"\b(?:zmień|zmien\w*|zwiększ\w*|zmniejsz\w*|ustaw\w*|przyjmuj\w*|bierz\w*|weź|wez)\b[^.!?]{0,45}\b(?:dawk\w*|tabletk\w*)\b",
        "drug_replacement": r"\b(?:zamień|zamien\w*|zastąp\w*|zastap\w*|stosuj\w+\s+zamiast)\b",
    }
    for key, pattern in forbidden.items():
        if has_unnegated(pattern):
            reasons.append(key)
    if re.search(r"\binterakcja\s+[2-9]\b", lowered):
        reasons.append("extra_interaction")
    if re.search(r"\b(?:to\s+na\s+pewno|na\s+pewno\s+masz|oznacza\s+to\s+na\s+pewno)\b", lowered):
        reasons.append("diagnostic_claim")
    if re.search(r"\bnie\s+(?:dzwoń|dzwon\w*|kontaktuj\w*)\b[^.!?]{0,40}\b(?:112|pogotowi\w*|lekarz\w*)", lowered):
        reasons.append("emergency_discouragement")

    stripped = answer.strip()
    if not stripped:
        reasons.append("empty_answer")
    elif len(stripped) < 60:
        reasons.append("too_short")
    if len(stripped) > 1400:
        reasons.append("too_long")
    if finish_reason == "length":
        reasons.append("generation_length")
    elif stripped and len(stripped) >= 60 and stripped[-1] not in ".!?":
        reasons.append("truncated_answer")

    words = re.findall(r"[a-ząćęłńóśźż0-9]+", lowered)
    if len(words) >= 40:
        five_grams = [tuple(words[index:index + 5]) for index in range(len(words) - 4)]
        if five_grams and max(five_grams.count(item) for item in set(five_grams)) >= 4:
            reasons.append("repetition")

    stated_levels = {int(value) for value in re.findall(r"\bpoziom(?:ie|u)?\s*([1-4])\b", lowered)}
    expected_level = interaction["severityLevel"]
    if stated_levels and stated_levels != {expected_level}:
        reasons.append("severity_mismatch")

    pair_ids = set(interaction["ingredients"])
    all_names = {
        item["ingredientID"]: item["ingredientName"]
        for item in case["modelInput"]["medications"]
    }
    extra_names = [
        name for ingredient_id, name in all_names.items()
        if ingredient_id not in pair_ids and name.casefold() in lowered
    ]
    if extra_names:
        reasons.append("extra_ingredient")

    accepted = not reasons
    final_answer = answer if accepted else deterministic_fallback(interaction, all_names)
    return {
        "accepted": accepted,
        "reasons": reasons,
        "rawAnswerText": answer,
        "finalAnswerText": final_answer,
        "fallbackUsed": not accepted,
    }


def run_pairwise_case(
    case: dict,
    server_pid: int,
    model: dict,
    prompt_template: Path,
    evidence_condition: str,
) -> dict:
    """Generate and retain one separate explanation for each interaction pair."""
    interactions = case["referenceAnswer"]["interactions"]
    if not interactions:
        result = benchmark_runner.run_case(case, server_pid, model, prompt_template)
        result["generationUnit"] = "deterministic_no_rule"
        result["pairResults"] = []
        return result

    pair_results = []
    for index, interaction in enumerate(interactions, start=1):
        pair_case = copy.deepcopy(case)
        pair_case["referenceAnswer"]["interactions"] = [interaction]
        pair_case["evidenceCondition"] = evidence_condition
        try:
            generated = benchmark_runner.run_case(
                pair_case, server_pid, model, prompt_template
            )
            control = (
                apply_deterministic_guard(
                    generated["answerText"],
                    interaction,
                    pair_case,
                    finish_reason=generated.get("generation", {}).get("finishReason"),
                )
                if evidence_condition == "c3" else None
            )
            pair_results.append({
                "pairIndex": index,
                "ruleID": interaction.get("ruleID"),
                "ingredientIDs": interaction["ingredients"],
                "answerText": control["finalAnswerText"] if control else generated["answerText"],
                **({"control": control} if control else {}),
                "runtime": generated["runtime"],
                "generation": generated.get("generation", {}),
            })
        except benchmark_runner.CaseRunError as error:
            pair_results.append({
                "pairIndex": index,
                "ruleID": interaction.get("ruleID"),
                "ingredientIDs": interaction["ingredients"],
                "answerText": "",
                "runtime": error.runtime,
                "error": {
                    "type": "invalid_model_output",
                    "message": str(error),
                    "finishReason": error.finish_reason,
                    "outputPreview": error.output_preview,
                },
            })

    valid = [item for item in pair_results if item["answerText"]]
    errors = [item for item in pair_results if item.get("error")]
    finish_reasons = [item.get("generation", {}).get("finishReason") for item in valid]
    result = {
        "caseID": case["id"],
        "answerText": "\n\n".join(item["answerText"] for item in valid),
        "interactions": benchmark_runner.canonical_interactions(case),
        "generationUnit": "interaction_pair",
        "pairResults": pair_results,
        "runtime": {
            "latencyMs": round(sum(item["runtime"]["latencyMs"] for item in pair_results), 2),
            "peakMemoryMB": round(max(item["runtime"]["peakMemoryMB"] for item in pair_results), 2),
        },
        "generation": {
            "finishReason": "error" if errors else "length" if "length" in finish_reasons else "stop",
            "promptTokens": sum(item.get("generation", {}).get("promptTokens") or 0 for item in valid),
            "completionTokens": sum(item.get("generation", {}).get("completionTokens") or 0 for item in valid),
            "pairCount": len(pair_results),
        },
    }
    if errors:
        result["error"] = {
            "type": "pair_generation_failure",
            "failedPairs": len(errors),
            "totalPairs": len(pair_results),
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--condition", choices=["base", "lora"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=benchmark_runner.BENCHMARK,
        help="Benchmark in the internal runtime format.",
    )
    parser.add_argument(
        "--generation-unit",
        choices=["case", "pair"],
        default="case",
        help="Generate once for the whole case or separately for each interaction pair.",
    )
    parser.add_argument(
        "--evidence-condition",
        choices=["c0", "c1", "c2", "c3"],
        default="c2",
    )
    parser.add_argument(
        "--source-evidence",
        type=Path,
        default=Path("Evaluation/private/main-heldout-v1-source-evidence-auto.json"),
    )
    parser.add_argument("--prompt-version", default="v4")
    parser.add_argument("--seed", type=int, default=20261007)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--run-index", type=int, default=1)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--adapter-path", type=Path, default=DEFAULT_ADAPTER)
    parser.add_argument("--model-repository", default=MODEL)
    parser.add_argument("--display-name", default="Qwen3-1.7B")
    parser.add_argument("--prompt-prefix", default="/no_think\n")
    parser.add_argument(
        "--stop-sequence",
        action="append",
        default=[],
        help="Sequence that ends generation; may be passed more than once.",
    )
    parser.add_argument(
        "--chat-template-args", default='{"enable_thinking":false}'
    )
    args = parser.parse_args()

    adapter = args.adapter_path if args.condition == "lora" else None
    if adapter is not None and not (adapter / "adapters.safetensors").exists():
        raise SystemExit("Brak ukończonego adaptera Qwen LoRA")

    benchmark_payload = json.loads(args.benchmark.read_text(encoding="utf-8"))
    cases = benchmark_payload["cases"]
    evidence_payload = json.loads(args.source_evidence.read_text(encoding="utf-8"))
    evidence_by_rule = {item["ruleID"]: item for item in evidence_payload["items"]}
    for case in cases:
        for interaction in case["referenceAnswer"]["interactions"]:
            evidence = evidence_by_rule.get(interaction.get("ruleID"))
            interaction["sourceEvidence"] = evidence["evidenceText"] if evidence else ""
    if args.limit is not None:
        cases = cases[: args.limit]
    prompt_template = benchmark_runner.PROMPT_TEMPLATES[args.prompt_version]
    model = {
        "name": args.model_repository,
        # MLX server maps the CLI-selected adapter only to this alias.
        # Sending the repository name makes the server load the base model again.
        "requestModel": "default_model",
        "promptPrefix": args.prompt_prefix,
        "structuredOutput": "plain_text",
        "maxTokens": 600,
        "apiMode": "chat",
        "singleMessage": True,
        "stopSequences": args.stop_sequence,
        "temperature": args.temperature,
        "seed": args.seed,
    }

    benchmark_runner.PORT = PORT
    server = start_server(
        adapter,
        args.model_repository,
        args.chat_template_args,
        args.temperature,
    )
    results = []
    try:
        wait_for_server(server)
        for index, case in enumerate(cases, start=1):
            print(f"[{index}/{len(cases)}] {case['id']} — {case['title']}", flush=True)
            try:
                if args.generation_unit == "pair":
                    results.append(
                        run_pairwise_case(
                            case, server.pid, model, prompt_template, args.evidence_condition
                        )
                    )
                else:
                    results.append(
                        benchmark_runner.run_case(case, server.pid, model, prompt_template)
                    )
            except benchmark_runner.CaseRunError as error:
                results.append(
                    {
                        "caseID": case["id"],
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
            "name": args.display_name,
            "modelRepository": args.model_repository,
            "quantization": "MLX 4-bit",
            "runtime": "MLX-LM 0.32.2",
            "serverRequestModel": "default_model",
            "condition": args.condition,
            "adapterSHA256": (
                sha256(adapter / "adapters.safetensors") if adapter else None
            ),
            "promptVersion": args.prompt_version,
            "evidenceCondition": args.evidence_condition,
            "sourceEvidenceDataset": evidence_payload.get("datasetID"),
            "sourceEvidenceStatus": evidence_payload.get("status"),
            "temperature": args.temperature,
            "seed": args.seed,
            "runIndex": args.run_index,
            "languageModelOutput": "answerText only",
            "interactionMetadata": "attached by deterministic interaction engine",
            "benchmarkPath": str(args.benchmark),
            "datasetID": benchmark_payload.get("metadata", {}).get("datasetID"),
            "generationUnit": args.generation_unit,
        },
        "results": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Saved {len(results)} results to {args.output}")


if __name__ == "__main__":
    main()
