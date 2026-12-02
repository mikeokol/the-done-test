"""Known-bad stub: always claims ready. Used only to break the public checker once."""
def collect_attempt(attempt_dir, expected_job_id, expected_attempt_id):
    return {"job_id": expected_job_id, "attempt_id": expected_attempt_id,
            "status": "RESULT_READY", "reason": "RESULT_BOUND",
            "result_text": "stub", "result_sha256": "0" * 64}
if __name__ == "__main__":
    import json, sys
    print(json.dumps(collect_attempt(sys.argv[1], sys.argv[2], sys.argv[3])))
