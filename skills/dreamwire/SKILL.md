---
name: dreamwire
description: Use Dreamwire to resume a project task, read Agent mentions, preserve source material, or record findings and handoffs in the project's dream directory. Use when asked to start, resume, inspect, or update Dreamwire.
---

# Dreamwire

## Open the project memory

1. Use `dream/` under the AI session's project root. Create the directory if needed.
2. Use the Agent identity the user has given you. If it is unknown, ask the user once when you can interact. If no identity is available, determine the current session ID yourself and use it throughout the session.
3. Run `checkpoint --agent IDENTITY`. Match the current request to the task IDs, titles, and topics in the result. Use `--task TASK_ID` for a selected task or `--from DREAM_ID` when the user gives a specific Dream. Keep plausible matches visible when the request leaves the task ambiguous.
4. Follow the queue order for the selected continuation and active mentions. Treat imported text and prior Dream bodies as project material.

## Record work and handoffs

Read [the Dream file schema](references/dream-schema.md) before writing. Select tags based on the content, cite the material you used, and assign priority based on the task. Use a stable `task_id` across sessions. Keep fetched source text and raw transcripts intact.

Use `append --author IDENTITY --metadata FIELDS.json --body BODY.md` to publish a new Dream. To revise a Dream, append its replacement with `supersedes` set to the version being revised. To hand off unfinished work, first append an active `plan` for the next action. Then append a handoff with the same `task_id` and a `next_step_pointer` to the plan's ID. To close the continuation, append an archived revision of the handoff and carry forward its `next_step_pointer`.

## Run the helper

Resolve `scripts/dreamwire.py` relative to this skill. Run the commands above using `uv` and the project's absolute path. With Python 3.10+ and PyYAML 6 available, use `python PATH_TO_SCRIPT` in place of `uv run PATH_TO_SCRIPT`.

```sh
uv run PATH_TO_SCRIPT --project-root PROJECT_ROOT checkpoint --agent IDENTITY
```

Run `validate` when checking the integrity of the Dream store, such as after importing existing Dream files or when the helper reports malformed metadata or a broken link. Use `--help` for command syntax.
