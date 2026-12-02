# /// script
# requires-python = ">=3.10"
# dependencies = ["PyYAML>=6,<7"]
# ///

import argparse
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import tempfile

import yaml


TAGS = frozenset(
    "source evidence conclusion inference design plan spec conversation context".split()
)
STATUSES = ("active", "crystallized", "archived")
REQUIRED = frozenset("schema_version author created_at tags priority status".split())
LINK_LISTS = ("supersedes", "reply_to", "derived_from")
LIST_FIELDS = ("tags", "topics", "mentions", "sources", *LINK_LISTS)
FILE_LINKS = ("task", "next_step_pointer")
FIELDS = REQUIRED.union(LIST_FIELDS, FILE_LINKS)
FILENAME = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})-[a-z0-9]+(?:-[a-z0-9]+)*\.md")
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


def is_filename(value):
    match = FILENAME.fullmatch(value) if isinstance(value, str) else None
    if not match:
        return False
    try:
        date.fromisoformat(match[1])
    except ValueError:
        return False
    return True


def validate_identity(identity):
    if not clean_string(identity):
        raise DreamError("Agent identities and session IDs must be nonempty single-line strings")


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
    for field in LINK_LISTS:
        if not all(map(is_filename, metadata.get(field, []))):
            raise DreamError(f"{field} must contain filenames in yyyy-mm-dd-file-name.md format")
    for field in FILE_LINKS:
        if field in metadata and not is_filename(metadata[field]):
            raise DreamError(f"{field} must use yyyy-mm-dd-file-name.md format")
    if "next_step_pointer" in metadata and "task" not in metadata:
        raise DreamError("next_step_pointer requires task")


@dataclass
class Dream:
    filename: str
    metadata: dict
    body: str

    @property
    def task(self):
        return self.metadata.get("task")

    @property
    def active(self):
        return self.metadata["status"] == "active"

    @property
    def chronological_key(self):
        timestamp = self.metadata["created_at"].replace("Z", "+00:00")
        return datetime.fromisoformat(timestamp), self.filename

    def record(self):
        return {"filename": self.filename, **self.metadata}

    def summary(self):
        first_line = self.body.lstrip().partition("\n")[0].strip()
        heading = HEADING.fullmatch(first_line)
        title = heading[1].strip() if heading else first_line
        return {**self.record(), "title": title[:160]}


def read_dream(path):
    if not is_filename(path.name) or path.is_symlink() or not path.is_file():
        raise DreamError(f"{path.name}: expected a regular .md file with a valid filename")
    content = path.read_bytes().decode("utf-8")
    match = FRONTMATTER.match(content)
    if match is None:
        raise DreamError(f"{path.name}: missing YAML frontmatter")
    try:
        metadata = yaml.load(match[1], Loader=UniqueKeyLoader)
        validate_metadata(metadata)
    except (DreamError, yaml.YAMLError) as error:
        raise DreamError(f"{path.name}: {error}") from error
    return Dream(path.name, metadata, content[match.end():])


def validate_links(dream, dreams):
    for field in (*LINK_LISTS, *FILE_LINKS):
        targets = dream.metadata.get(field, [])
        if field in FILE_LINKS and targets:
            targets = [targets]
        for target in targets:
            if target == dream.filename or target not in dreams:
                raise DreamError(
                    f"{dream.filename}: {field} must link to another published Dream: {target}"
                )
            if field in ("supersedes", "next_step_pointer") and dreams[target].task != dream.task:
                raise DreamError(f"{dream.filename}: {field} must keep the same task: {target}")


