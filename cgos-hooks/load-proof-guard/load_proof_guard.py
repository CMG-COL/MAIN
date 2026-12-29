#!/usr/bin/env python3
"""CGOS load-proof guard for the Claude Code Stop hook (Global Instructions P1.1 and 9.2).

Status: v0.2 CANDIDATE, not installed. Install only after Chris approves (GI 9.1).

The loading-proof line of an answer can report A1, A2 or A3 as a problem for two reasons:
- not_read: the page never reached the chat. The hook blocks the stop once and names the files to read.
- marker_missing: the page is in the chat, only its load_marker is not visible (an @import drops the
  YAML header). The hook does not block. It tells the user once per session.
The wording of the line does not decide this. Evidence of loading does: see loaded_pages().

No loop: never blocks when stop_hook_active is set, blocks at most MAX_BLOCKS times per session and
page, and never blocks for a file that does not exist or when the block cannot be logged.
Any unexpected error lets the answer end normally.
"""
import datetime
import json
import os
import re
import sys

PAGES = {
    "A1": ("About Me", "ABOUT-ME.md"),
    "A2": ("Brand Voice", "BRAND-VOICE.md"),
    "A3": ("Working with me", "WORKING-WITH-ME.md"),
}
MAX_BLOCKS = 2
PROOF_LINE = re.compile(r"\bGI-\d")
PROBLEM = re.compile(
    r"nicht\s+(?:gelesen|geladen|gefunden|enthalten|sichtbar|vorhanden)|ungelesen|fehl(?:t|en)\b"
    r"|kein(?:en)?\s+`?(?:load[_ ])?marker|not\s+(?:read|loaded|found|visible)|unread|missing"
    r"|no\s+`?(?:load[_ ])?marker", re.I)


def home():
    return os.path.expanduser(os.environ.get("CGOS_HOME", "~/.cgos"))


def page_path(key):
    return os.path.join(home(), "instructions", PAGES[key][1])


def log_path(name):
    return os.path.join(home(), "logs", name + ".jsonl")


def read_jsonl(path):
    """Yield the JSON objects of a file. A missing file or a broken line yields nothing."""
    try:
        with open(os.path.expanduser(path), encoding="utf-8", errors="replace") as f:
            for raw in f:
                try:
                    entry = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(entry, dict):
                    yield entry
    except OSError:
        return


def blocks_of(entry):
    """Return the content blocks of a transcript entry as a list of dicts."""
    message = entry.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    return [b for b in content or [] if isinstance(b, dict)]


def last_answer(transcript):
    """Fallback for Claude Code versions without last_assistant_message."""
    text = ""
    for entry in transcript:
        if entry.get("type") == "assistant" and not entry.get("isSidechain"):
            part = "\n".join(b.get("text") or "" for b in blocks_of(entry) if b.get("type") == "text")
            text = part if part.strip() else text
    return text


def proof_line(text):
    """Return the loading-proof line: a GI line among the last 3 lines, else the last line."""
    lines = [s for s in (raw.strip().strip("`*_> ") for raw in (text or "").splitlines()) if s]
    for line in reversed(lines[-3:]):
        if PROOF_LINE.search(line):
            return line
    return lines[-1] if lines else ""


def reported_pages(line):
    """Return the keys that the line reports as a problem, whatever the wording."""
    found = set()
    for segment in re.split(r"[·|]", line):
        if PROBLEM.search(segment):
            for key, (name, _) in PAGES.items():
                if re.search(r"\b" + key + r"\b|\b" + re.escape(name) + r"\b", segment, re.I):
                    found.add(key)
    return sorted(found)


def squash(text):
    return re.sub(r"\s+", " ", text)


def page_signature(key):
    """Return the title line and the last line of a page, or None if the page cannot be read."""
    try:
        with open(page_path(key), encoding="utf-8") as f:
            lines = [squash(s).strip() for s in f if s.strip()]
    except (OSError, UnicodeDecodeError):
        return None
    title = next((s for s in lines if s.startswith("# ")), None)
    return (title, lines[-1]) if title else None


