# Engineering Process, Context & Review Standards

1. **Context hygiene:** Keep active prompts and docs scoped to the current problem; prune stale, unrelated project history rather than carrying bloat into new workstreams.
2. **Evidence over claims:** Only report tests, scans, commands, or metrics as passing after directly running them on the final revision and observing passing output.
3. **Clickable documentation links:** Always format external websites, specifications, repositories, and documentation references as clickable Markdown links (`[Name](https://...)`).
4. **Fail closed on security & secrets:** Reject hardcoded credentials, unpinned risky defaults, legacy insecure transports, and silent error swallowing.
5. **Clear rollback path:** Every infrastructure, schema, or production workflow change must explain how to revert cleanly and what audit trail or evidence it preserves.
6. **Blameless operations:** Treat incidents and regressions as system-design improvements backed by exact UTC timelines and automated guardrails.
