# Agent mode (optional)

Agent mode is off by default. Existing apps behave exactly as before.

```yaml
agent:
  enabled: true
  max_subquestions: 3   # 1 to 5
```

When on, a compound question such as "What is the rate limit? How do I rotate the key?" is split into focused sub-questions. Each sub-question is searched on its own, in addition to the whole question, and the evidence is merged, deduplicated and numbered as usual. Answers still cite only the numbered evidence, and the same citation checks run.

With a real model, the model writes the sub-questions (one per line, checked by the same contract as search queries). With the mock model, or if the model fails or answers badly, the question is split on its own question marks, semicolons and "and" followed by a question word. A question that asks one thing is searched as before.

This is a bounded planner, not an open-ended loop: at most `max_subquestions` extra searches per question, no tool calls, no code execution. Build with AI does not write this block; it keeps the default (off). Turn it on in the YAML or the config file.

Chat memory is a separate setting (`memory.enabled`), so "agent on or off" and "chat on or off" are two independent choices.
