# Phase 3 retro: from a router to an agent

## What changed from Phase 1

The regex classifier and `route_by_category` were replaced by one `agent` node that can call `search_trails` or `ask_clarifying_question`, with a `tools` → `agent` loop. Everything around it (input/output guardrails, `StreamGuard`, SSE events, `respond`) was reused unchanged through an editable path dependency on `trailmate-workflow`.

## What went well

- **Limits live in code.** Bounding searches by *unbinding the tools* is stronger than any instruction. The model physically can't call a tool it isn't offered.
- **Retrieval and reasoning split cleanly.** Phase 2 deliberately left "quiet version of the popular waterfall hike" ambiguous. The search service reports `close_call`, and the agent decides what to do with it. Neither layer pretends to be the other.
- **Scripted models make agent tests deterministic.** Every decision path, including failures, has a test that runs in under a second.

## What surprised us

- **A small model will happily answer from "memory".** `qwen3:4b-instruct` answered "a short flat walk for a toddler" without searching. It named a real trail from the dataset, then invented its distance. Nothing crashed, and the reply *looked* fine. Only `decision_check.py` (expected decision per message) exposed it. One sentence ("You know NO trails yourself…") fixed it: 16/16 afterwards. **Lesson:** measure decisions, not just outputs.
- **Clarifying by plain text vs. the tool.** The model often asks its question as ordinary text instead of calling `ask_clarifying_question`. Both reach the user correctly, but the decision label then reads `answer`. A stricter design could detect a question-only reply. We accepted it and documented it.
- **The model sometimes clarifies where we expected a search** ("the quiet version of the popular waterfall hike"). That's reasonable behaviour, but it means a live demo can't promise one path. The scripted tests pin the plumbing (the `close_call` flag reaches the model). The model's choice is judged live.

## What I'd do next

- Grade final answers too, not just decisions: check that every trail named appears in that turn's search results. That's a deterministic check that could become an output-guardrail rule.
- ~~Persist conversations so they survive restarts~~: done, in SQLite, with each turn's trace for the chat page. Still open: a LangGraph checkpointer (every intermediate state, resumable runs) and Postgres, to scale past one process.
- Try a larger model behind the `smart` tier and compare `decision_check.py` scores. The test harness makes that a one-line change.
