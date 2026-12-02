# /// script
# requires-python = ">=3.10"
# dependencies = ["PyYAML>=6,<7"]
# ///

import argparse
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
import re
import sys
import tempfile
from uuid import UUID, uuid4

import yaml


TAGS = frozenset(
    "source evidence conclusion inference design plan spec conversation context".split()
)
STATUSES = ("active", "crystallized", "archived")
REQUIRED = frozenset("schema_version id author created_at tags priority status".split())
LINK_LISTS = ("supersedes", "reply_to", "derived_from")
LIST_FIELDS = ("tags", "topics", "mentions", "sources", *LINK_LISTS)
FIELDS = REQUIRED.union(LIST_FIELDS, ("task_id", "next_step_pointer"))
TASK_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,127}")
TIMESTAMP = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})",
    re.ASCII,
)
FRONTMATTER = re.compile(r"\A---\r?\n(.*?)^---(?:\r?\n|\Z)", re.S | re.M)
HEADING = re.compile(r"^ {0,3}# +(.+)")


class DreamError(ValueError):
    pass


class UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        self.flatten_mapping(node)
        return unique_mapping(
            (self.construct_object(key, deep=deep), self.construct_object(value, deep=deep))
            for key, value in node.value
        )


def unique_mapping(pairs):
    result = {}
    for key, value in pairs:
        if not isinstance(key, str):
            raise DreamError("Metadata keys must be strings")
        if key in result:
            raise DreamError(f"Duplicate metadata field: {key}")
        result[key] = value
    return result


def clean_string(value):
    return (
        isinstance(value, str)
        and bool(value)
        and value == value.strip()
        and not any(ord(char) < 32 or ord(char) == 127 for char in value)
    )


def is_id(value):
    if not isinstance(value, str):
        return False
    try:
        return str(UUID(value)) == value
    except ValueError:
        return False


def validate_identity(identity):
    if not clean_string(identity):
        raise DreamError("Agent identities must be nonempty single-line strings")
    if identity.startswith("session:") and not is_id(identity[len("session:"):]):
        raise DreamError("A session identity must use session:<UUID>")


def validate_metadata(metadata):
    if not isinstance(metadata, dict):
        raise DreamError("Frontmatter must be a mapping")
    missing = REQUIRED - metadata.keys()
    extra = metadata.keys() - FIELDS
    if missing:
        raise DreamError(f"Missing fields: {', '.join(sorted(missing))}")
    if extra:
        raise DreamError(f"Unknown fields: {', '.join(sorted(extra))}")
    version = metadata["schema_version"]
    if type(version) is not int or version != 1:
        raise DreamError("schema_version must be the integer 1")
    if not is_id(metadata["id"]):
        raise DreamError("id must be a lowercase canonical UUID")
    validate_identity(metadata["author"])
    timestamp = metadata["created_at"]
    if not isinstance(timestamp, str) or not TIMESTAMP.fullmatch(timestamp):
        raise DreamError("created_at must be a quoted RFC 3339 timestamp with offset")
    try:
        datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone(timezone.utc)
    except (ValueError, OverflowError) as error:
        raise DreamError(f"Invalid created_at: {timestamp}") from error

    for field in LIST_FIELDS:
        if field in metadata:
            values = metadata[field]
            if not isinstance(values, list) or not all(map(clean_string, values)):
                raise DreamError(f"{field} must be a list of nonempty single-line strings")
            if len(set(values)) != len(values):
                raise DreamError(f"{field} must contain distinct values")
    if not metadata["tags"] or not set(metadata["tags"]) <= TAGS:
        raise DreamError(f"tags must use one or more of: {', '.join(sorted(TAGS))}")
    priority = metadata["priority"]
    if type(priority) is not int or not 0 <= priority <= 7:
        raise DreamError("priority must be an integer from 0 to 7")
    if metadata["status"] not in STATUSES:
        raise DreamError(f"status must be one of: {', '.join(STATUSES)}")
    for identity in metadata.get("mentions", []):
        validate_identity(identity)
    if "task_id" in metadata:
        task = metadata["task_id"]
        if not isinstance(task, str) or not TASK_ID.fullmatch(task):
            raise DreamError("task_id must use lowercase ASCII letters, digits, ., _, or -")
    for field in LINK_LISTS:
        if not all(map(is_id, metadata.get(field, []))):
            raise DreamError(f"{field} must contain Dream UUIDs")
    if "next_step_pointer" in metadata:
        if not is_id(metadata["next_step_pointer"]):
            raise DreamError("next_step_pointer must be a Dream UUID")
        if "task_id" not in metadata:
            raise DreamError("next_step_pointer requires task_id")


