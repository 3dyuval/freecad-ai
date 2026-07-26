---
name: discover
description: This skill should be used when the user asks "what's in my model", "what's selected", "which workbench am I in", "what am I editing", "describe the document", or when context about the current FreeCAD session is needed before acting. Reports the active workbench, current selection (with sub-elements), edit mode, active Body/Tip, and the document object tree — deterministically, without guessing.
version: 0.1.0
---

# Discover

Observe the current FreeCAD session and document state, read-only. Use this before modeling or answering questions that depend on what the user currently sees — the active workbench, what is selected, whether a sketch is open in edit mode, and the structure of the active document.

## When to use

- The user refers to "this", "the selected face", "the current sketch", or "here" — resolve what that actually is before acting.
- Before proposing edits, to confirm the active Body, its Tip, and the feature tree.
- The user asks what workbench they are in, what is selected, or for a summary of the document.

## Run the diagnostic (preferred)

This skill ships `handler.py`, invoked as `/discover` (optionally `/discover <document-label>`). Prefer running it over hand-writing inspection code — it is deterministic and reads GUI state the model cannot otherwise see. It reports:

- **Session context** — active workbench, object currently in edit (e.g. an open sketch), active PartDesign Body and its Tip.
- **Selection** — each selected object with its `SubElementNames` (which edge/face/constraint is picked).
- **Document** — Name/Label, FileName, object count.
- **Object tree** — every object in tree order with type, Name, and Label.

The handler returns a readable report and an `inject_prompt` summarizing the session so the next action can use it.

## Note on Name vs Label

The report shows both the internal Name and the visible Label because they differ and matter: `doc.getObject(...)` looks up the Name, while `doc.getObjectsByLabel(...)` looks up the Label. A body may have Name `Body` but Label `MountBody`. Always act on the correct identifier.

## Additional resources

- **`handler.py`** — deterministic, read-only session/document observer run as `/discover`.
