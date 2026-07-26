"""Handler for /discover command.

Read-only observation of the current FreeCAD session and active document:
active workbench, current selection (with sub-elements), edit mode, active
Body/Tip, document metadata, and the full object tree.

Runs INSIDE FreeCAD. The execute(args) contract matches the other skill
handlers in this extension:
  {"output": str}        -> shown to the user
  {"error": str}         -> shown as an error
  {"inject_prompt": str} -> fed back to the LLM as context

`args` may optionally name a document label/name to target; empty = active.

Self-contained by design: this handler duplicates the small inspection helpers
rather than importing shared code, so the skill stays portable.
"""


def _gui_context(doc):
    """GUI/session context lines. Degrades gracefully when headless."""
    lines = ["=== Session context ==="]
    try:
        import FreeCADGui as Gui
    except ImportError:
        lines.append("(no GUI — running headless)")
        return lines

    try:
        wb = Gui.activeWorkbench()
        lines.append(f"Active workbench : {type(wb).__name__}")
    except Exception as e:  # noqa: BLE001
        lines.append(f"Active workbench : unavailable ({e})")

    try:
        gdoc = Gui.ActiveDocument
        edited = gdoc.getInEdit() if gdoc is not None else None
        lines.append(f"In edit          : "
                     f"{edited.Object.Label if edited else 'none'}")
    except Exception as e:  # noqa: BLE001
        lines.append(f"In edit          : unavailable ({e})")

    try:
        view = getattr(Gui.ActiveDocument, "ActiveView", None)
        act = view.getActiveObject("pdbody") if view else None
        if act is not None:
            tip = getattr(act, "Tip", None)
            lines.append(f"Active body      : {act.Label}  "
                         f"(Tip: {tip.Label if tip else '-'})")
        else:
            lines.append("Active body      : none")
    except Exception as e:  # noqa: BLE001
        lines.append(f"Active body      : unavailable ({e})")

    try:
        sel = Gui.Selection.getCompleteSelection()
        if not sel:
            lines.append("Selection        : (nothing selected)")
        else:
            lines.append(f"Selection        : {len(sel)} item(s)")
            for s in sel:
                obj = getattr(s, "Object", None)
                subs = getattr(s, "SubElementNames", None)
                name = f"{obj.Name} ({obj.Label})" if obj else "?"
                lines.append(f"    - {name}"
                             + (f" sub={list(subs)}" if subs else ""))
    except Exception as e:  # noqa: BLE001
        lines.append(f"Selection        : unavailable ({e})")

    return lines


def _observe(doc):
    lines = ["=== Document ==="]
    lines.append(f"Name/Label : {doc.Name} / {doc.Label}")
    lines.append(f"FileName   : {getattr(doc, 'FileName', '') or '(unsaved)'}")
    lines.append(f"Objects    : {len(doc.Objects)}")
    lines.append("")

    lines.extend(_gui_context(doc))
    lines.append("")

    lines.append("=== Object tree (order) ===")
    for o in doc.Objects:
        lines.append(f"{o.Name:16} | {o.Label:20} | {type(o).__name__}")
    return lines


def _resolve_doc(App, target):
    if target:
        for d in App.listDocuments().values():
            if d.Label == target or d.Name == target:
                return d, None
        return None, f"No open document named '{target}'."
    if App.ActiveDocument is None:
        return None, "No active document."
    return App.ActiveDocument, None


def execute(args: str) -> dict:
    try:
        import FreeCAD as App
    except ImportError as e:
        return {"error": f"FreeCAD not available: {e}"}

    doc, err = _resolve_doc(App, args.strip() if args else "")
    if err:
        return {"error": err}

    report = "\n".join(_observe(doc))
    inject = (
        f"Discovered the current FreeCAD session for document '{doc.Label}'. "
        "Use the workbench, selection (with sub-elements), edit state, and "
        "object tree below to resolve any references like 'this' or 'the "
        "selected face' before acting. Note Name vs Label when addressing "
        "objects.\n\n" + report
    )
    return {"output": report, "inject_prompt": inject}
