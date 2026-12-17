# Engineering Process & Review Standards

1. **Evidence over claims:** Only report tests, scans, commands, or metrics as passing after observing their actual output on the final revision.
2. **Fail closed on security & secrets:** Reject hardcoded credentials, unpinned risky defaults, and silent exception swallowing.
3. **Clear rollback path:** Every infrastructure, schema, or production workflow change must state how to revert cleanly and what audit trail or evidence it preserves.
4. **Blameless operations:** Treat incidents and production defects as system-design improvements backed by reproducible timelines and automated guardrails.
