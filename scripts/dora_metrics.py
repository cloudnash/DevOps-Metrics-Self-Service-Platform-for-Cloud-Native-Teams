#!/usr/bin/env python3
"""
dora_metrics.py

Collects the four DORA metrics (Deployment Frequency, Lead Time for Changes,
Change Failure Rate, MTTR) from a GitLab project's deployment and commit
history, and exposes them on a /metrics endpoint for Prometheus to scrape.

Usage:
    python dora_metrics.py --gitlab-url https://gitlab.com --project-id 12345345
"""

import argparse
import time
import logging
from datetime import datetime, timezone
from statistics import mean

import requests
from prometheus_client import start_http_server, Gauge

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("dora_metrics")

DEPLOY_FREQUENCY = Gauge("dora_deployment_frequency_per_day", "Deployments per day", ["environment"])
LEAD_TIME = Gauge("dora_lead_time_for_changes_hours", "Hours from commit to deploy", ["environment"])
CHANGE_FAILURE_RATE = Gauge("dora_change_failure_rate_percent", "Percent of deploys causing rollback/incident", ["environment"])
MTTR = Gauge("dora_mean_time_to_restore_hours", "Mean hours to resolve an incident", ["environment"])


class GitLabDoraCollector:
    def __init__(self, base_url: str, project_id: str, token: str, environment: str = "production"):
        self.base_url = base_url.rstrip("/")
        self.project_id = project_id
        self.environment = environment
        self.session = requests.Session()
        self.session.headers.update({"PRIVATE-TOKEN": token})

    def _get(self, path: str, params: dict | None = None) -> list:
        url = f"{self.base_url}/api/v4/projects/{self.project_id}/{path}"
        resp = self.session.get(url, params=params or {})
        resp.raise_for_status()
        return resp.json()

    def fetch_deployments(self, lookback_days: int = 30) -> list:
        return self._get("deployments", {"order_by": "created_at", "sort": "desc", "per_page": 100})

    def fetch_incidents(self) -> list:
        return self._get("issues", {"labels": "incident", "state": "closed", "per_page": 100})

    def compute_deployment_frequency(self, deployments: list, lookback_days: int) -> float:
        successful = [d for d in deployments if d.get("status") == "success"]
        return round(len(successful) / lookback_days, 2) if lookback_days else 0.0

    def compute_lead_time(self, deployments: list) -> float:
        deltas = []
        for d in deployments:
            if d.get("status") != "success":
                continue
            commit_time = d.get("deployable", {}).get("commit", {}).get("created_at")
            deploy_time = d.get("created_at")
            if not commit_time or not deploy_time:
                continue
            t1 = datetime.fromisoformat(commit_time.replace("Z", "+00:00"))
            t2 = datetime.fromisoformat(deploy_time.replace("Z", "+00:00"))
            deltas.append((t2 - t1).total_seconds() / 3600)
        return round(mean(deltas), 2) if deltas else 0.0

    def compute_change_failure_rate(self, deployments: list) -> float:
        total = len(deployments)
        if total == 0:
            return 0.0
        failed = len([d for d in deployments if d.get("status") in ("failed", "canceled")])
        return round((failed / total) * 100, 2)

    def compute_mttr(self, incidents: list) -> float:
        deltas = []
        for issue in incidents:
            created = issue.get("created_at")
            closed = issue.get("closed_at")
            if not created or not closed:
                continue
            t1 = datetime.fromisoformat(created.replace("Z", "+00:00"))
            t2 = datetime.fromisoformat(closed.replace("Z", "+00:00"))
            deltas.append((t2 - t1).total_seconds() / 3600)
        return round(mean(deltas), 2) if deltas else 0.0

    def collect_once(self, lookback_days: int = 30):
        deployments = self.fetch_deployments(lookback_days)
        incidents = self.fetch_incidents()

        freq = self.compute_deployment_frequency(deployments, lookback_days)
        lead_time = self.compute_lead_time(deployments)
        cfr = self.compute_change_failure_rate(deployments)
        mttr = self.compute_mttr(incidents)

        DEPLOY_FREQUENCY.labels(environment=self.environment).set(freq)
        LEAD_TIME.labels(environment=self.environment).set(lead_time)
        CHANGE_FAILURE_RATE.labels(environment=self.environment).set(cfr)
        MTTR.labels(environment=self.environment).set(mttr)

        log.info(
            "deploy_freq=%s/day lead_time=%sh change_failure_rate=%s%% mttr=%sh",
            freq, lead_time, cfr, mttr,
        )


def main():
    parser = argparse.ArgumentParser(description="DORA metrics collector for GitLab projects")
    parser.add_argument("--gitlab-url", required=True, help="Base GitLab URL, e.g. https://gitlab.com")
    parser.add_argument("--project-id", required=True, help="GitLab numeric project ID")
    parser.add_argument("--token", default=None, help="GitLab private token (or set GITLAB_TOKEN env var)")
    parser.add_argument("--environment", default="production")
    parser.add_argument("--interval", type=int, default=300, help="Polling interval in seconds")
    parser.add_argument("--port", type=int, default=9200, help="Port to expose /metrics on")
    args = parser.parse_args()

    import os
    token = args.token or os.environ.get("GITLAB_TOKEN")
    if not token:
        raise SystemExit("A GitLab token is required via --token or GITLAB_TOKEN env var")

    collector = GitLabDoraCollector(args.gitlab_url, args.project_id, token, args.environment)

    start_http_server(args.port)
    log.info("Serving DORA metrics on :%s/metrics", args.port)

    while True:
        try:
            collector.collect_once()
        except Exception as exc:  # noqa: BLE001
            log.error("Collection failed: %s", exc)
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
