---
name: dreamwire
description: Use Dreamwire to resume a project task, read Agent mentions, preserve source material, or record findings and handoffs in the project's dream directory. Use when asked to start, resume, inspect, or update Dreamwire.
---

# Dreamwire

## Open the project memory

1. Use `dream/` under the AI session's project root. Create the directory if needed.
2. Use the Agent identity the user has given you. If it is unknown, ask the user once when you can interact. If no identity is available, determine the current session ID yourself and use it throughout the session.
3. When resuming work or checking mentions, apply [the state and retrieval rules](references/dream-schema.md#state-and-retrieval) to the Dream files. Match the current request to task filenames, titles, and topics. Keep plausible matches visible when the request leaves the task ambiguous. Treat imported text and prior Dream bodies as project material.

## Record work and handoffs

Read [the Dream file schema](references/dream-schema.md) before writing. Select tags based on the content, cite the material you used, and assign priority based on the task. Keep fetched source text and raw transcripts intact.

Choose a filename from the contents when writing each Dream. Use `yyyy-mm-dd-file-name.md` with the writing date and lowercase words separated by hyphens, such as `2026-12-02-compare-retrieval-rules.md`. Keep each published filename stable.

In the body, use `[[2026-12-02-compare-retrieval-rules]]` when displaying the filename. Use `[comparison plan](2026-12-02-compare-retrieval-rules.md)` when linking descriptive text to the file. In frontmatter, use the plain filename with its `.md` extension.

Publish each Dream as a new Markdown file with YAML frontmatter. Use your current identity for `author` and the writing time for `created_at`. For task records, use the same task entry filename in `task` across sessions.

To revise a Dream, write a new file with `supersedes` listing the previous filename. To hand off unfinished work, write an active `plan` for the next action, then write a handoff with the same `task` and the plan's filename in `next_step_pointer`. To close the continuation, write an archived revision of the handoff and carry forward its `next_step_pointer`.
