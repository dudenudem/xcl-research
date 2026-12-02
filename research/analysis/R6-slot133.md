# R6 — device slot 133 `CreatePlacedResourceX`

## Observed
- Slot 133 is `(va, desc, layout/state, clear, riid, out)`; the title passes a
  VA from a just-reserved physical range, state `0xFFFFFFFF`, and Xbox flag
  bits in the desc (`palmetto` stop 12/§3.4).
- The tree handles both variants: `device_x.rs:1124` (state) and `:1271`
  (barrier layout), and maps the layout to a PC state (`layout_state`).
  `title_textures.rs` and `real.rs:2123` keep placed buffers in step with the
  title's memory; tests call it at explicit VAs.

## Tests already present
`title_textures.rs:3113` places at explicit VAs, aliases one physical page at a
second VA and asserts one page of video memory; the next test preserves pixels
across shared tiles, neighbours, mips and arrays.

## Gap
No test writes through the CPU at one mapping and reads the result through a
copy shader at the alias, so the data path across the alias is unproven even
though remap accounting is.

## Experiment
Reserve pages, place a buffer at the VA, write via CPU, read via a copy shader,
alias the pages elsewhere and repeat; destroy and unmap. Acceptance: identical
bytes both views, reservation intact after teardown.
