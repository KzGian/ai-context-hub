# Terraform & AWS Platform Rules

Validate these architectural standards **before writing any HCL** to avoid costly structural rewrites.

1. **Pre-write skill & design alignment:** Review active architecture, testing, and security guidelines before generating Terraform/OpenTofu files.
2. **Pure module composition in `environments/`:** `environments/<env>/main.tf` MUST compose only `module "..." {}` blocks. Do not mix raw `resource "..." {}` blocks into root environment orchestration unless explicitly justified upfront. Follow the hierarchy: `resource` -> Resource Module (`modules/<name>/`) -> Composition (`environments/<env>/`).
3. **Explicit Registry vs. custom module decision:** Document upfront whether a workload wraps pinned official Terraform Registry modules (for example `terraform-aws-modules/eks/aws` or `terraform-aws-modules/vpc/aws`) or authors focused custom Resource Modules for audit policy transparency and local emulator parity.
4. **External JSON policies (no inline policy blobs):** Store all IAM trust policies, IAM permission policies, KMS key policies, and S3 bucket policies in `policies/*.json` or `policies/*.json.tftpl` inside the owning module and load them via `file()` or `templatefile("${path.module}/policies/...", {...})`. Never embed large `jsonencode(...)` policy documents inline in HCL.
5. **Zero wildcards & encryption by default:** Reject `*` actions or resources in IAM `Allow` statements; enforce KMS encryption with rotation, S3 Public Access Block, TLS-only bucket policies, and strict `validation {}` blocks on variables.
6. **Standard module contract:** Every module under `modules/<name>/` should include `terraform.tf`, `variables.tf` (strict validations), `locals.tf`, `main.tf` (`count`/`for_each` first, `tags`/`depends_on`/`lifecycle` last), `outputs.tf`, `policies/*.json.tftpl` (when policies exist), `README.md`, and native `tests/*.tftest.hcl` using `mock_provider "aws"` + negative `expect_failures`.
7. **Fail-closed QA gate:** Never commit without passing `terraform fmt -check -recursive`, `terraform validate`, `terraform test`, `tflint --recursive`, `trivy config --severity HIGH,CRITICAL --exit-code 1 .`, `trivy fs --scanners secret --exit-code 1 .`, and `terraform-docs --output-check`.
8. **Response contract:** Summarize assumptions/versions, risk category, design tradeoffs, exact verification commands, and rollback steps.
