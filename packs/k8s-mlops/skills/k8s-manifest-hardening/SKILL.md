---
name: k8s-manifest-hardening
description: Workflow for authoring, hardening, and validating Kubernetes Deployment, ServiceAccount, and NetworkPolicy manifests with security contexts, probes, resource quotas, and Trivy checks before cluster deployment.
---

# Kubernetes Manifest Hardening

Follow these steps whenever writing or auditing Kubernetes YAML or Helm charts.

## 1. Pod & Container Security Context
- Set Pod `securityContext.runAsNonRoot: true` and explicit non-zero `runAsUser` / `fsGroup`.
- Set Container `securityContext` with:
  - `allowPrivilegeEscalation: false`
  - `readOnlyRootFilesystem: true`
  - `capabilities.drop: ["ALL"]`
- Disable `automountServiceAccountToken: false` on pods that do not call the Kubernetes API.

## 2. Reliability & Blast-Radius Controls
- Pin container image tags (prefer digest or immutable release tag, never `:latest` in production).
- Set `resources.requests` and `resources.limits` for `cpu` and `memory`.
- Configure HTTP/TCP `readinessProbe` and `livenessProbe` with conservative thresholds.
- Add namespace-scoped `NetworkPolicy` restricting ingress/egress to explicit ports and pod/namespace selectors.

## 3. Local Verification Before Apply
1. Dry-run schema validation against cluster or local `kind`: `kubectl apply --dry-run=client -f manifests/`
2. Scan misconfigurations: `trivy config --severity HIGH,CRITICAL --exit-code 1 manifests/`
3. Test rollout cleanly in `kind` and inspect pods/logs/events via `k9s`.
