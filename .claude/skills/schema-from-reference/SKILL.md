---
name: schema-from-reference
description: Generate (or refresh) a reusable OpenSpec schema from an existing reference service, so a new microservice can be scaffolded to structurally mirror it via `openspec new change <name> --schema <generated-name>`. Use when the user wants to define a reference API or event-processor service to build a new microservice against.
allowed-tools: Bash, Read, Edit, AskUserQuestion
---

Generate a reusable OpenSpec schema from a reference service's real structure, so future
changes can be built against it via `--schema`.

## 1. Resolve inputs

You need two things: a **reference service path** and a **category** (`api` or
`event-processor`). Only these two categories are supported in this version — no inference from
code, no third category.

- If the reference path wasn't given, ask the user for it directly before proceeding.
- Validate it exists (`test -e "<path>"`). If it doesn't, stop and report the path is invalid —
  do not generate anything.
- If the category wasn't given, ask via `AskUserQuestion` (options: `api`, `event-processor`).
- If the user names something other than `api`/`event-processor`, report that only these two
  are supported in this version and stop.

## 2. Read the reference service's real structure

List its files (excluding build/dependency noise — `bin/`, `obj/`, `node_modules/`, `.git/`,
etc.). Read the entry-point file and the primary file of every top-level folder, then write a
concrete structural summary: the top-level folders/files and a one-line purpose for each,
grounded in what you actually read — this summary gets embedded directly into the generated
schema, so a vague or invented summary defeats the whole point.

```
find "<reference-path>" -type f \
  -not -path "*/bin/*" -not -path "*/obj/*" -not -path "*/node_modules/*" -not -path "*/.git/*" \
  | sort
```

## 3. Derive the schema name

`<category>-scaffold-<reference-basename-kebab-case>`. Kebab-case the reference path's
basename (split camelCase/PascalCase boundaries, lowercase):

```
basename="$(basename "<reference-path>")"
kebab="$(echo "$basename" | sed -E 's/([a-z0-9])([A-Z])/\1-\2/g; s/([A-Z]+)([A-Z][a-z])/\1-\2/g' | tr '[:upper:]' '[:lower:]')"
echo "<category>-scaffold-${kebab}"
```

E.g. `src/EmployeeApi` + `api` → `api-scaffold-employee-api`.

## 4. Fork the schema

```
openspec schema fork spec-driven <derived-name> --force --json
```

`--force` is always passed: re-running this skill against the same reference + category must
refresh the existing schema in place, not fail because the destination exists. This always
writes to `openspec/schemas/<derived-name>/` (project-local schemas win schema resolution).

## 5. Rewrite the forked schema.yaml

`openspec schema fork` only rewrites the copied schema's `name:` field — `description:` and
every artifact's `instruction:` are left as spec-driven's originals. Read
`openspec/schemas/<derived-name>/schema.yaml`, then use `Edit` to rewrite:

**`description:`** — one line naming the category and reference, e.g.:
```
description: Scaffold workflow for new `<category>` services structured like `<reference-path>`.
```

**The `design` artifact's `instruction:`** — replace it entirely. Open with the
structural-reference and required-sections requirements (using the real summary from step 2),
then keep the rest of spec-driven's original design guidance (Context/Goals/Decisions/Risks/
Migration/Open Questions) unchanged below it, since that guidance is still good advice:

```yaml
  - id: design
    generates: design.md
    description: Technical design document with implementation details
    template: design.md
    instruction: |
      This change builds a new `<category>` service structured like the reference service at
      `<reference-path>`. Its real structure:

      <structural summary from step 2, as a bullet list>

      Before anything else, design.md MUST open with a "## Structural reference" section
      mapping this new service's intended layout against the reference's real one above —
      folder by folder, file by file where it matters.

      design.md MUST also cover these required sections for the `<category>` category:
      <category's required sections, from the fixed lists below>

      --- (then keep spec-driven's original design instruction verbatim below this line) ---
    requires:
      - proposal
```

**Fixed required-sections lists** (encode whichever applies; do not invent others, do not ask
the user to supply their own list):

- **`api`**: REST contract, Auth/authorization, Error-handling conventions.
- **`event-processor`**: Event contract/schema versioning, Idempotency, Retry/DLQ policy,
  Ordering guarantees.

After editing, run `openspec schema validate <derived-name>` to confirm the YAML is still
structurally valid before moving on.

## 6. Update the design template

Read `openspec/schemas/<derived-name>/templates/design.md` and use `Edit` to prepend
placeholder headers for the "## Structural reference" section and the category's required
sections, so a human skimming the template sees them even before reading the full instruction
text. Always do this — the template staying in sync with the rewritten instruction is what
keeps the schema self-explanatory to a human reader, not just to whatever authors design.md.

## 7. Report

Tell the user, in a few lines:
- The generated schema's name and path (`openspec/schemas/<derived-name>/`).
- That it reflects a snapshot of the reference's structure taken now — re-run this skill later
  if the reference service's structure changes meaningfully.
- The exact command to build against it: `openspec new change <name> --schema <derived-name>`.

Report the schema name and stop — creating a change against it is the user's next explicit
step, run when they're ready.
