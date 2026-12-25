"""Versioned, owner-reviewed comparison of rules and per-requirement models."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import tempfile
from datetime import datetime, timezone

import offer_compass_runtime
from offer_compass_v5 import store
from offer_compass_v5.evidence_matching import (PROMPT_VERSION, VALIDATION_VERSION,
                                               match_requirements, prepare_input, STATUSES)

ROOT = Path(__file__).resolve().parent


def load_dataset(path):
    raw = path.read_bytes()
    data = json.loads(raw)
    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("dataset_missing_cases")
    ids, families = set(), {}
    for case in cases:
        if case["record_id"] in ids:
            raise ValueError("duplicate_case_id")
        ids.add(case["record_id"])
        if case["split"] not in {"development", "acceptance_candidate"}:
            raise ValueError("invalid_split")
        family = case["family_id"]
        if family in families and families[family] != case["split"]:
            raise ValueError("family_leakage")
        families[family] = case["split"]
        prepared = prepare_input(case["input"])
        expected = {item["id"] for item in prepared["requirements"]}
        weights = {item["id"]: item["weight"] for item in prepared["requirements"]}
        references = case["reference"]["requirements"]
        if len(references) != len(expected) or {item["requirement_id"] for item in references} != expected:
            raise ValueError("reference_requirement_mismatch")
        for reference in references:
            reference["weight"] = weights[reference["requirement_id"]]
            if reference["status"] not in STATUSES:
                raise ValueError("invalid_reference_status")
            indexes = reference["acceptable_evidence_lines"]
            if not isinstance(indexes, list) or any(type(i) is not int or not 1 <= i <= len(prepared["lines"]) for i in indexes):
                raise ValueError("invalid_reference_line")
    return data, hashlib.sha256(raw).hexdigest()


def summarize(items):
    total = correct = missing_total = missing_correct = line_total = line_correct = failures = 0
    for item in items:
        prediction = {row["requirement_id"]: row for row in (item.get("output") or {}).get("requirements", [])}
        failures += item["status"] != "completed"
        for reference in item["reference"]:
            total += 1
            row = prediction.get(reference["requirement_id"])
            correct += bool(row and row["status"] == reference["status"])
            if reference.get("weight", "required") == "required" and reference["status"] != "supported":
                missing_total += 1
                missing_correct += bool(row and row["status"] != "supported")
            acceptable = set(reference["acceptable_evidence_lines"])
            if acceptable:
                line_total += 1
                selected = set(row["evidence_lines"]) if row else set()
                line_correct += bool(selected and selected <= acceptable)
    latencies = sorted(item["duration_ms"] for item in items)
    return {"cases": len(items), "failed_cases": failures, "requirements": total,
            "requirement_status_match": {"correct": correct, "total": total, "rate": correct / total if total else None},
            "critical_gap_detection": {"correct": missing_correct, "total": missing_total, "rate": missing_correct / missing_total if missing_total else None},
            "evidence_reference_match": {"correct": line_correct, "total": line_total, "rate": line_correct / line_total if line_total else None},
            "unsupported_claim_rate": None,
            "unsupported_claim_review": "requires_human_output_review",
            "mean_ms": sum(latencies) / len(latencies) if latencies else None,
            "p95_ms": latencies[max(0, math.ceil(len(latencies) * .95) - 1)] if latencies else None,
            "model_requests": sum(item["model_calls"] for item in items),
            "tokens_returned": sum((item["usage"] or {}).get("total_tokens") or 0 for item in items),
            "token_usage_incomplete": any(item["model_calls"] and (item["usage"] or {}).get("total_tokens") is None for item in items)}


def run(args):
    data, digest = load_dataset(args.dataset)
    selected = [case for case in data["cases"] if case["split"] == args.split]
    if not selected:
        raise ValueError("empty_split")
    reviewed = all(case.get("annotation_status") == "reviewed" and case.get("reviewer") for case in selected)
    if args.protocol_check:
        return {"protocol_check": "passed", "cases": len(data["cases"]), "selected": len(selected),
                "dataset_sha256": digest, "reference_reviewed": reviewed, "model_requests": 0,
                "metrics": None, "notice": "ֻ��֤��ʽ����Χ����飬������ģ��Ч����"}
    if args.mode == "provider" and (not reviewed or not args.allow_model or args.confirm_dataset_sha256 != digest):
        raise ValueError("confirm_reviewed_references_model_calls_and_dataset_sha256")
    if args.split == "acceptance_candidate" and not reviewed:
        raise ValueError("acceptance_references_require_review_first")
    repeats = []
    if args.repeat_ids:
        if args.mode != "provider" or args.split != "acceptance_candidate":
            raise ValueError("repeats_require_provider_acceptance")
        chosen = args.repeat_ids.split(",")
        if len(chosen) != 4 or len(set(chosen)) != 4 or not set(chosen) <= {case["record_id"] for case in selected}:
            raise ValueError("choose_four_unique_acceptance_ids")
        repeats = [case for case in selected if case["record_id"] in chosen] * 2
    maximum = len(selected) + len(repeats)
    if args.mode == "provider" and args.max_calls < maximum:
        raise ValueError("model_call_limit_too_small")
    items = []
    with tempfile.TemporaryDirectory(prefix="offer-match-eval-") as folder:
        db = Path(folder) / "eval.sqlite3"
        offer_compass_runtime.initialize(db)
        store.initialize(db)
        for index, case in enumerate(selected + repeats):
            body = dict(case["input"], mode=args.mode, allow_model=args.allow_model, max_total_tokens=args.token_budget)
            # No cross-case cache: every provider row is a new measured request.
            record = match_requirements(db, body, use_cache=False)
            items.append({"record_id": case["record_id"], "repeat": index >= len(selected),
                          "run_id": record["run_id"],
                          "status": record["status"], "error": record["error_code"],
                          "input": record["input"], "reference": case["reference"]["requirements"],
                          "output": record["result"], "raw": record["raw"], "config": record["config"],
                          "duration_ms": record["duration_ms"], "usage": record["usage"],
                          "model_calls": record["model_calls_this_request"]})
    main_items = [item for item in items if not item["repeat"]]
    return {"version": "5.9", "generated_at": datetime.now(timezone.utc).isoformat(),
            "mode": args.mode, "split": args.split, "dataset_sha256": digest,
            "prompt_version": PROMPT_VERSION, "validation_version": VALIDATION_VERSION,
            "reference_reviewed": reviewed, "metrics": summarize(main_items) if reviewed else None,
            "candidate_diagnostics": "references_pending_review" if not reviewed else None,
            "maximum_requests": maximum, "repeat_rows": len(repeats), "items": items,
            "notice": "��ѡ�ο�δȷ��ʱ����ʽ�Ʒ֡��ظ��������У�ʧ�������ĸ�������ݱ��������˹�����ģ�������"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=ROOT / "evals/v59/candidates.json")
    parser.add_argument("--split", choices=["development", "acceptance_candidate"], default="development")
    parser.add_argument("--mode", choices=["rules", "provider"], default="rules")
    parser.add_argument("--protocol-check", action="store_true")
    parser.add_argument("--allow-model", action="store_true")
    parser.add_argument("--confirm-dataset-sha256", default="")
    parser.add_argument("--max-calls", type=int, default=12)
    parser.add_argument("--token-budget", type=int, default=12000)
    parser.add_argument("--repeat-ids", default="")
    parser.add_argument("--output", type=Path, default=ROOT / "evals/results/v5.9-rules-development.json")
    parser.add_argument("--review-results", type=Path)
    parser.add_argument("--claim-reviews", type=Path)
    args = parser.parse_args()
    if not args.protocol_check and args.output.exists():
        raise ValueError("output_exists_choose_new_path")
    if args.review_results:
        result = json.loads(args.review_results.read_text(encoding="utf-8"))
        main_items = [item for item in result["items"] if not item["repeat"]]
        if not args.claim_reviews:
            result = {"review_of": hashlib.sha256(args.review_results.read_bytes()).hexdigest(),
                      "notice": "���˹���ֺ�ͳ������е���ʵ�Ա�������д����������������", "rows": [
                          {"record_id": item["record_id"], "run_id": item["run_id"], "reviewer": "",
                           "status": "pending", "claims_total": None, "unsupported_claims": None}
                          for item in main_items]}
        else:
            reviews = json.loads(args.claim_reviews.read_text(encoding="utf-8"))
            expected_hash = hashlib.sha256(args.review_results.read_bytes()).hexdigest()
            if reviews.get("review_of") != expected_hash:
                raise ValueError("output_review_hash_mismatch")
            keyed = {(row["record_id"], row["run_id"]): row for row in reviews["rows"]}
            if len(keyed) != len(reviews["rows"]) or set(keyed) != {(item["record_id"], item["run_id"]) for item in main_items}:
                raise ValueError("output_review_coverage_mismatch")
            total_claims = unsupported = 0
            for item in main_items:
                row = keyed[(item["record_id"], item["run_id"])]
                if (row.get("status") != "reviewed" or not row.get("reviewer")
                        or type(row.get("claims_total")) is not int or type(row.get("unsupported_claims")) is not int
                        or not 0 <= row["unsupported_claims"] <= row["claims_total"]):
                    raise ValueError("complete_manual_output_review_first")
                total_claims += row["claims_total"]
                unsupported += row["unsupported_claims"]
            if result.get("metrics") is None:
                raise ValueError("references_must_be_reviewed_for_scoring")
            result["metrics"].update(unsupported_claim_rate=unsupported / total_claims if total_claims else None,
                                     unsupported_claim_review="human_reviewed", claims_reviewed=total_claims,
                                     unsupported_claims=unsupported)
            result["output_review"] = reviews
    else:
        result = run(args)
    if not args.protocol_check:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # Keep CLI output compatible with Windows runners using a non-UTF-8 code page.
    # Saved report files above remain readable UTF-8.
    print(json.dumps({key: value for key, value in result.items() if key != "items"}, ensure_ascii=True))


if __name__ == "__main__":
    main()