def loaded_pages(keys, session_id, transcript):
    """Return the keys for which there is evidence that the full page reached this chat.

    Evidence 1: the InstructionsLoaded log of this session (written by log_event.py) names the file.
    Evidence 2: a tool result in the main chat holds the title and the last line of the page.
    Tool results before the last compaction do not count; they are no longer in the context.
    """
    loaded = set()
    wanted = {os.path.realpath(page_path(k)): k for k in keys}
    for entry in read_jsonl(log_path("instructions_loaded")):
        event = entry.get("event")
        if session_id and isinstance(event, dict) and event.get("session_id") == session_id:
            loaded.add(wanted.get(os.path.realpath(str(event.get("file_path")))))
    signatures = {k: s for k, s in ((k, page_signature(k)) for k in keys) if s}
    read = set()
    for entry in transcript:
        if entry.get("subtype") == "compact_boundary":
            read.clear()
        if entry.get("type") != "user" or entry.get("isSidechain"):
            continue
        for block in blocks_of(entry):
            if block.get("type") != "tool_result" or block.get("is_error"):
                continue
            content = block.get("content")
            if isinstance(content, list):
                content = "\n".join(c.get("text") or "" for c in content if isinstance(c, dict))
            text = squash(content or "")
            read.update(k for k, (title, end) in signatures.items() if title in text and end in text)
    return (loaded | read) - {None}


def write_log(session_id, decision, pages):
    """Append one decision. Return False if the log cannot be written."""
    entry = {"time": datetime.datetime.now().isoformat(timespec="seconds"),
             "session_id": session_id, "decision": decision, "pages": pages}
    try:
        os.makedirs(os.path.dirname(log_path("load_proof")), exist_ok=True)
        with open(log_path("load_proof"), "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        return True
    except OSError:
        return False


def block_reason(keys):
    files = "\n".join("- %s %s: %s" % (k, PAGES[k][0], page_path(k)) for k in keys)
    return (
        "CGOS load proof (GI P1.1, 9.2): there is no evidence that " + ", ".join(keys)
        + " reached this chat. Read these files now, in full, with the Read tool:\n" + files
        + "\nApply them to your last answer. Do not repeat the answer. If a file changes it, send only "
        "the correction. End with the corrected loading-proof line and use the load_marker values from "
        "the YAML headers. If a file cannot be read, name it and the error in the line."
    )


def decide(event):
    """Return the hook output as a dict, or None to let the answer end without a message."""
    session_id = event.get("session_id")
    transcript = list(read_jsonl(event.get("transcript_path") or ""))
    text = event.get("last_assistant_message")
    keys = reported_pages(proof_line(last_answer(transcript) if text is None else text))
    if not keys:
        return None

    loaded = loaded_pages(keys, session_id, transcript)
    history = [e for e in read_jsonl(log_path("load_proof")) if e.get("session_id") == session_id]
    count = {k: sum(e.get("decision") == "block" and k in e.get("pages", []) for e in history) for k in keys}
    messages, to_block = [], []

    marker = [k for k in keys if k in loaded]
    if marker:
        told = any(e.get("decision") == "marker_missing" for e in history)
        logged = write_log(session_id, "marker_missing", marker)
        if logged and not told:
            messages.append("%s geladen, nur der load_marker ist im Chat nicht sichtbar. "
                            "Erneutes Lesen ist nicht nötig." % ", ".join(marker))

    unread = [k for k in keys if k not in loaded]
    absent = [k for k in unread if not os.path.isfile(page_path(k))]
    unread = [k for k in unread if k not in absent]
    if absent:
        write_log(session_id, "file_absent", absent)
        messages.append("%s nicht gelesen, Datei fehlt in %s." % (
            ", ".join(absent), os.path.join(home(), "instructions")))
    if unread and event.get("stop_hook_active"):
        write_log(session_id, "unresolved", unread)
        messages.append("%s trotz Aufforderung nicht gelesen." % ", ".join(unread))
    else:
        to_block = [k for k in unread if count[k] < MAX_BLOCKS]
        capped = [k for k in unread if k not in to_block]
        if capped:
            write_log(session_id, "block_limit", capped)
            messages.append("%s nicht gelesen, Grenze von %d Aufforderungen je Chat erreicht." % (
                ", ".join(capped), MAX_BLOCKS))
        if to_block and not write_log(session_id, "block", to_block):
            messages.append("%s nicht gelesen, Log nicht schreibbar, daher keine Aufforderung." %
                            ", ".join(to_block))
            to_block = []

    output = {}
    if to_block:
        output.update(decision="block", reason=block_reason(to_block))
    if messages:
        output["systemMessage"] = "Ladenachweis: " + " ".join(messages)
    return output or None


def main():
    try:
        output = decide(json.load(sys.stdin))
    except Exception as error:  # a guard must never break the chat
        print("load_proof_guard: %s: %s" % (type(error).__name__, error), file=sys.stderr)
        return
    if output:
        print(json.dumps(output))


if __name__ == "__main__":
    main()
