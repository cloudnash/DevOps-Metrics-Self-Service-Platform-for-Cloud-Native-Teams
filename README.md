# DevOps Metrics & Self-Service Platform for Cloud-Native Teams

A self-service internal developer platform that gives engineering teams automated **CI/CD pipelines**, **DORA metrics tracking**, and **observability** out of the box — built to reduce the operational load on DevOps teams supporting cloud-native software at scale.

> Built to simulate the real-world responsibilities of a DevOps engineer supporting large engineering teams: pipeline design, container orchestration, config management, and measurable delivery metrics.

---

## Why this exists

Engineering teams scaling past a handful of services usually run into the same wall: every team reinvents its own CI/CD pipeline, nobody agrees on what "healthy delivery" looks like, and incidents get diagnosed from memory instead of data. This project is a reference implementation of a **platform layer** that:

- Gives any team a working GitLab CI + Jenkins pipeline in one merge request (self-service, not a ticket to the platform team)
- Automatically computes the four **DORA metrics** — Deployment Frequency, Lead Time for Changes, Change Failure Rate, and MTTR — from Git and CI history
- Ships observability (Prometheus + Grafana) as a default, not an afterthought
- Manages all infrastructure and configuration as code, so environments are reproducible and auditable

---

## Architecture

```
                        ┌───────────────────────────┐
                        │        Developer          │
                        │   (git push / merge req)  │
                        └─────────────┬─────────────┘
                                      │
                 ┌────────────────────┼────────────────────┐
                 │                    │                    │
          ┌──────▼──────┐     ┌───────▼───────┐    ┌───────▼───────┐
          │  GitLab CI   │     │    Jenkins    │    │  Git webhook   │
          │  (lint/test/ │     │ (legacy infra │     │  → metrics    │
          │  build/scan) │     │  pipelines)   │     │   collector   │
          └──────┬──────┘     └───────┬───────┘    └───────┬───────┘
                 │                    │                    │
                 └────────────┬───────┘                    │
                              │                             │
                       ┌──────▼──────┐               ┌──────▼───────┐
                       │  Docker /   │               │  DORA metrics │
                       │  Kubernetes │               │  Python engine│
                       │ (EKS + Helm)│               │  → Prometheus │
                       └──────┬──────┘               └──────┬───────┘
                              │                              │
                       ┌──────▼──────────────────────────────▼──────┐
                       │         Prometheus + Grafana                │
                       │   (service health + delivery performance)   │
                       └──────────────────────────────────────────────┘

          Infrastructure & config for all of the above:
                Terraform (provisioning) + Ansible (configuration)
```

---

## Key Features

### 1. Self-service CI/CD (GitLab CI + Jenkins)
- Reusable `.gitlab-ci.yml` template with lint → unit test → Trivy security scan → build → push → deploy stages
- Parallel Jenkinsfile for teams still on Jenkins-based infra, using shared library pattern to avoid pipeline duplication
- Rollback stage that redeploys the last known-good image tag on failed health checks

### 2. DORA metrics engine (`scripts/dora_metrics.py`)
- Pulls deployment events and commit history via the GitLab API
- Calculates:
  - **Deployment Frequency** — deploys/day per service
  - **Lead Time for Changes** — commit → production time
  - **Change Failure Rate** — % of deploys triggering a rollback or incident
  - **MTTR** — time from incident-open to incident-resolved
- Pushes results as Prometheus metrics via a `/metrics` endpoint for Grafana to consume

### 3. Infrastructure as Code
- **Terraform** modules provisioning an EKS cluster, VPC/subnets, IAM roles (least-privilege), and the monitoring namespace
- **Ansible** playbooks for bootstrapping self-hosted GitLab Runners and Jenkins agents (users, Docker, node exporter, hardening)
- Remote state + workspaces for multi-environment (dev/staging/prod) deployments

### 4. Observability by default
- Prometheus + node-exporter + kube-state-metrics deployed via Helm
- Pre-built Grafana dashboard (`grafana/dora-dashboard.json`) showing DORA metrics alongside service health (latency, error rate, CPU/memory)
- Alertmanager rules for deployment failure and SLO burn-rate alerts

### 5. Kubernetes-native deployment
- Helm chart with liveness/readiness probes, HPA, and rolling update strategy
- Namespace-per-team isolation with RBAC and resource quotas

---

## Tech Stack

| Layer | Tools |
|---|---|
| CI/CD | GitLab CI, Jenkins (shared libraries), Trivy |
| Container Orchestration | Docker, Kubernetes, Helm |
| Infrastructure as Code | Terraform, Ansible |
| Cloud | AWS (EKS, VPC, IAM, S3 remote state) |
| Observability | Prometheus, Grafana, Alertmanager, kube-state-metrics |
| Metrics Engine | Python (GitLab API, `prometheus_client`) |
| Config/Secrets | AWS Secrets Manager, Kubernetes Secrets, RBAC |

---

## Repository Structure

```
.
├── .gitlab-ci.yml                 # Self-service pipeline template
├── jenkins/Jenkinsfile             # Jenkins equivalent pipeline
├── terraform/                      # EKS + VPC + IAM provisioning
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
├── ansible/
│   └── playbook.yml                 # Runner/agent bootstrap & hardening
├── k8s/
│   ├── deployment.yaml              # HPA, probes, rolling update
│   └── rbac.yaml
├── scripts/
│   └── dora_metrics.py              # DORA metrics collector
├── grafana/
│   └── dora-dashboard.json          # Importable dashboard
└── docs/
    └── onboarding-a-new-team.md     # Self-service runbook
```

---

## Getting Started

```bash
# 1. Provision infrastructure
cd terraform && terraform init && terraform apply

# 2. Configure runners/agents
ansible-playbook -i inventory ansible/playbook.yml

# 3. Deploy observability stack
helm install monitoring ./k8s --namespace monitoring --create-namespace

# 4. Start the metrics engine
python scripts/dora_metrics.py --gitlab-url $GITLAB_URL --project-id $PROJECT_ID
```

Full walkthrough for onboarding a new team onto the platform: [`docs/onboarding-a-new-team.md`](docs/onboarding-a-new-team.md)

---

## Roadmap

- [ ] GitHub Actions adapter alongside GitLab CI / Jenkins
- [ ] Slack/Teams alerting integration for SLO burn-rate alerts
- [ ] Cost-per-deployment tracking alongside DORA metrics
- [ ] OPA policy gates in the pipeline for compliance checks

---

## License

MIT