@dataclass
class Dream:
    metadata: dict
    body: str

    @property
    def id(self):
        return self.metadata["id"]

    @property
    def task(self):
        return self.metadata.get("task_id")

    @property
    def active(self):
        return self.metadata["status"] == "active"

    @property
    def chronological_key(self):
        timestamp = self.metadata["created_at"].replace("Z", "+00:00")
        return datetime.fromisoformat(timestamp), self.id

    def summary(self):
        first_line = self.body.lstrip().partition("\n")[0].strip()
        heading = HEADING.fullmatch(first_line)
        title = heading[1].strip() if heading else first_line
        return {**self.metadata, "title": title[:160]}


def read_dream(path):
    if path.is_symlink():
        raise DreamError(f"{path.name}: expected a regular Dream file")
    content = path.read_bytes().decode("utf-8")
    match = FRONTMATTER.match(content)
    if match is None:
        raise DreamError(f"{path.name}: missing YAML frontmatter")
    try:
        metadata = yaml.load(match[1], Loader=UniqueKeyLoader)
        validate_metadata(metadata)
        if path.stem != metadata["id"]:
            raise DreamError("Filename must match id")
    except (DreamError, yaml.YAMLError) as error:
        raise DreamError(f"{path.name}: {error}") from error
    return Dream(metadata, content[match.end():])


def validate_links(dream, dreams):
    for field in (*LINK_LISTS, "next_step_pointer"):
        ids = dream.metadata.get(field, [])
        if field == "next_step_pointer" and ids:
            ids = [ids]
        for target in ids:
            if target == dream.id or target not in dreams:
                raise DreamError(f"{dream.id}: {field} must link to another published Dream: {target}")
            if field in ("supersedes", "next_step_pointer") and dreams[target].task != dream.task:
                raise DreamError(f"{dream.id}: {field} must keep the same task_id: {target}")


def reject_revision_cycles(dreams, successors):
    incoming = {dream.id: len(dream.metadata.get("supersedes", [])) for dream in dreams.values()}
    ready = [dream_id for dream_id, count in incoming.items() if count == 0]
    visited = 0
    while ready:
        dream_id = ready.pop()
        visited += 1
        for successor in successors.get(dream_id, ()):
            incoming[successor] -= 1
            if incoming[successor] == 0:
                ready.append(successor)
    if visited != len(dreams):
        raise DreamError("supersedes contains a revision cycle")


class Store:
    def __init__(self, directory):
        self.directory = directory
        self.dreams = {}
        self.successors = defaultdict(list)
        for path in sorted(directory.glob("*.md")):
            dream = read_dream(path)
            self.dreams[dream.id] = dream
        for dream in self.dreams.values():
            validate_links(dream, self.dreams)
            for previous in dream.metadata.get("supersedes", []):
                self.successors[previous].append(dream.id)
        reject_revision_cycles(self.dreams, self.successors)
        self.current = [
            dream for dream in self.dreams.values() if dream.id not in self.successors
        ]

    def get(self, dream_id):
        if dream_id not in self.dreams:
            raise DreamError(f"Unknown Dream ID: {dream_id}")
        return self.dreams[dream_id]

    def current_versions(self, dream_id):
        pending = [dream_id]
        visited = set()
        while pending:
            candidate = pending.pop()
            if candidate in visited:
                continue
            visited.add(candidate)
            if candidate in self.successors:
                pending.extend(self.successors[candidate])
            else:
                yield self.get(candidate)

    def continuation(self, handoff):
        if not handoff.active:
            return []
        pointer = handoff.metadata.get("next_step_pointer")
        if pointer:
            return [dream for dream in self.current_versions(pointer) if dream.active]
        return [handoff]

    def checkpoint(self, agent, task, start):
        validate_identity(agent)
        active = sorted(
            (dream for dream in self.current if dream.active),
            key=lambda dream: (dream.metadata["priority"], dream.chronological_key),
        )
        handoffs = defaultdict(list)
        for dream in self.current:
            if "next_step_pointer" in dream.metadata:
                handoffs[dream.task].append(dream)
        candidates = {}
        for task_id, records in sorted(handoffs.items()):
            handoff = max(records, key=lambda dream: dream.chronological_key)
            targets = self.continuation(handoff)
            if targets:
                candidates[task_id] = (handoff, targets)

        if start:
            self.get(start)
            selected = [
                target for version in self.current_versions(start)
                for target in self.continuation(version)
            ]
        elif task and task in candidates:
            selected = candidates[task][1]
        elif task and task not in handoffs:
            selected = [dream for dream in active if dream.task == task]
        else:
            selected = []

        continuation_ids = {dream.id for dream in selected}
        queue = []
        for dream in active:
            reasons = []
            if agent in dream.metadata.get("mentions", []):
                reasons.append("mention")
            if dream.id in continuation_ids:
                reasons.append("continuation")
            if reasons:
                queue.append((dream, reasons))
        queue.sort(key=lambda entry: (
            entry[0].metadata["priority"], "mention" not in entry[1],
            entry[0].chronological_key,
        ))
        return {
            "queue": [{**dream.summary(), "reasons": reasons} for dream, reasons in queue],
            "handoffs": [
                {
                    "task_id": task_id,
                    "handoff": handoff.summary(),
                    "targets": [target.summary() for target in sorted(
                        targets, key=lambda dream: dream.chronological_key
                    )],
                }
                for task_id, (handoff, targets) in candidates.items()
            ],
            "active": [dream.summary() for dream in active],
        }

    def query(self, args):
        matches = []
        records = self.dreams.values() if args.history else self.current
        for dream in records:
            metadata = dream.metadata
            if args.task and dream.task != args.task:
                continue
            if args.topic and args.topic not in metadata.get("topics", []):
                continue
            if args.tag and args.tag not in metadata["tags"]:
                continue
            if args.status and args.status != metadata["status"]:
                continue
            matches.append(dream)
        if args.sample:
            matches = random.sample(matches, min(3, len(matches)))
        matches.sort(key=lambda dream: (dream.metadata["priority"], dream.chronological_key))
        return [dream.summary() for dream in matches]

    def append(self, author, metadata_path, body_path):
        fields = json.loads(metadata_path.read_text(encoding="utf-8-sig"),
                            object_pairs_hook=unique_mapping)
        if not isinstance(fields, dict):
            raise DreamError("Append metadata must be a JSON object")
        generated = {"schema_version", "id", "created_at", "author"}
        if generated & fields.keys():
            raise DreamError(f"Append metadata cannot set: {', '.join(sorted(generated))}")
        metadata = {
            "schema_version": 1,
            "id": str(uuid4()),
            "author": author,
            "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            **fields,
        }
        validate_metadata(metadata)
        body = body_path.read_bytes().decode("utf-8")
        if not {"source", "conversation"}.intersection(metadata["tags"]):
            body = body.replace("\r\n", "\n").replace("\r", "\n")
        dream = Dream(metadata, body)
        validate_links(dream, self.dreams)
        frontmatter = yaml.safe_dump(dream.metadata, sort_keys=False, allow_unicode=True)
        publish(self.directory / f"{dream.id}.md", f"---\n{frontmatter}---\n{dream.body}")
        return dream.metadata


