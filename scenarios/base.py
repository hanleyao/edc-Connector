from __future__ import annotations
from pathlib import Path
import os
import csv
import json
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import requests


class EDCError(Exception):
    pass


class EDCManagementClient:
    def __init__(self, base_url: str, api_key: str, timeout: int = 30):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {
                "X-Api-Key": api_key,
                "Content-Type": "application/json",
            }
        )

    def _handle_response(self, response: requests.Response) -> Any:
        text = response.text.strip()
        if not response.ok:
            raise EDCError(
                f"HTTP {response.status_code} calling {response.request.method} "
                f"{response.request.url}: {text}"
            )

        if not text:
            return None

        try:
            return response.json()
        except Exception as exc:
            raise EDCError(f"Invalid JSON response: {text}") from exc

    def post(self, path: str, payload: dict[str, Any]) -> Any:
        response = self.session.post(
            f"{self.base_url}{path}",
            data=json.dumps(payload),
            timeout=self.timeout,
        )
        return self._handle_response(response)

    def get(self, path: str) -> Any:
        response = self.session.get(
            f"{self.base_url}{path}",
            timeout=self.timeout,
        )
        return self._handle_response(response)

    def put(self, path: str, payload: dict[str, Any]) -> Any:
        response = self.session.put(
            f"{self.base_url}{path}",
            data=json.dumps(payload),
            timeout=self.timeout,
        )
        return self._handle_response(response)

    def delete(self, path: str) -> Any:
        response = self.session.delete(
            f"{self.base_url}{path}",
            timeout=self.timeout,
        )
        return self._handle_response(response)

    # ---- EDC Management API helpers ----

    def create_asset(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.post("/v3/assets", payload)

    def create_policy(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.post("/v3/policydefinitions", payload)

    def create_contract_definition(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.post("/v3/contractdefinitions", payload)

    def request_dataset(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 对应 sample 中 /catalog/dataset/request
        return self.post("/v3/catalog/dataset/request", payload)

    def start_negotiation(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.post("/v3/contractnegotiations", payload)

    def get_negotiation(self, negotiation_id: str) -> dict[str, Any]:
        return self.get(f"/v3/contractnegotiations/{negotiation_id}")

    def start_transfer(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.post("/v3/transferprocesses", payload)

    def get_transfer(self, transfer_id: str) -> dict[str, Any]:
        return self.get(f"/v3/transferprocesses/{transfer_id}")


@dataclass
class MetricsRecorder:
    rows: list[dict[str, Any]] = field(default_factory=list)

    def add(self, row: dict[str, Any]) -> None:
        self.rows.append(row)

    def write_csv(self, output_path: str | Path) -> None:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if not self.rows:
            output_path.write_text("")
            return

        fieldnames: list[str] = sorted(
            {key for row in self.rows for key in row.keys()}
        )
        with output_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(self.rows)


@contextmanager
def timer() -> Any:
    start = time.perf_counter()
    result = {"duration_s": None}
    try:
        yield result
    finally:
        result["duration_s"] = time.perf_counter() - start


def wait_until(
    fn: Callable[[], dict[str, Any]],
    predicate: Callable[[dict[str, Any]], bool],
    timeout_s: int = 60,
    interval_s: float = 2.0,
) -> dict[str, Any]:
    start = time.time()
    last_result: dict[str, Any] | None = None

    while time.time() - start < timeout_s:
        last_result = fn()
        if predicate(last_result):
            return last_result
        time.sleep(interval_s)

    raise TimeoutError(f"Polling timed out after {timeout_s}s. Last result={last_result}")


def load_json_template(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _replace_in_obj(obj: Any, variables: dict[str, str]) -> Any:
    if isinstance(obj, dict):
        return {k: _replace_in_obj(v, variables) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_replace_in_obj(v, variables) for v in obj]
    if isinstance(obj, str):
        replaced = obj
        for key, value in variables.items():
            replaced = replaced.replace(f"{{{{{key}}}}}", str(value))
        return replaced
    return obj


def render_template(path: str | Path, variables: dict[str, str]) -> dict[str, Any]:
    raw = load_json_template(path)
    return _replace_in_obj(raw, variables)


class ScenarioBase:
    scenario_name = "base"

    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.provider = EDCManagementClient(
            base_url=config["provider_management_url"],
            api_key=config["api_key"],
            timeout=config.get("request_timeout_s", 30),
        )
        self.consumer = EDCManagementClient(
            base_url=config["consumer_management_url"],
            api_key=config["api_key"],
            timeout=config.get("request_timeout_s", 30),
        )

        self.provider_protocol_url = config["provider_protocol_url"]
        self.consumer_protocol_url = config["consumer_protocol_url"]
        self.provider_public_url = config.get("provider_public_url", "")

        self.poll_interval_s = float(config.get("poll_interval_s", 2.0))
        self.poll_timeout_s = int(config.get("poll_timeout_s", 120))

    def build_run_ids(self, run_index: int) -> dict[str, str]:
        exp_id = self.config["experiment_id"]
        unique_suffix = uuid.uuid4().hex[:8]
        return {
            "ASSET_ID": f"{exp_id}-asset-{run_index}-{unique_suffix}",
            "POLICY_ID": f"{exp_id}-policy-{run_index}-{unique_suffix}",
            "CONTRACT_DEFINITION_ID": f"{exp_id}-contract-{run_index}-{unique_suffix}",
            "PROVIDER_PROTOCOL_URL": self.provider_protocol_url,
            "CONSUMER_PROTOCOL_URL": self.consumer_protocol_url,
            "PROVIDER_PUBLIC_URL": self.provider_public_url,
        }

    def create_common_resources(self, run_ids: dict[str, str]) -> dict[str, Any]:
        asset_payload = render_template(
            self.config["asset_template_path"],
            run_ids,
        )
        policy_payload = render_template(
            self.get_policy_template_path(),
            run_ids,
        )
        contract_payload = render_template(
            self.config["contract_definition_template_path"],
            run_ids,
        )

        asset_resp = self.provider.create_asset(asset_payload)
        policy_resp = self.provider.create_policy(policy_payload)
        contract_resp = self.provider.create_contract_definition(contract_payload)

        return {
            "asset_response": asset_resp,
            "policy_response": policy_resp,
            "contract_definition_response": contract_resp,
        }


def ensure_parent_dir(path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)


def create_test_file(path: str | Path, size_mb: int) -> int:
    """
    创建指定大小的测试文件，返回字节数。
    """
    path = Path(path)
    ensure_parent_dir(path)

    total_bytes = int(size_mb * 1024 * 1024)
    chunk = b"a" * (1024 * 1024)

    with path.open("wb") as f:
        full_chunks = total_bytes // len(chunk)
        remaining = total_bytes % len(chunk)

        for _ in range(full_chunks):
            f.write(chunk)
        if remaining:
            f.write(b"a" * remaining)

    return total_bytes


def remove_file_if_exists(path: str | Path) -> None:
    path = Path(path)
    if path.exists():
        path.unlink()


def wait_for_file(path: str | Path, timeout_s: int = 120, interval_s: float = 1.0) -> Path:
    path = Path(path)
    start = time.time()

    while time.time() - start < timeout_s:
        if path.exists() and path.is_file():
            return path
        time.sleep(interval_s)

    raise TimeoutError(f"File not found within {timeout_s}s: {path}")