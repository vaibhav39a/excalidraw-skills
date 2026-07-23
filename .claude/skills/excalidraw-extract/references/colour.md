# Colour rules

Colour meaning is almost never stated on a board. The same red means
"external system" on one board and "danger" on the next. So the order of
operations IS the policy:

## 1. Hunt for a legend first

A **legend** — small colour swatches each paired with a short text — is text,
and text is observable. If one exists, the colour→meaning mapping is
`observed`, basis `legend`, cited to the legend element ids. State the mapping
in the document. Board fills missing from the legend go to Needs review.

## 2. No legend, but a consistent pattern

Few colours shared across many elements, correlating with an apparent
grouping: emit the grouping as `inferred`, basis `colour-convention`, flagged,
listed in Needs review. Colour is often the ONLY grouping signal on a board —
use it, but never present it as fact.

If colour grouping and proximity grouping disagree, report BOTH readings in
Needs review naming the conflict. Do not silently pick one.

## 3. No pattern — decoy discipline

Varied fills with no consistent pattern mean colour is decorative. The correct
behaviour is **silence**: colourRole `decorative`, zero colour-derived claims
anywhere in the document or IR. Inventing a taxonomy from a colourful board is
the signature failure of colour-aware tooling — the corpus carries a decoy
fixture specifically to catch it.

## Generation mirror

When producing a board, the same rule runs backwards: encoding meaning in
colour REQUIRES drawing a legend, or the board's own extractor cannot read it
back as fact.
