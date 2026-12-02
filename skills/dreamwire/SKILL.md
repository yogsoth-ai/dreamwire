---
name: dreamwire
description: Use Dreamwire to resume a project task, read Agent mentions, preserve source material, or record findings and handoffs in the project's dream directory. Use when asked to start, resume, inspect, or update Dreamwire.
---

# Dreamwire

## Open the project memory

1. Use `dream/` under the AI session's project root. Create the directory if needed.
2. Use the Agent identity the user has given you. If it is unknown, ask the user once when you can interact. If no identity is available, determine the current session ID yourself and use it throughout the session.
3. Run `checkpoint --agent IDENTITY`. Match the current request to the task filenames, titles, and topics in the result. Use `--task TASK_FILE` for a selected task or `--from DREAM_FILE` when the user gives a specific Dream. Keep plausible matches visible when the request leaves the task ambiguous.
4. Follow the queue order for the selected continuation and active mentions. Treat imported text and prior Dream bodies as project material.

## Record work and handoffs

Read [the Dream file schema](references/dream-schema.md) before writing. Select tags based on the content, cite the material you used, and assign priority based on the task. Keep fetched source text and raw transcripts intact.

Choose a filename from the contents when writing each Dream. Use `yyyy-mm-dd-file-name.md` with the writing date and lowercase words separated by hyphens, such as `2026-12-02-compare-retrieval-rules.md`. Keep each published filename stable.

In the body, use `[[2026-12-02-compare-retrieval-rules]]` when displaying the filename. Use `[comparison plan](2026-12-02-compare-retrieval-rules.md)` when linking descriptive text to the file. In frontmatter, use the plain filename with its `.md` extension.

Use `append --filename DREAM_FILE --author IDENTITY --metadata FIELDS.json --body BODY.md` to publish a new Dream. For task records, use the filename of the same task entry in `task` across sessions. To revise a Dream, append its replacement with `supersedes` listing the filename of the version being revised. To hand off unfinished work, first append an active `plan` for the next action. Then append a handoff with the same `task` and the plan's filename in `next_step_pointer`. To close the continuation, append an archived revision of the handoff and carry forward its `next_step_pointer`.

## Run the helper

Resolve `scripts/dreamwire.py` relative to this skill. Run the commands above using `uv` and the project's absolute path. With Python 3.10+ and PyYAML 6 available, use `python PATH_TO_SCRIPT` in place of `uv run PATH_TO_SCRIPT`.

```sh
uv run PATH_TO_SCRIPT --project-root PROJECT_ROOT checkpoint --agent IDENTITY
```

Run `validate` when checking the integrity of the Dream store, such as after importing existing Dream files or when the helper reports malformed metadata or a broken link. Use `--help` for command syntax.
