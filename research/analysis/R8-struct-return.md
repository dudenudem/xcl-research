# R8 — struct-return ABI

## Observed
The title calls struct-returning device methods the C way: return buffer first,
then `this`. Slot 26 is `(retbuf, device, node_mask, heap_type)`; slot 25 is
`(retbuf, device, mask, count, descs)`; slot 133's resource desc is another
struct. MSVC's C++ order is `(this, retbuf, …)`.

## Current code
`real::this_first` (`real.rs:880`) decides from the two candidate pointers:
adopted-vtable check, then "on this thread's stack", then "is the device", then
default C++. `device_x.rs:980` uses it for slot 25. Tests cover swapped order
and a stale vtable in the return buffer (`real.rs:10539`).

## Gap
The fallback `(false, false) => false` assumes C++ when neither looks adopted;
a misclassified call writes the result over an object. No fuzz corpus exists
for all struct-returning slots.

## Experiment
Enumerate every slot whose public signature returns a struct; call each with
canaries in both orders on a fixture; record classification and damage.
Acceptance: per-slot table, no canary damage, misclassification detected.
