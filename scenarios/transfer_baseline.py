from __future__ import annotations

from .base import ScenarioBase, render_template, timer


class TransferBaselineScenario(ScenarioBase):
    scenario_name = "transfer_baseline"

    def run_once(self, run_index: int) -> dict[str, object]:
        result: dict[str, object] = {
            "scenario": self.scenario_name,
            "run_index": run_index,
            "success": False,
        }

        run_ids = self.build_run_ids(run_index)
        result.update(
            {
                "asset_id": run_ids["ASSET_ID"],
                "policy_id": run_ids["POLICY_ID"],
                "contract_definition_id": run_ids["CONTRACT_DEFINITION_ID"],
                "data_size_mb": self.config.get("data_size_mb", 1),
            }
        )

        try:
            self.create_common_resources(run_ids)

            dataset_request_payload = render_template(
                self.config["dataset_request_template_path"],
                run_ids,
            )
            dataset_response = self.consumer.request_dataset(dataset_request_payload)
            offer_id = self.extract_offer_id(dataset_response)
            result["offer_id"] = offer_id

            negotiation_vars = dict(run_ids)
            negotiation_vars["CONTRACT_OFFER_ID"] = offer_id
            negotiation_payload = render_template(
                self.config["negotiation_template_path"],
                negotiation_vars,
            )

            with timer() as t_neg:
                negotiation_response = self.consumer.start_negotiation(negotiation_payload)
                negotiation_id = negotiation_response["@id"]
                final_negotiation = self.wait_for_negotiation(negotiation_id)
            result["negotiation_latency_s"] = round(t_neg["duration_s"], 6)
            result["negotiation_id"] = negotiation_id
            result["negotiation_state"] = final_negotiation.get("state")

            agreement_id = self.extract_agreement_id(final_negotiation)
            if not agreement_id:
                result["error"] = final_negotiation.get("errorDetail") or "No contract agreement id found"
                return result

            result["contract_agreement_id"] = agreement_id

            transfer_vars = dict(run_ids)
            transfer_vars["CONTRACT_AGREEMENT_ID"] = agreement_id
            transfer_payload = render_template(
                self.config["transfer_template_path"],
                transfer_vars,
            )

            with timer() as t_transfer:
                transfer_response = self.consumer.start_transfer(transfer_payload)
                transfer_id = transfer_response["@id"]
                final_transfer = self.wait_for_transfer(transfer_id)

            result["transfer_id"] = transfer_id
            result["transfer_latency_s"] = round(t_transfer["duration_s"], 6)
            result["transfer_state"] = final_transfer.get("state")

            data_size_mb = float(self.config.get("data_size_mb", 1))
            duration = max(t_transfer["duration_s"], 1e-9)
            result["throughput_mb_s"] = round(data_size_mb / duration, 6)

            if final_transfer.get("state") in {"COMPLETED", "FINISHED", "DEPROVISIONED"}:
                result["success"] = True
            else:
                result["error"] = final_transfer.get("errorDetail") or f"Transfer ended in state={final_transfer.get('state')}"

            return result

        except Exception as exc:
            result["error"] = str(exc)
            return result
