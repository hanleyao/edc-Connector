from __future__ import annotations

from .base import ScenarioBase, render_template, timer

# # 做最基础的控制面链路：
# create asset
# create policy
# create contract definition
# request dataset
# start negotiation
# 轮询 negotiation 状态

#协商基线场景，重点测的是：
# dataset/catalog 请求耗时
# contract negotiation 耗时

# 输出指标会包含：
# catalog_latency_s
# negotiation_latency_s
# offer_id
# contract_agreement_id
# success
# error

class NegotiationBaselineScenario(ScenarioBase):
    scenario_name = "negotiation_baseline"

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
            }
        )

        try:
            self.create_common_resources(run_ids)

            dataset_request_payload = render_template(
                self.config["dataset_request_template_path"],
                run_ids,
            )

            with timer() as t_catalog:
                dataset_response = self.consumer.request_dataset(dataset_request_payload)
            result["catalog_latency_s"] = round(t_catalog["duration_s"], 6)

            offer_id = self.extract_offer_id(dataset_response)
            result["offer_id"] = offer_id

            vars_for_negotiation = dict(run_ids)
            vars_for_negotiation["CONTRACT_OFFER_ID"] = offer_id

            negotiation_payload = render_template(
                self.config["negotiation_template_path"],
                vars_for_negotiation,
            )

            with timer() as t_negotiation:
                negotiation_response = self.consumer.start_negotiation(negotiation_payload)
                negotiation_id = negotiation_response["@id"]
                final_negotiation = self.wait_for_negotiation(negotiation_id)

            result["negotiation_latency_s"] = round(t_negotiation["duration_s"], 6)
            result["negotiation_id"] = negotiation_id
            result["negotiation_state"] = final_negotiation.get("state")

            agreement_id = self.extract_agreement_id(final_negotiation)
            result["contract_agreement_id"] = agreement_id

            state = final_negotiation.get("state")
            if agreement_id and state in {"FINALIZED", "CONFIRMED"}:
                result["success"] = True
            else:
                result["error"] = final_negotiation.get("errorDetail") or f"Negotiation ended in state={state}"

            return result

        except Exception as exc:
            result["error"] = str(exc)
            return result
