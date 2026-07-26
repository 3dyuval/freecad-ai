"""Handler for /debug-model command.

Runs a deterministic diagnostic over the active FreeCAD document, then returns
fix guidance TAILORED to the specific failure detected (progressive disclosure:
deep FreeCAD-1.x guidance is injected only when a matching problem is found).

Runs INSIDE FreeCAD. The execute(args) contract matches the other skill
handlers in this extension:
  {"output": str}        -> shown to the user
  {"error": str}         -> shown as an error
  {"inject_prompt": str} -> fed back to the LLM as context

`args` may optionally name a document label/name to target; empty = active.

Self-contained by design: duplicates the small inspection helpers rather than
importing shared code, so the skill stays portable.
"""

# --- Conditional guidance blocks: injected only when the matching issue is found ---

_GOTCHAS = """\
FreeCAD 1.x code gotchas (apply if you must use execute_code):
- Name vs Label: doc.getObject("X") looks up the internal NAME, not the Label.
  Use doc.getObjectsByLabel("X") (returns a LIST) for the visible label.
- Attachment property: use obj.AttachmentSupport (1.x), not obj.Support.
  Read defensively: getattr(obj, "AttachmentSupport", None).
- Broken checks: test shape.isNull() FIRST, then shape.isValid().
- Body.Group holds objects, not name strings — iterate directly.
- Never bare `except:` — use `except Exception as e:` and report e.
- Always doc.recompute() after changes."""

_FIX_NULL_SKETCH = """\
A sketch has a NULL shape. This is the true break; features after it inherit
the emptiness. A null sketch usually has a broken attachment support (the face
it was mapped to was recreated/renamed) or broken external geometry.
Fix: re-attach it. UI: select sketch -> Data -> Map Mode -> [...] -> pick the
current face -> FlatFace -> OK. Code: set sketch.AttachmentSupport =
[(target, "FaceN")], sketch.MapMode = "FlatFace", then recompute.
Prefer attaching to a Datum Plane or origin plane over a live face to avoid
future breakage and cyclic dependencies."""

_FIX_NULL_FEATURE = """\
The FIRST feature with a null shape is not a sketch. Fix that feature before
anything downstream. Check its own inputs: a sketch-based feature whose profile
went null, a reference face that was recreated, or (for a Hole) a depth mode of
'up to face' pointing at a missing face, or an oversized counterbore against a
now-smaller solid."""

_FIX_ATTACHMENT = """\
One or more sketches carry an attachment/external reference. If a sketch is
null, its reference is dangling. IMPORTANT: a feature may only reference
geometry that exists BEFORE it in the tree. Attaching a sketch to a face made
by a LATER feature causes a cyclic dependency. Re-attach to an earlier feature,
a Datum Plane, or an origin plane."""

_FIX_COMPOUND = """\
A Part::Fuse (Fusion) produced a Compound instead of a single Solid. The
operands did not actually merge — they may not touch, or one went null upstream.
Fix the upstream null first; for touching faces add a tiny offset (0.01mm)."""

_NO_NULL = """\
No null shapes were found. If a feature still errors, the cause is likely its
own parameters, not an upstream null: e.g. a Hole depth 'up to face' pointing at
a missing face, an oversized counterbore against a now-smaller solid, or a
reversed cut direction. Open the failing feature and simplify its parameters
(Through all, no counterbore) to isolate the offending option."""


def _gui_context(doc):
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


