# Kubernetes & MLOps Platform Rules

1. **Pod security baseline:** Run containers as non-root (`runAsNonRoot: true`), drop all Linux capabilities (`drop: ["ALL"]`), disallow privilege escalation (`allowPrivilegeEscalation: false`), and enable `readOnlyRootFilesystem: true` with explicit `emptyDir` mounts where needed.
2. **Resource & health discipline:** Every container must declare CPU/memory `requests` and `limits`, plus `readinessProbe` and `livenessProbe`.
3. **Network isolation & RBAC:** Start namespaces with default-deny `NetworkPolicy` rules and grant Pods dedicated least-privilege `ServiceAccount` roles (`automountServiceAccountToken: false` unless API access is required).
4. **Reproducible MLOps delivery:** Promote models through immutable image tags/digests and registered model versions (`MLflow` / model registry), authenticating cloud pipelines via short-lived OIDC tokens rather than static IAM keys.
5. **Local parity first:** Validate manifests in ephemeral local clusters (`kind` + `kubectl` + `k9s` + `trivy config`) before touching cloud clusters (EKS).