def reject_revision_cycles(dreams, successors):
    incoming = {
        dream.filename: len(dream.metadata.get("supersedes", [])) for dream in dreams.values()
    }
    ready = [filename for filename, count in incoming.items() if count == 0]
    visited = 0
    while ready:
        filename = ready.pop()
        visited += 1
        for successor in successors.get(filename, ()):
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
            self.dreams[dream.filename] = dream
        for dream in self.dreams.values():
            validate_links(dream, self.dreams)
            for previous in dream.metadata.get("supersedes", []):
                self.successors[previous].append(dream.filename)
        reject_revision_cycles(self.dreams, self.successors)
        self.current = [
            dream for dream in self.dreams.values() if dream.filename not in self.successors
        ]

    def get(self, filename):
        if filename not in self.dreams:
            raise DreamError(f"Unknown Dream file: {filename}")
        return self.dreams[filename]

    def current_versions(self, filename):
        pending = [filename]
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
        if task:
            self.get(task)
        active = sorted(
            (dream for dream in self.current if dream.active),
            key=lambda dream: (dream.metadata["priority"], dream.chronological_key),
        )
        handoffs = defaultdict(list)
        for dream in self.current:
            if "next_step_pointer" in dream.metadata:
                handoffs[dream.task].append(dream)
        candidates = {}
        for task_file, records in sorted(handoffs.items()):
            handoff = max(records, key=lambda dream: dream.chronological_key)
            targets = self.continuation(handoff)
            if targets:
                candidates[task_file] = (handoff, targets)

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

        continuations = {dream.filename for dream in selected}
        queue = []
        for dream in active:
            reasons = []
            if agent in dream.metadata.get("mentions", []):
                reasons.append("mention")
            if dream.filename in continuations:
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
                    "task": task_file,
                    "handoff": handoff.summary(),
                    "targets": [target.summary() for target in sorted(
                        targets, key=lambda dream: dream.chronological_key
                    )],
                }
                for task_file, (handoff, targets) in candidates.items()
            ],
            "active": [dream.summary() for dream in active],
        }

    def append(self, filename, author, metadata_path, body_path):
        if not is_filename(filename):
            raise DreamError("--filename must use yyyy-mm-dd-file-name.md format")
        fields = json.loads(metadata_path.read_text(encoding="utf-8-sig"),
                            object_pairs_hook=unique_mapping)
        if not isinstance(fields, dict):
            raise DreamError("Append metadata must be a JSON object")
        generated = {"schema_version", "created_at", "author"}
        if generated & fields.keys():
            raise DreamError(f"Append metadata cannot set: {', '.join(sorted(generated))}")
        metadata = {
            "schema_version": 1,
            "author": author,
            "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            **fields,
        }
        validate_metadata(metadata)
        body = body_path.read_bytes().decode("utf-8")
        if not {"source", "conversation"}.intersection(metadata["tags"]):
            body = body.replace("\r\n", "\n").replace("\r", "\n")
        dream = Dream(filename, metadata, body)
        validate_links(dream, self.dreams)
        frontmatter = yaml.safe_dump(dream.metadata, sort_keys=False, allow_unicode=True)
        publish(self.directory / filename, f"---\n{frontmatter}---\n{dream.body}")
        return dream.record()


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
    commands.add_parser("validate", help="Validate all published Dreams and their links.")

    append = commands.add_parser("append", help="Publish a new Dream.")
    append.add_argument("--filename", required=True, help="New yyyy-mm-dd-file-name.md filename.")
    append.add_argument("--author", required=True)
    append.add_argument("--metadata", required=True, type=Path)
    append.add_argument("--body", required=True, type=Path)

    checkpoint = commands.add_parser("checkpoint", help="List active Dreams and build a wake queue.")
    checkpoint.add_argument("--agent", required=True)
    start = checkpoint.add_mutually_exclusive_group()
    start.add_argument("--task", metavar="TASK_FILE", help="Task entry filename.")
    start.add_argument("--from", dest="start", metavar="DREAM_FILE", help="Dream filename.")

    return root


def dispatch(args):
    root = args.project_root
    if root is None or not root.is_absolute() or not root.is_dir():
        raise DreamError("--project-root must name an existing absolute directory")
    directory = root.resolve() / "dream"
    if directory.resolve() != directory:
        raise DreamError("dream must be a directory within the project root")
    if not directory.is_dir():
        raise DreamError(f"Expected a Dream directory at {directory}")
    store = Store(directory)
    if args.command == "append":
        return store.append(args.filename, args.author, args.metadata, args.body)
    if args.command == "checkpoint":
        return store.checkpoint(args.agent, args.task, args.start)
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
