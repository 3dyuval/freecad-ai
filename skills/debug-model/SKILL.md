---
name: debug-model
description: This skill should be used when a FreeCAD model is broken — a feature shows a "null shape" or "empty shape", a recompute fails, a Hole/Pocket reports "linked shape object is empty", a sketch lost the face it was attached to, or a "cyclic dependency" error appears. Runs a deterministic diagnostic and returns targeted fix guidance for the specific failure found.
version: 0.1.0
---

# Debug Model

Diagnose and repair broken FreeCAD models. Apply this skill for symptoms such as: a null or empty shape, a failed recompute, a Hole/Pocket reporting "linked shape object is empty", a sketch that lost its attachment face, or a cyclic dependency error.

## Golden rule: inspect before acting

Run the diagnostic first; do not hand-write inspection loops in `execute_code` as the opening move. The diagnostic reads state the model cannot otherwise see and avoids the recurring FreeCAD 1.x mistakes (Name vs Label, `Support` vs `AttachmentSupport`, `isValid` vs `isNull`).

## Run the diagnostic (preferred)

This skill ships `handler.py`, invoked as `/debug-model` (optionally `/debug-model <document-label>`). It recomputes the document, then reports session context (workbench, edit mode, selection), document metadata, every feature's shape state in tree order (flagging the FIRST null shape), and each sketch's attachment/external-geometry references.

Crucially, the handler's returned `inject_prompt` is **conditional**: when it finds a specific failure (a null shape, a broken attachment, or a Fusion that produced a Compound), it appends the targeted fix procedure for exactly that failure. When nothing is broken, it stays short and points at parameter-level causes instead. Follow the guidance it returns.

## Core principle

In PartDesign every feature builds on the previous one. A downstream error (for example a Hole saying "linked shape object is empty") is almost always caused by an UPSTREAM feature that produced no shape — the downstream feature is only the reporter. Fix the FIRST broken feature; the rest recovers on recompute.

## Additional resources

- **`handler.py`** — deterministic diagnostic run as `/debug-model`; reports session/document state and returns fix guidance tailored to the specific failure it detects.
