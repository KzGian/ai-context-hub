---
name: pr-audit-checklist
description: Structured engineering pull request review workflow focusing on correctness, security boundaries, failure modes, test evidence, and rollback safety across any stack.
---

# Pull Request Audit Checklist

Apply this structured review when auditing any PR or diff.

## 1. Correctness & Edge Cases
- Verify inputs, null/empty states, timeouts, concurrency/race conditions, and cleanup paths.
- Flag silent fallbacks that mask failures or weaken fail-closed behavior.

## 2. Security & Secrets
- Confirm zero hardcoded secrets, tokens, keys, or personal data in code, fixtures, or CI logs.
- Check least-privilege permissions (`GITHUB_TOKEN`, IAM policies, RBAC, DB roles).

## 3. Verification & Rollback
- Confirm automated tests cover both happy paths and negative failure cases.
- Verify CI/test commands ran on the current commit without skipped assertions.
- Ensure the change documents rollback steps if the release misbehaves.
