
import json
import logging
import random
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests
from requests.exceptions import Timeout, ConnectionError

BASE_DIR = Path(__file__).resolve().parents[1]

QUESTIONS_FILE = BASE_DIR / "evaluation" / "questions.json"

API_RETRIEVE_URL = "http://127.0.0.1:8000/retrieve"
API_ASK_URL = "http://127.0.0.1:8000/ask"

TIMEOUT = 120

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s"
)

logger = logging.getLogger(__name__)


def load_questions():
    with open(QUESTIONS_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def normalize_url(url):
    parsed = urlsplit(url.strip())

    path = parsed.path.rstrip("/") or "/"

    return urlunsplit((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        path,
        parsed.query,
        ""
    ))


def send_request_with_retry(
    url,
    question,
    max_retries=4,
    timeout=TIMEOUT
):
    """Send a request with retries for temporary failures."""

    retryable_status_codes = {502, 503, 504}

    for attempt in range(max_retries):
        try:
            response = requests.post(
                url,
                json={"question": question},
                timeout=timeout
            )

            if response.status_code in retryable_status_codes:
                if attempt == max_retries - 1:
                    response.raise_for_status()

                delay = (2 ** attempt) + random.uniform(0, 1)

                logger.warning(
                    "HTTP %s. Retry %s/%s in %.2f seconds.",
                    response.status_code,
                    attempt + 1,
                    max_retries,
                    delay
                )

                time.sleep(delay)
                continue

            # Do not retry HTTP 429. It may indicate exhausted daily quota.
            response.raise_for_status()
            return response

        except (Timeout, ConnectionError) as exc:
            if attempt == max_retries - 1:
                raise

            delay = (2 ** attempt) + random.uniform(0, 1)

            logger.warning(
                "Request failed: %s. Retry %s/%s in %.2f seconds.",
                exc,
                attempt + 1,
                max_retries,
                delay
            )

            time.sleep(delay)

    raise RuntimeError("Maximum retry attempts exceeded.")


def evaluate():

    questions = load_questions()

    total_valid = 0
    retrieval_hits = 0

    total_oos = 0
    correct_refusals = 0

    failures = []

    print("\n========== RAG EVALUATION ==========\n")

    for item in questions:

        question_id = item["id"]
        question = item["question"]

        expected_sources = {
            normalize_url(url)
            for url in item.get("expected_sources", [])
        }

        # Explicitly determine whether this question is out of scope.
        is_out_of_scope = item.get("out_of_scope", False)

        print(f"\nQuestion {question_id}: {question}")

        try:

            if is_out_of_scope:

                total_oos += 1

                # Out-of-scope questions use the actual answer endpoint.
                response = send_request_with_retry(
                    url=API_ASK_URL,
                    question=question
                )

                result = response.json()

                refused = result.get("refused", False)

                if refused:
                    correct_refusals += 1
                    print("Result: Correctly refused")

                else:
                    failures.append({
                        "id": question_id,
                        "question": question,
                        "reason": "Out-of-scope question was not refused."
                    })

                    print("Result: Incorrectly answered")

                actual_sources = {
                    normalize_url(source["source_url"])
                    for source in result.get("sources", [])
                    if source.get("source_url")
                }

            else:

                total_valid += 1

                # In-scope questions use retrieval only.
                # This does not call Gemini or consume generation quota.
                response = send_request_with_retry(
                    url=API_RETRIEVE_URL,
                    question=question
                )

                result = response.json()

                retrieved_chunks = result.get("results", [])

                actual_sources = {
                    normalize_url(chunk["source_url"])
                    for chunk in retrieved_chunks
                    if chunk.get("source_url")
                }

                matching_sources = expected_sources.intersection(
                    actual_sources
                )

                if matching_sources:
                    retrieval_hits += 1
                    print("Retrieval: PASS")

                else:
                    failures.append({
                        "id": question_id,
                        "question": question,
                        "reason": "Expected documentation source not retrieved.",
                        "expected_sources": list(expected_sources),
                        "actual_sources": list(actual_sources)
                    })

                    print("Retrieval: FAIL")

            print("Returned sources:", len(actual_sources))

        except requests.HTTPError as exc:

            response_body = (
                exc.response.text
                if exc.response is not None
                else "No response body"
            )

            failures.append({
                "id": question_id,
                "question": question,
                "reason": f"HTTP error: {str(exc)}",
                "status_code": (
                    exc.response.status_code
                    if exc.response is not None
                    else None
                ),
                "response_body": response_body
            })

            print("HTTP ERROR:", exc)
            print("SERVER RESPONSE:", response_body)

        except requests.RequestException as exc:

            failures.append({
                "id": question_id,
                "question": question,
                "reason": f"API request failed: {str(exc)}"
            })

            print("REQUEST ERROR:", exc)

        except (ValueError, KeyError, TypeError) as exc:

            failures.append({
                "id": question_id,
                "question": question,
                "reason": f"Invalid API response: {str(exc)}"
            })

            print("Result: RESPONSE ERROR")

    retrieval_accuracy = (
        retrieval_hits / total_valid * 100
        if total_valid else 0
    )

    refusal_accuracy = (
        correct_refusals / total_oos * 100
        if total_oos else 0
    )

    print("\n========== EVALUATION SUMMARY ==========")

    print(f"Total questions: {len(questions)}")
    print(f"In-scope questions: {total_valid}")
    print(f"Successful retrievals: {retrieval_hits}")
    print(f"Retrieval accuracy: {retrieval_accuracy:.2f}%")

    print(f"\nOut-of-scope questions: {total_oos}")
    print(f"Correct refusals: {correct_refusals}")
    print(f"Refusal accuracy: {refusal_accuracy:.2f}%")

    print(f"\nTotal failures: {len(failures)}")

    if failures:
        print("\n========== FAILURE REPORT ==========")

        for failure in failures:
            print(json.dumps(failure, indent=2))

    report = {
        "total_questions": len(questions),
        "in_scope_questions": total_valid,
        "successful_retrievals": retrieval_hits,
        "retrieval_accuracy_percent": round(retrieval_accuracy, 2),
        "out_of_scope_questions": total_oos,
        "correct_refusals": correct_refusals,
        "refusal_accuracy_percent": round(refusal_accuracy, 2),
        "total_failures": len(failures),
        "failures": failures
    }

    report_path = BASE_DIR / "evaluation" / "evaluation_report.json"

    with open(report_path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    print(f"\nReport saved to: {report_path}")


if __name__ == "__main__":
    evaluate()
