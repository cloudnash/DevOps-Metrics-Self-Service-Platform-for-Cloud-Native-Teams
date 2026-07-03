# Onboarding a New Team onto the Platform

This runbook lets any engineering team self-serve onto the platform without filing a ticket with the DevOps team.

## 1. Request a namespace

Open a merge request against `platform-config` adding your team to `teams.yaml`:

```yaml
teams:
  - name: payments
    namespace: payments-prod
    quota:
      cpu: "4"
      memory: "8Gi"
```

A pipeline auto-applies the Terraform/Kubernetes changes on merge — no manual `kubectl apply` needed.

## 2. Add the CI template to your repo

Copy `.gitlab-ci.yml` (or `jenkins/Jenkinsfile` if your team runs on Jenkins) into your service repo. Set the following CI/CD variables in your project settings:

| Variable | Description |
|---|---|
| `KUBE_NAMESPACE` | Your team's namespace from step 1 |
| `SERVICE_URL` | Public health-check URL used by the `verify-health` stage |
| `CI_REGISTRY_*` | Auto-populated by GitLab |

## 3. Enable metrics collection

Add your project ID to the DORA metrics engine's target list, and it starts publishing Deployment Frequency, Lead Time, Change Failure Rate, and MTTR to the shared Grafana instance within one polling interval (default 5 minutes).

## 4. Import the dashboard

In Grafana: **Dashboards → Import → Upload `grafana/dora-dashboard.json`**. Select your team's Prometheus data source label.

## 5. You're live

From this point, every merge to `main` lints, tests, scans, builds, deploys, and health-checks automatically, with a rollback on failure and your delivery metrics visible on the shared dashboard.