def publish(path, content):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as output:
            temporary = Path(output.name)
            output.write(content.encode("utf-8"))
            output.flush()
            os.fsync(output.fileno())
        if path.exists() or path.is_symlink():
            raise DreamError(f"Dream already exists: {path.name}")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def parser():
    root = argparse.ArgumentParser(description="Read and update the project's Dreamwire memory.")
    root.add_argument("--project-root", type=Path, help="Absolute session project root.")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("session-id", help="Generate an anonymous identity for this session.")
    commands.add_parser("init", help="Create the project's dream directory.")
    commands.add_parser("validate", help="Validate all published Dreams and their links.")

    append = commands.add_parser("append", help="Publish a new Dream.")
    append.add_argument("--author", required=True)
    append.add_argument("--metadata", required=True, type=Path)
    append.add_argument("--body", required=True, type=Path)

    read = commands.add_parser("read", help="Read an exact Dream version.")
    read.add_argument("id")

    checkpoint = commands.add_parser("checkpoint", help="List active Dreams and build a wake queue.")
    checkpoint.add_argument("--agent", required=True)
    start = checkpoint.add_mutually_exclusive_group()
    start.add_argument("--task")
    start.add_argument("--from", dest="start")

    query = commands.add_parser("query", help="Find Dreams by metadata.")
    query.add_argument("--task")
    query.add_argument("--topic")
    query.add_argument("--tag", choices=sorted(TAGS))
    query.add_argument("--status", choices=STATUSES)
    query.add_argument("--history", action="store_true")
    query.add_argument("--sample", action="store_true", help="Sample up to three matches.")
    return root


def dispatch(args):
    if args.command == "session-id":
        return {"identity": f"session:{uuid4()}"}
    root = args.project_root
    if root is None or not root.is_absolute() or not root.is_dir():
        raise DreamError("--project-root must name an existing absolute directory")
    directory = root.resolve() / "dream"
    if directory.resolve() != directory:
        raise DreamError("dream must be a directory within the project root")
    if args.command == "init":
        directory.mkdir(exist_ok=True)
        return {"directory": str(directory)}
    if not directory.is_dir():
        raise DreamError(f"Dream directory is missing: {directory}. Run init first.")
    store = Store(directory)
    if args.command == "append":
        return store.append(args.author, args.metadata, args.body)
    if args.command == "read":
        dream = store.get(args.id)
        return {"metadata": dream.metadata, "body": dream.body}
    if args.command == "checkpoint":
        return store.checkpoint(args.agent, args.task, args.start)
    if args.command == "query":
        return store.query(args)
    return {"valid": True, "count": len(store.dreams)}


def main():
    args = parser().parse_args()
    try:
        result = dispatch(args)
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(f"dreamwire: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