def _diagnose(doc):
    """Return (report_lines, findings) where findings is a dict of flags."""
    lines = []
    findings = {
        "first_null": None,
        "first_null_is_sketch": False,
        "has_attachment_refs": False,
        "compound_fusions": [],
    }

    lines.append("=== Document ===")
    lines.append(f"Name/Label : {doc.Name} / {doc.Label}")
    lines.append(f"FileName   : {getattr(doc, 'FileName', '') or '(unsaved)'}")
    lines.append(f"Objects    : {len(doc.Objects)}")
    lines.append("")
    lines.extend(_gui_context(doc))
    lines.append("")

    lines.append("=== Feature shapes (tree order) ===")
    for o in doc.Objects:
        shape = getattr(o, "Shape", None)
        if shape is None:
            null, solids, stype = "no-shape", "-", "-"
        else:
            try:
                is_null = shape.isNull()
            except Exception as e:  # noqa: BLE001
                lines.append(f"{o.Name} | {o.Label} | shape read ERROR: {e}")
                continue
            null = is_null
            solids = "-" if is_null else len(shape.Solids)
            stype = "-" if is_null else shape.ShapeType
        flag = ""
        if null is True:
            flag = "  <== NULL"
            if findings["first_null"] is None:
                findings["first_null"] = o.Name
                findings["first_null_is_sketch"] = \
                    o.isDerivedFrom("Sketcher::SketchObject")
        # detect a Fuse that resolved to a Compound
        if o.isDerivedFrom("Part::Feature") and "Fuse" in type(o).__name__ \
                and stype == "Compound":
            findings["compound_fusions"].append(o.Label)
        lines.append(
            f"{o.Name:16} | {o.Label:20} | null={null} | "
            f"solids={solids} | {stype}{flag}")

    lines.append("")
    lines.append("=== Sketch attachments & external geometry ===")
    any_sketch = False
    for o in doc.Objects:
        if not o.isDerivedFrom("Sketcher::SketchObject"):
            continue
        shape = getattr(o, "Shape", None)
        is_null = (shape is None) or shape.isNull()
        sup = getattr(o, "AttachmentSupport", None)
        ext = getattr(o, "ExternalGeometry", [])
        if sup or ext:
            findings["has_attachment_refs"] = True
        if is_null or sup or ext:
            any_sketch = True
            lines.append(f"{o.Name} ({o.Label})  "
                         f"MapMode={getattr(o, 'MapMode', '?')}  null={is_null}")
            lines.append(f"    AttachmentSupport: {sup}")
            lines.append(f"    ExternalGeometry : {ext}")
    if not any_sketch:
        lines.append("(no sketches with attachments/external geometry)")

    return lines, findings


def _build_guidance(findings):
    """Assemble ONLY the guidance blocks relevant to what was found."""
    blocks = []
    if findings["first_null"]:
        if findings["first_null_is_sketch"]:
            blocks.append(_FIX_NULL_SKETCH)
        else:
            blocks.append(_FIX_NULL_FEATURE)
        blocks.append(_GOTCHAS)
    else:
        blocks.append(_NO_NULL)
    if findings["has_attachment_refs"] and findings["first_null"]:
        blocks.append(_FIX_ATTACHMENT)
    if findings["compound_fusions"]:
        blocks.append(_FIX_COMPOUND)
    return "\n\n".join(blocks)


def _resolve_doc(App, target):
    if target:
        for d in App.listDocuments().values():
            if d.Label == target or d.Name == target:
                return d, None
        return None, f"No open document named '{target}'."
    if App.ActiveDocument is None:
        return None, "No active document to diagnose."
    return App.ActiveDocument, None


def execute(args: str) -> dict:
    try:
        import FreeCAD as App
    except ImportError as e:
        return {"error": f"FreeCAD not available: {e}"}

    doc, err = _resolve_doc(App, args.strip() if args else "")
    if err:
        return {"error": err}

    try:
        doc.recompute()
    except Exception:  # noqa: BLE001 - a failing recompute is itself a finding
        pass

    lines, findings = _diagnose(doc)
    report = "\n".join(lines)

    if findings["first_null"]:
        headline = (f"First feature with a NULL shape: {findings['first_null']}. "
                    "This is the true break; fix it first.")
    else:
        headline = "No null shapes found."

    guidance = _build_guidance(findings)
    inject = (
        f"The debug-model diagnostic ran on document '{doc.Label}'. {headline}\n\n"
        f"{guidance}\n\n=== Diagnostic report ===\n{report}"
    )
    return {"output": report, "inject_prompt": inject}
