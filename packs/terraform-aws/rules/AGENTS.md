# Terraform & AWS Platform Rules

1. **Pure module composition:** `environments/<env>/main.tf` composes only `module "..." {}` blocks; keep raw `resource` blocks inside single-responsibility modules under `modules/<name>/`.
2. **Externalize JSON policies:** Store IAM trust policies, IAM permission policies, KMS key policies, and S3 bucket policies in `policies/*.json` or `policies/*.json.tftpl` and load via `file()` / `templatefile()`. Never embed large policy `jsonencode(...)` blobs inline in HCL.
3. **Justify Registry vs. custom modules upfront:** Explicitly document whether a workload wraps pinned official Terraform Registry modules (`terraform-aws-modules/*`) or authors custom modules for LocalStack parity and audit clarity.
4. **Zero wildcards / encryption by default:** Reject `*` actions/resources in IAM policies (`Allow`), enforce KMS rotation, S3 public access blocks, TLS-only bucket policies, and strict `validation {}` blocks.
5. **Fail-closed QA gate:** Never merge without `terraform fmt -check -recursive`, `terraform validate`, `terraform test`, `tflint --recursive`, `trivy config --severity HIGH,CRITICAL --exit-code 1 .`, secret scan, and `terraform-docs --output-check`.
