# Dream file schema

Dreamwire 1.0.0 stores one Markdown file per Dream in the project's `dream/` directory. Each file begins with a YAML mapping enclosed by lines containing `---`. Use UTF-8 and LF for the frontmatter and original Markdown written by the Agent. Preserve the captured text of imported sources and conversations, including its line endings. The body begins immediately after the closing delimiter. Use a heading at the beginning of authored bodies so the title appears in Checkpoint summaries.

Name each file `yyyy-mm-dd-file-name.md` using its writing date and a description of its contents. The date must be a valid calendar date. Use lowercase ASCII letters and digits in the description, with hyphens between words. Keep published filenames stable so references remain valid.

## Frontmatter

| Field | Type | Rule |
| --- | --- | --- |
| `schema_version` | Integer | Required. Use `1`. |
| `author` | String | Required. The Agent identity or session ID as a nonempty single-line string. |
| `created_at` | String | Required. A quoted RFC 3339 timestamp with an explicit UTC offset or `Z`. |
| `tags` | List of strings | Required. One or more distinct values from Tags. |
| `priority` | Integer | Required. Use `0` for highest priority and `7` for lowest. Assign a value based on task importance. |
| `status` | String | Required. Use `active` for current work, `crystallized` for settled material, or `archived` for closed material. |
| `task` | String | Required for a handoff and its target. The filename of the task entry. Use the original entry filename for records belonging to the same task. |
| `topics` | List of strings | Optional. Project-defined labels for retrieval. |
| `mentions` | List of strings | Optional. Exact, case-sensitive Agent identities or session IDs. |
| `next_step_pointer` | String | Optional. Filename of the continuation target for the same task. |
| `supersedes` | List of strings | Optional. Filenames of previously published versions replaced by this Dream. Carry forward the same `task` on revisions. |
| `reply_to` | List of strings | Optional. Filenames of Dreams this record replies to. |
| `derived_from` | List of strings | Optional. Filenames of Dreams used to produce this record. |
| `sources` | List of strings | Optional. Source URLs or project-relative paths. |

Use the field names above and distinct values within each list. Quote timestamps, identities, and other strings that YAML could interpret as numbers, booleans, or dates. Use exact filenames with the `.md` extension for Dream links in frontmatter. Each names a previously published file directly under this project's `dream/` directory. Publish the task entry before records that refer to it.

## Tags

| Tag | Use |
| --- | --- |
| `source` | Original material, including text retrieved from an external source. |
| `evidence` | Evidence relevant to a claim or decision, including evidence gathered through literature review. |
| `conclusion` | A conclusion directly extractable from one or more records or sources, regardless of their tags. |
| `inference` | A statement obtained through reasoning. Record its premises or link their source records. |
| `design` | A design created within the project by a person or an AI. |
| `plan` | A concrete course of action. |
| `spec` | A specification of requirements, interfaces, or behavior. |
| `conversation` | A raw human–AI conversation, such as a retrieved ChatGPT transcript. |
| `context` | Other background or miscellaneous material. |

Combine tags that describe the same body, such as `source` and `conversation` for an imported transcript. Use `derived_from` to connect a `conclusion`, `evidence`, or `inference` record to the exact Dream versions it uses.

## State and retrieval

Publish each change as a new Dream. A Dream is current when no published Dream supersedes it. Checkpoint lists current `active` Dreams. A task's latest current record carrying a pointer determines its implicit handoff. An implicit handoff is available when that record and at least one current version of its target are active. An archived revision of a handoff can retain its pointer as a record of what it closed.

An explicit request to resume from a Dream follows its current versions to their continuation targets. A current active task record without a pointer serves as the target itself. For pointer traversal, use the current active versions of each target. `reply_to` and `derived_from` retain the exact cited versions. Multiple current successors are distinct records and stay visible.

Sort the queue by priority, then put mentions ahead of continuations at the same priority. Break remaining ties by timestamp from earliest to latest, then by filename. A Dream that is both a mention and a continuation appears once with both reasons.

## Full file example

The filename is `2026-12-02-compare-retrieval-rules.md`. Its task entry is already published.

```markdown
---
schema_version: 1
author: "research"
created_at: "2026-12-02T09:30:00Z"
tags: [plan]
priority: 1
status: active
task: "2026-12-02-retrieval-task.md"
topics: [retrieval]
mentions: ["implementation"]
---

# Compare retrieval rules

Run the same task against the two retrieval rules. Record which
fragments each one selects and cite those fragments in the result.
```

## Append input

Pass the new filename to `--filename`, a UTF-8 JSON object with the Dream fields to `--metadata`, a UTF-8 text file with the body to `--body`, and the author to `--author`. The helper supplies `schema_version` and `created_at`, then returns the filename and published frontmatter as JSON. To hand off the example plan, use its filename as the pointer in a second record.
