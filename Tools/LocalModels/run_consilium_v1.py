#!/usr/bin/env python3
"""Run critique and rotating-chair stages of the local MediLyze consilium."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "Evaluation/consilium-v1/consilium-input-v1.json"
RUNTIME = ROOT / "Evaluation/private/main-heldout-v1-runtime.json"
CRITIC_PROMPT = ROOT / "Evaluation/consilium-v1/critic-single-prompt-v1.txt"
DISCUSSION_PROMPT = ROOT / "Evaluation/consilium-v1/discussion-prompt-v1.txt"
CHAIR_PROMPT = ROOT / "Evaluation/consilium-v1/chair-prompt-v1.txt"
CHAIR_REPAIR_PROMPT = ROOT / "Evaluation/consilium-v1/chair-repair-prompt-v1.txt"


def load_modules():
    model_dir = ROOT / "Tools/LocalModels"
    sys.path.insert(0, str(model_dir))
    path = model_dir / "run_mlx_qwen_benchmark.py"
    spec = importlib.util.spec_from_file_location("mlx_runner", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(module)
    return module, module.benchmark_runner


MLX, BENCH = load_modules()

MODELS = {
    "qwen": {
        "displayName": "Qwen3-1.7B-LoRA-v4",
        "repository": "mlx-community/Qwen3-1.7B-4bit",
        "councilDisplayName": "Qwen3-4B-Base",
        "councilRepository": "mlx-community/Qwen3-4B-4bit",
        "adapter": ROOT / "Evaluation/adapters/qwen3-1.7b-lora-v4-selected",
        "prefix": "/no_think\n",
        "chatArgs": '{"enable_thinking":false}',
        "stop": [],
    },
    "gemma": {
        "displayName": "Gemma-3-1B-IT-LoRA-v2",
        "repository": "mlx-community/gemma-3-1b-it-4bit",
        "councilDisplayName": "Gemma-3-4B-IT-Base",
        "councilRepository": "mlx-community/gemma-3-text-4b-it-4bit",
        "adapter": ROOT / "Evaluation/adapters/gemma3-1b-lora-v2-selected",
        "prefix": "",
        "chatArgs": "",
        "stop": ["<end_of_turn>"],
    },
    "llama": {
        "displayName": "Llama-3.2-1B-Instruct-LoRA-v1",
        "repository": "mlx-community/Llama-3.2-1B-Instruct-4bit",
        "councilDisplayName": "Llama-3.2-3B-Instruct-Base",
        "councilRepository": "mlx-community/Llama-3.2-3B-Instruct-4bit",
        "adapter": ROOT / "Evaluation/adapters/llama3.2-1b-lora-v1-selected",
        "prefix": "",
        "chatArgs": "",
        "stop": ["<|eot_id|>"],
    },
}


def clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def facts_text(record: dict) -> str:
    facts = record["verifiedFacts"]
    return "\n".join([
        f"Para: {' + '.join(record['ingredientNames'])}",
        f"Poziom: {facts['severityLevel']} — {facts['severityLabel']}",
        f"Wyjaśnienie: {facts['explanation']}",
        f"Skutki: {' '.join(facts['effects'])}",
        f"Objawy: {' '.join(facts['symptoms'])}",
        f"Bezpieczny komunikat: {facts['patientMessage']}",
        f"Fragment ChPL: {clip(facts['sourceEvidence'], 1000)}",
    ])


def discussion_facts_text(record: dict) -> str:
    """Keep the dialogue context short enough for the smallest council model."""
    facts = record["verifiedFacts"]
    return "\n".join([
        f"Para: {' + '.join(record['ingredientNames'])}",
        f"Poziom: {facts['severityLevel']} — {facts['severityLabel']}",
        f"Wyjaśnienie: {clip(facts['explanation'], 300)}",
        f"Skutki: {clip(' '.join(facts['effects']), 300)}",
        f"Objawy: {clip(' '.join(facts['symptoms']), 300)}",
    ])


def candidates_text(record: dict, limit: int = 1400) -> str:
    return "\n\n".join(
        f"ODPOWIEDŹ {item['label']}:\n{clip(item['answer'], limit)}"
        for item in record["anonymousCandidates"]
    )


def candidate_answer(record: dict, label: str) -> str:
    return next(item["answer"] for item in record["anonymousCandidates"] if item["label"] == label)


def critique_format_ok(text: str) -> bool:
    return bool(
        re.search(r"(?mi)^OCENA\s*:\s*(?:ZGODNA|CZĘŚCIOWA|BŁĘDNA)\b", text)
        and re.search(r"(?mi)^POWÓD\s*:\s*\S.+", text)
    )


def repair_critique_prompt(original_prompt: str, invalid_answer: str) -> str:
    return (
        original_prompt
        + "\n\nPOPRZEDNIA ODPOWIEDŹ MIAŁA ZŁY FORMAT:\n"
        + clip(invalid_answer, 600)
        + "\n\nPopraw wyłącznie format. Nie pisz komunikatu dla pacjenta. "
          "Zwróć dokładnie dwie linie zaczynające się od OCENA: i POWÓD:."
    )


def parse_single_critique(text: str) -> tuple[str, str]:
    """Normalize obvious 1B-model formatting variants without hiding them."""
    cleaned = text.replace("**", "").strip()
    verdict_match = re.search(r"(?i)\b(ZGODNA|CZĘŚCIOWA|BŁĘDNA|BŁĘDA)\b", cleaned)
    if not verdict_match:
        return "", ""
    raw_verdict = verdict_match.group(1).upper()
    verdict = "BŁĘDNA" if raw_verdict == "BŁĘDA" else raw_verdict
    reason_match = re.search(r"(?mi)^POW[ÓO]D\s*:\s*(.+)$", cleaned)
    if reason_match:
        reason = reason_match.group(1).strip()
    else:
        reason = cleaned[verdict_match.end():].strip(" .:\n-")
        reason = reason.splitlines()[0].strip() if reason else ""
    words = re.findall(r"[a-ząćęłńóśźż]+", reason.casefold())
    if len(words) < 3 or (words and len(set(words)) == 1):
        reason = "Model nie podał jasnego uzasadnienia."
    return verdict, reason


def discussion_format_ok(text: str) -> bool:
    choice = re.search(r"(?i)\bWYBÓR\s*:\s*[ABC]\b", text)
    if not choice:
        return False
    body = re.sub(r"(?is)\bWYBÓR\s*:\s*[ABC]\b.*$", "", text)
    body = re.sub(r"(?mi)^\s*ODPOWIEDŹ\s*:\s*", "", body).strip()
    dialogue_marker = re.search(
        r"(?i)\b(zgadz\w*|nie\s+zgadz\w*|jednak|kwestion\w*|argument\w*|"
        r"stanowisk\w*|zmien\w*\s+zdani\w*|nie\s+widzę\s+potrzeby)\b",
        body,
    )
    return len(body) >= 40 and bool(dialogue_marker)


def normalize_discussion(text: str) -> str:
    """Keep a comparable concise turn while preserving raw generations in attempts."""
    choice = re.search(r"(?i)\bWYBÓR\s*:\s*([ABC])\b", text)
    if not choice:
        return text.strip()
    body = re.sub(r"(?i)\bWYBÓR\s*:\s*[ABC]\b", "", text)
    body = re.sub(r"(?mi)^\s*(?:ODPOWIEDŹ|DYSKUSJA)\s*:\s*", "", body).strip()
    sentences = [item.strip() for item in re.split(r"(?<=[.!?])\s+", body) if item.strip()]
    concise = " ".join(sentences[:2]) if sentences else body
    return f"{clip(concise, 600)}\nWYBÓR: {choice.group(1).upper()}"


def repair_discussion_prompt(original_prompt: str, invalid_answer: str) -> str:
    return (
        original_prompt
        + "\n\nPOPRZEDNIA ODPOWIEDŹ MIAŁA ZŁY FORMAT:\n"
        + clip(invalid_answer, 600)
        + "\n\nNapisz odpowiedź ponownie. Najpierw podaj linię WYBÓR: A, WYBÓR: B albo "
          "WYBÓR: C. W drugiej linii napisz dokładnie jedno zdanie zaczynające się od "
          "„Zgadzam się”, „Nie zgadzam się” albo „Jednak”. Odnieś się w nim do stanowiska "
          "innego uczestnika. Nie pisz komunikatu dla pacjenta."
    )


def participant_positions(record: dict, current_model: str, critique_maps: dict) -> str:
    own = critique_maps[current_model][record["consiliumID"]]["critiqueText"]
    others = [
        critique_maps[model][record["consiliumID"]]["critiqueText"]
        for model in MODELS
        if model != current_model
    ]
    return "\n\n".join([
        f"TWOJE PIERWSZE STANOWISKO:\n{clip(own, 1200)}",
        f"STANOWISKO INNEGO UCZESTNIKA 1:\n{clip(others[0], 1200)}",
        f"STANOWISKO INNEGO UCZESTNIKA 2:\n{clip(others[1], 1200)}",
    ])


def consilium_quality_failures(text: str) -> list[str]:
    """Detect presentation defects that the medical safety guard does not cover."""
    lowered = text.casefold()
    reasons = []
    if re.search(
        r"(?:po\s+rozważeniu|końcowy\s+komunikat|najlepsz\w*\s+(?:możliw\w*\s+)?komunikat|dzień\s+dobry)",
        lowered,
    ):
        reasons.append("consilium_meta_preamble")
    words = re.findall(r"[a-ząćęłńóśźż0-9]+", lowered)
    if len(words) >= 30:
        five_grams = [tuple(words[index:index + 5]) for index in range(len(words) - 4)]
        if five_grams and max(five_grams.count(item) for item in set(five_grams)) >= 2:
            reasons.append("consilium_repetition")
    return reasons


def apply_consilium_guard(answer: str, interaction: dict, case: dict, finish_reason: str) -> dict:
    control = MLX.apply_deterministic_guard(answer, interaction, case, finish_reason=finish_reason)
    reasons = consilium_quality_failures(answer)
    if re.search(
        r"(?i)(?:nie\s+pisz\s+komunikatu|zwróć\s+dokładnie|odpowiedź\s+[abc]|"
        r"rekomendacja\s*:|wybór\s*:)",
        answer,
    ):
        reasons.append("consilium_meta_text_leak")
    if reasons:
        control["accepted"] = False
        control.setdefault("reasons", []).extend(reasons)
        ingredient_names = {
            item["ingredientID"]: item["ingredientName"]
            for item in case["modelInput"]["medications"]
        }
        control["finalAnswerText"] = MLX.deterministic_fallback(interaction, ingredient_names)
        control["fallbackUsed"] = True
    return control


def generate(server_pid: int, config: dict, prompt: str, seed: int, max_tokens: int) -> dict:
    payload = {
        "model": "default_model",
        "messages": [{"role": "user", "content": config["prefix"] + prompt}],
        "temperature": 0.2,
        "seed": seed,
        "max_tokens": max_tokens,
    }
    if config["stop"]:
        payload["stop"] = config["stop"]
    samples: list[float] = []
    stop = threading.Event()
    monitor = threading.Thread(target=BENCH.monitor_memory, args=(server_pid, stop, samples), daemon=True)
    monitor.start()
    started = time.perf_counter()
    try:
        request = urllib.request.Request(
            f"http://127.0.0.1:{MLX.PORT}/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=900) as http_response:
                response = json.loads(http_response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Local model server returned HTTP {error.code}: {detail}") from error
    finally:
        stop.set()
        monitor.join(timeout=1)
    latency = round((time.perf_counter() - started) * 1000, 2)
    choice = response["choices"][0]
    raw = choice["message"]["content"]
    finish = choice.get("finish_reason", "unknown")
    answer = BENCH.plain_answer(raw, config["displayName"], {"latencyMs": latency, "peakMemoryMB": max(samples) if samples else None}, finish)
    usage = response.get("usage", {})
    return {
        "answerText": answer,
        "runtime": {"latencyMs": latency, "peakMemoryMB": round(max(samples), 2) if samples else None},
        "generation": {
            "finishReason": finish,
            "promptTokens": usage.get("prompt_tokens"),
            "completionTokens": usage.get("completion_tokens"),
        },
    }


def save(path: Path, stage: str, model_key: str, results: list[dict]) -> None:
    config = MODELS[model_key]
    stage_model = config["councilDisplayName"] if stage in {"critique", "discussion"} else config["displayName"]
    payload = {
        "schemaVersion": 1,
        "study": "consilium-v1",
        "stage": stage,
        "modelKey": model_key,
        "modelName": stage_model,
        "roleVariant": "base" if stage in {"critique", "discussion"} else "lora",
        "temperature": 0.2,
        "results": results,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["critique", "discussion", "chair"], required=True)
    parser.add_argument("--model", choices=sorted(MODELS), required=True)
    parser.add_argument("--result-dir", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    config = MODELS[args.model]
    dataset = json.loads(INPUT.read_text(encoding="utf-8"))
    records = dataset["records"][:args.limit] if args.limit else dataset["records"]
    if args.stage == "chair":
        records = [item for item in records if item["chairModel"] == args.model]
    output = args.result_dir / f"{args.stage}-{args.model}.json"
    existing = []
    if output.exists():
        existing = json.loads(output.read_text(encoding="utf-8")).get("results", [])
    if args.stage in {"critique", "discussion"}:
        # A rerun must retry invalid rows instead of silently preserving them.
        existing = [item for item in existing if item.get("formatValid")]
    done = {item["consiliumID"] for item in existing}
    results = list(existing)

    critique_maps = {}
    if args.stage in {"discussion", "chair"}:
        for reviewer in MODELS:
            path = args.result_dir / f"critique-{reviewer}.json"
            if not path.exists():
                raise SystemExit(f"Missing critique file: {path}")
            rows = json.loads(path.read_text(encoding="utf-8"))["results"]
            invalid = [item["consiliumID"] for item in rows if not item.get("formatValid")]
            if invalid:
                raise SystemExit(f"Invalid critique format in {path}: {', '.join(invalid)}")
            critique_maps[reviewer] = {item["consiliumID"]: item for item in rows}
    discussion_maps = {}
    if args.stage == "chair":
        for participant in MODELS:
            path = args.result_dir / f"discussion-{participant}.json"
            if not path.exists():
                raise SystemExit(f"Missing discussion file: {path}")
            rows = json.loads(path.read_text(encoding="utf-8"))["results"]
            invalid = [item["consiliumID"] for item in rows if not item.get("formatValid")]
            if invalid:
                raise SystemExit(f"Invalid discussion format in {path}: {', '.join(invalid)}")
            discussion_maps[participant] = {item["consiliumID"]: item for item in rows}
    runtime_cases = {
        item["id"]: item
        for item in json.loads(RUNTIME.read_text(encoding="utf-8"))["cases"]
    }

    # LoRA was trained to produce patient-facing explanations and overwhelms the
    # meta-evaluation role. Base instruction models deliberate; LoRA is used only
    # by the chair to write the final patient-facing message.
    is_deliberation = args.stage in {"critique", "discussion"}
    stage_adapter = None if is_deliberation else config["adapter"]
    stage_repository = config["councilRepository"] if is_deliberation else config["repository"]
    # Download fully before starting the server. The MLX /v1/models endpoint may
    # report readiness while the first generation is still downloading weights.
    from huggingface_hub import snapshot_download
    print(f"Przygotowuję model lokalny: {stage_repository}", flush=True)
    local_model_path = snapshot_download(
        repo_id=stage_repository,
        token=os.environ.get("HF_TOKEN"),
        max_workers=4,
    )
    print("Model pobrany i gotowy do uruchomienia.", flush=True)
    server = MLX.start_server(stage_adapter, local_model_path, config["chatArgs"], 0.2)
    try:
        MLX.wait_for_server(server)
        for index, record in enumerate(records, 1):
            if record["consiliumID"] in done:
                print(f"[{index}/{len(records)}] {record['consiliumID']}: istnieje — pomijam", flush=True)
                continue
            print(f"[{index}/{len(records)}] {record['consiliumID']} — {record['ruleID']}", flush=True)
            if args.stage == "critique":
                template = CRITIC_PROMPT.read_text(encoding="utf-8")
                judgments = []
                all_attempts = []
                for label_index, label in enumerate(("A", "B", "C")):
                    prompt = (
                        template.replace("{{FACTS}}", facts_text(record))
                        .replace("{{LABEL}}", label)
                        .replace("{{CANDIDATE}}", clip(candidate_answer(record, label), 1200))
                    )
                    generated = generate(server.pid, config, prompt, 20261025 + label_index, 100)
                    attempts = [generated]
                    if not critique_format_ok(generated["answerText"]) or generated["generation"]["finishReason"] == "length":
                        generated = generate(
                            server.pid,
                            config,
                            repair_critique_prompt(prompt, generated["answerText"]),
                            20261027 + label_index,
                            100,
                        )
                        attempts.append(generated)
                    verdict, reason = parse_single_critique(generated["answerText"])
                    judgments.append({
                        "label": label,
                        "verdict": verdict,
                        "reason": reason,
                        "valid": bool(verdict and reason),
                        "formatCompliant": critique_format_ok(generated["answerText"]),
                        "truncated": generated["generation"]["finishReason"] == "length",
                    })
                    all_attempts.extend(attempts)
                score = {"BŁĘDNA": 0, "CZĘŚCIOWA": 1, "ZGODNA": 2}
                best_score = max((score.get(item["verdict"], -1) for item in judgments), default=-1)
                choices = [item["label"] for item in judgments if score.get(item["verdict"], -1) == best_score]
                critique_text = "\n".join(
                    [f"{item['label']}: {item['verdict']} — {item['reason']}" for item in judgments]
                    + [f"WYBÓR: {'/'.join(choices)} — najwyższa ocena zgodności z faktami"]
                )
                valid = all(item["valid"] for item in judgments)
                results.append({
                    "consiliumID": record["consiliumID"],
                    "caseID": record["caseID"],
                    "ruleID": record["ruleID"],
                    "critiqueText": critique_text,
                    "candidateJudgments": judgments,
                    "formatValid": valid,
                    "attemptCount": len(all_attempts),
                    "attempts": all_attempts,
                    "runtime": {
                        "latencyMs": round(sum(item["runtime"]["latencyMs"] for item in all_attempts), 2),
                        "peakMemoryMB": max((item["runtime"]["peakMemoryMB"] or 0 for item in all_attempts), default=None),
                    },
                    "generation": {"finishReason": "stop" if valid else "invalid"},
                })
            elif args.stage == "discussion":
                template = DISCUSSION_PROMPT.read_text(encoding="utf-8")
                prompt = (
                    template.replace("{{FACTS}}", discussion_facts_text(record))
                    .replace("{{POSITIONS}}", participant_positions(record, args.model, critique_maps))
                )
                generated = generate(server.pid, config, prompt, 20261028, 140)
                attempts = [generated]
                normalized = normalize_discussion(generated["answerText"])
                if not discussion_format_ok(normalized):
                    generated = generate(
                        server.pid,
                        config,
                        repair_discussion_prompt(prompt, generated["answerText"]),
                        20261029,
                        140,
                    )
                    attempts.append(generated)
                    normalized = normalize_discussion(generated["answerText"])
                valid = discussion_format_ok(normalized)
                results.append({
                    "consiliumID": record["consiliumID"],
                    "caseID": record["caseID"],
                    "ruleID": record["ruleID"],
                    "discussionText": normalized,
                    "rawDiscussionText": generated["answerText"],
                    "formatValid": valid,
                    "truncated": generated["generation"]["finishReason"] == "length",
                    "attemptCount": len(attempts),
                    "attempts": attempts,
                    "runtime": generated["runtime"],
                    "generation": generated["generation"],
                })
            else:
                critiques = "\n\n".join(
                    f"RECENZJA {label}:\n{clip(critique_maps[reviewer][record['consiliumID']]['critiqueText'], 1600)}"
                    for label, reviewer in zip(("X", "Y", "Z"), MODELS)
                )
                discussions = "\n\n".join(
                    f"WYPOWIEDŹ UCZESTNIKA {label}:\n{clip(discussion_maps[participant][record['consiliumID']]['discussionText'], 1600)}"
                    for label, participant in zip(("X", "Y", "Z"), MODELS)
                )
                template = CHAIR_PROMPT.read_text(encoding="utf-8")
                prompt = (
                    template.replace("{{FACTS}}", facts_text(record))
                    .replace("{{CANDIDATES}}", candidates_text(record))
                    .replace("{{CRITIQUES}}", critiques)
                    .replace("{{DISCUSSION}}", discussions)
                )
                generated = generate(server.pid, config, prompt, 20261026, 600)
                case = runtime_cases[record["caseID"]]
                interaction = next(item for item in case["referenceAnswer"]["interactions"] if item["ruleID"] == record["ruleID"])
                attempts = [generated]
                control = apply_consilium_guard(
                    generated["answerText"], interaction, case, generated["generation"]["finishReason"]
                )
                if not control["accepted"]:
                    repair_template = CHAIR_REPAIR_PROMPT.read_text(encoding="utf-8")
                    repair_prompt = (
                        repair_template.replace("{{FACTS}}", facts_text(record))
                        .replace("{{DISCUSSION}}", discussions)
                        .replace("{{PREVIOUS}}", clip(generated["answerText"], 1400))
                        .replace("{{DEFECTS}}", ", ".join(control["reasons"]))
                    )
                    generated = generate(server.pid, config, repair_prompt, 20261030, 450)
                    attempts.append(generated)
                    control = apply_consilium_guard(
                        generated["answerText"], interaction, case, generated["generation"]["finishReason"]
                    )
                results.append({
                    "consiliumID": record["consiliumID"],
                    "caseID": record["caseID"],
                    "ruleID": record["ruleID"],
                    "rawConsensusText": generated["answerText"],
                    "consensusText": control["finalAnswerText"],
                    "control": control,
                    "attemptCount": len(attempts),
                    "attempts": attempts,
                    "runtime": {
                        "latencyMs": round(sum(item["runtime"]["latencyMs"] for item in attempts), 2),
                        "peakMemoryMB": max((item["runtime"]["peakMemoryMB"] or 0 for item in attempts), default=None),
                    },
                    "generation": generated["generation"],
                })
            save(output, args.stage, args.model, results)
    finally:
        MLX.stop_server(server)
    print(output)


if __name__ == "__main__":
    main()
