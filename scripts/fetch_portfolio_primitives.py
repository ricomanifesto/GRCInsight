#!/usr/bin/env python3
"""Fetch canonical portfolio primitives artifacts with multi-origin and pinned fallback."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VERIFIER = REPO_ROOT / "contracts" / "portfolio-primitives-verifier-v1.py"
UNAVAILABLE_EXIT_CODE = 2
DRIFT_EXIT_CODE = 3

PINNED_ARTIFACTS: dict[str, tuple[Path, str]] = {
    "verifier": (
        REPO_ROOT / "contracts" / "portfolio-primitives-verifier-v1.py",
        "5eee8874f494d602a75dedbcd0036f5f16ecfed3e2b6acdc4e9a5fdc9f8dd3ae",
    ),
    "contract": (
        REPO_ROOT / "contracts" / "portfolio-primitives-v1.json",
        "1de2780b78f021633dc704646c1a806ff0fe71d8711e87bd589695c351fc017e",
    ),
}

SECONDARY_URLS: dict[str, str] = {
    "contract": "https://sentrydigest.ricomanifesto.com/contracts/portfolio-primitives-v1.json",
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _run_verifier_fetch(
    *,
    verifier_path: Path,
    artifact: str,
    canonical_output: Path,
    canonical_url: str | None,
    attempts: int,
    timeout_seconds: float,
) -> int:
    command = [
        sys.executable,
        str(verifier_path),
        "fetch",
        "--artifact",
        artifact,
        "--canonical-output",
        str(canonical_output),
        "--attempts",
        str(attempts),
        "--timeout-seconds",
        str(timeout_seconds),
    ]
    if canonical_url is not None:
        command.extend(["--canonical-url", canonical_url])
    result = subprocess.run(command, check=False)
    return result.returncode


def fetch_with_fallback(
    artifact: str,
    canonical_output: Path,
    *,
    verifier_path: Path = DEFAULT_VERIFIER,
    canonical_url: str | None = None,
    secondary_url: str | None = None,
    pinned_artifact: Path | None = None,
    rounds: int = 3,
    backoff_seconds: float = 5.0,
    attempts: int = 4,
    timeout_seconds: float = 15.0,
) -> int:
    if artifact not in PINNED_ARTIFACTS:
        raise ValueError(f"Unsupported artifact: {artifact!r}")
    if rounds < 1:
        raise ValueError("rounds must be positive")
    if attempts < 1:
        raise ValueError("attempts must be positive")

    last_code = UNAVAILABLE_EXIT_CODE
    for round_index in range(rounds):
        last_code = _run_verifier_fetch(
            verifier_path=verifier_path,
            artifact=artifact,
            canonical_output=canonical_output,
            canonical_url=canonical_url,
            attempts=attempts,
            timeout_seconds=timeout_seconds,
        )
        if last_code == 0:
            return 0
        if last_code != UNAVAILABLE_EXIT_CODE:
            return last_code
        if round_index + 1 < rounds and backoff_seconds > 0:
            time.sleep(backoff_seconds)

    default_pinned_path, expected_digest = PINNED_ARTIFACTS[artifact]
    effective_secondary_url = (
        secondary_url
        if secondary_url is not None
        else (SECONDARY_URLS.get(artifact) if canonical_url is None else None)
    )
    if effective_secondary_url is not None:
        last_code = _run_verifier_fetch(
            verifier_path=verifier_path,
            artifact=artifact,
            canonical_output=canonical_output,
            canonical_url=effective_secondary_url,
            attempts=attempts,
            timeout_seconds=timeout_seconds,
        )
        if last_code == 0:
            try:
                secondary_digest = _sha256(canonical_output.read_bytes())
            except OSError:
                secondary_digest = None
            if secondary_digest == expected_digest:
                return 0
            canonical_output.unlink(missing_ok=True)
        elif last_code != UNAVAILABLE_EXIT_CODE:
            return last_code

    pinned_path = pinned_artifact or default_pinned_path
    try:
        pinned_bytes = pinned_path.read_bytes()
    except OSError as error:
        print(
            f"::error title=Pinned portfolio primitives {artifact} unavailable::"
            f"Could not read pinned {artifact} artifact: {error}",
            file=sys.stderr,
        )
        return DRIFT_EXIT_CODE

    actual_digest = _sha256(pinned_bytes)
    if actual_digest != expected_digest:
        print(
            f"::error title=Pinned portfolio primitives {artifact} digest mismatch::"
            f"Pinned {artifact} SHA-256 {actual_digest} does not match expected "
            f"{expected_digest}; release remains blocked.",
            file=sys.stderr,
        )
        return DRIFT_EXIT_CODE

    canonical_output.parent.mkdir(parents=True, exist_ok=True)
    canonical_output.write_bytes(pinned_bytes)
    print(
        f"::warning title=Canonical portfolio primitives {artifact} fallback::"
        f"Canonical {artifact} could not be fetched; using digest-verified pinned "
        f"copy (SHA-256 {actual_digest}).",
        file=sys.stderr,
    )
    advisory = {
        "code": "canonical_primitives_fetch_fallback",
        "artifact": artifact,
        "sha256": actual_digest,
        "fallback": "pinned",
    }
    print(json.dumps(advisory, sort_keys=True), file=sys.stderr)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch canonical portfolio primitives artifacts with retry, "
            "secondary-origin, and digest-pinned fallback."
        )
    )
    parser.add_argument(
        "--artifact",
        choices=tuple(PINNED_ARTIFACTS),
        required=True,
    )
    parser.add_argument("--canonical-output", type=Path, required=True)
    parser.add_argument("--verifier", type=Path, default=DEFAULT_VERIFIER)
    parser.add_argument("--canonical-url", default=None)
    parser.add_argument("--secondary-url", default=None)
    parser.add_argument("--pinned-artifact", type=Path, default=None)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--backoff-seconds", type=float, default=5.0)
    parser.add_argument("--attempts", type=int, choices=range(1, 6), default=4)
    parser.add_argument("--timeout-seconds", type=float, default=15.0)

    args = parser.parse_args()
    return fetch_with_fallback(
        args.artifact,
        args.canonical_output,
        verifier_path=args.verifier,
        canonical_url=args.canonical_url,
        secondary_url=args.secondary_url,
        pinned_artifact=args.pinned_artifact,
        rounds=args.rounds,
        backoff_seconds=args.backoff_seconds,
        attempts=args.attempts,
        timeout_seconds=args.timeout_seconds,
    )


if __name__ == "__main__":
    raise SystemExit(main())
