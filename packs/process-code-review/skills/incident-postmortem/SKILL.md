---
name: incident-postmortem
description: Blameless post-incident analysis playbook producing an exact UTC timeline, root cause chain, blast radius assessment, detection gaps, and concrete preventive action items.
---

# Blameless Incident Postmortem

Use this format when documenting an outage, failed deployment, or security/CI regression.

## Required Sections
1. **Impact Summary:** Services affected, duration, customer/pipeline blast radius, and severity.
2. **UTC Timeline:** Exact timestamps for trigger, detection/alert, mitigation, and full recovery.
3. **Root Cause Analysis:** Distinguish the immediate trigger from systemic contributors (missing check, coupling, silent timeout).
4. **What Worked / Gaps:** What controls caught or contained the issue vs. what delayed detection or recovery.
5. **Preventive Actions:** Concrete code, test, or monitoring changes with owner and verification criterion (automated guardrail > manual reminder).
