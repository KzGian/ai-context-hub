---
name: terraform-module-review
description: Pre-write design checklist and PR review workflow for Terraform AWS modules, verifying pure environment composition, external JSON policies, input validation, mock unit tests, TFLint, and Trivy compliance.
---

# Terraform Module Review

Run this checklist **before generating** HCL and **before approving** any Terraform pull request.

## 1. Architecture & Boundary Check
- Confirm `environments/<env>/main.tf` composes modules rather than mixing raw `resource` blocks into root orchestration.
- Verify the design explicitly records why a resource uses a custom module vs. a pinned Terraform Registry module.
- Confirm state isolation (`environments/dev`, `environments/prod`, explicit backend locks).

## 2. Policy & Security Hygiene
- Verify IAM, KMS, and S3 policies live in `policies/*.json` or `policies/*.json.tftpl` loaded with `file()` or `templatefile()`.
- Reject IAM `Allow` statements containing `"Action": "*"` or `"Resource": "*"`.
- Verify every data store enforces encryption at rest (`kms_key_arn` / `storage_encrypted`), rotation where supported, and zero public network exposure.

## 3. Contract & Verification
- Check module completeness: `terraform.tf`, `variables.tf` (with `validation`), `locals.tf`, `main.tf`, `outputs.tf`, `README.md`, and `tests/*.tftest.hcl`.
- Run and verify exit code `0`:
  - `terraform fmt -check -recursive`
  - `terraform validate` and `terraform test` (`mock_provider "aws"`)
  - `tflint --recursive`
  - `trivy config --severity HIGH,CRITICAL --exit-code 1 .`
  - `trivy fs --scanners secret --exit-code 1 .`
