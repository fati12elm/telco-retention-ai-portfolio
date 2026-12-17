"""Pipeline de demonstration Node-RED et publication des rapports."""
import json
import os
from pathlib import Path
from uuid import UUID

import requests

from prefect import flow, get_run_logger
from prefect.runtime import flow_run

from scripts.prefect_monthly import monthly_flow


ROOT = Path(__file__).resolve().parents[1]


def build_demo_summary(folder, run_id):
    folder = Path(folder)
    run_id = str(UUID(str(run_id)))

    campaign = json.loads(
        (folder / "campaign_summary.json").read_text(
            encoding="utf-8"
        )
    )

    monitor = json.loads(
        (folder / "monitor.json").read_text(
            encoding="utf-8"
        )
    )

    if campaign.get("demo") is not True:
        raise ValueError("Le rapport campagne doit etre une demonstration.")

    if monitor.get("demo") is not True:
        raise ValueError("Le rapport derive doit etre une demonstration.")

    if str(campaign["model_version"]) != str(monitor["model_version"]):
        raise ValueError("Versions du modele incoherentes.")

    if campaign["total_customers"] != monitor["rows"]:
        raise ValueError("Nombre de clients incoherent.")

    return {
        "schema_version": 1,
        "run_id": run_id,
        "demo": True,
        "campaign_month": campaign["campaign_month"],
        "model_version": str(campaign["model_version"]),
        "total_customers": campaign["total_customers"],
        "targeted": campaign["targeted"],
        "total_offer_cost_mad": campaign["total_offer_cost_mad"],
        "expected_net_gain_mad": campaign["expected_net_gain_mad"],
        "budget_mad": campaign["assumptions"]["budget_mad"],
        "assumed_retention_effect": campaign["assumptions"]["assumed_retention_effect"],
        "drift_alert": monitor["alert"],
        "drift_features": len(monitor["features"]),
        "drift_alert_count": sum(
            feature["alert"] is True
            for feature in monitor["features"]
        ),
        "small_sample_warning": monitor["small_sample_warning"],
        "simulated_drift": monitor["simulated"]
    }


def publish_demo_summary(folder, run_id):
    summary = build_demo_summary(folder, run_id)

    run_id = summary["run_id"]
    key = "telco-demo-report-" + run_id

    base = os.environ["PREFECT_API_URL"].rstrip("/")

    payload = {
        "key": key,
        "type": "markdown",
        "description": "Indicateurs agreges Telco - demonstration IBM",
        "flow_run_id": run_id,
        "data": json.dumps(
            summary,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False
        )
    }

    existing = requests.post(
        base + "/artifacts/filter",
        json={
            "artifacts": {
                "key": {"any_": [key]}
            },
            "limit": 2
        },
        timeout=(3, 15),
        allow_redirects=False
    )

    existing.raise_for_status()
    matches = existing.json()

    if not isinstance(matches, list):
        raise RuntimeError("Reponse Artifacts invalide.")

    if len(matches) > 1:
        raise RuntimeError("Doublons Artifacts detectes.")

    if matches:
        artifact = matches[0]

        if (
            artifact.get("key") == key
            and artifact.get("flow_run_id") == run_id
            and artifact.get("data") == payload["data"]
        ):
            return artifact["id"]

        raise RuntimeError("Artifact existant incoherent.")

    response = requests.post(
        base + "/artifacts/",
        json=payload,
        timeout=(3, 15),
        allow_redirects=False
    )

    response.raise_for_status()

    artifact = response.json()

    if artifact.get("flow_run_id") != run_id:
        raise RuntimeError("Association Artifact incorrecte.")

    return artifact["id"]


@flow(name="Telco — démonstration Node-RED", persist_result=False)
def node_red_demo():
    run_id = str(flow_run.id)
    output = f"reports/node-red/{run_id}"

    result = monthly_flow(
        "reports/2026-12/demo_batch.csv",
        "2026-12",
        output,
        demo=True
    )

    if not os.getenv("PREFECT_API_URL"):
        get_run_logger().info(
            "Mode local sans API Prefect configuree : "
            "rapports conserves sur disque."
        )
        return result

    artifact_id = publish_demo_summary(
        ROOT / output,
        run_id
    )

    get_run_logger().info(
        "Rapport agrege publie : %s",
        artifact_id
    )

    return {
        **result,
        "artifact_id": artifact_id
    }


if __name__ == "__main__":
    node_red_demo.serve(name="demo-ibm")
