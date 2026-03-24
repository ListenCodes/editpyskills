# Python Safe Editing

## Use this when
- The target is a `.py` file.
- The requested change is structural, multi-line, or block-sensitive.

## Supported operations
- `insert-before-main` — requires `--path` and `--snippet-file`
- `insert-after-marker` — requires `--path`, `--marker`, and `--snippet-file`
- `replace-symbol` — requires `--path`, `--symbol`, and `--snippet-file`

## Routing rules
- If the request already has a supported operation and all required fields, prepare `helper-module` execution.
- If the request is complex but missing required structured fields, do not fabricate helper arguments; keep it in safe-edit planning and use `skill-handoff`.

## Boundary
This is installer-managed guidance only and does not claim verified host wiring by itself.
