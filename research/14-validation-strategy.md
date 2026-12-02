# 14 — How we know: validation, traceability, and confidence

Short answer: **we do not know yet.** A task passing its acceptance proves that
the task did what it said; it does not prove the system is correct or fast.
What makes the outcome knowable is a validation architecture:

1. every end property maps to a gate that can **fail**;
2. every gate is **sabotage-checked** (revert the fix, the gate must go red);
3. the gates **compose** (a merge that regresses any gate is blocked);
4. the gates run on **representative** workloads (titles, GPUs, drivers);
5. leading indicators are tracked toward the end-state numbers.

This file defines that architecture and states the current confidence honestly.

---

## 1. The composition problem

`12` gives each task an acceptance. Acceptance is local. The end goal is
global. Three failure modes follow:

- **Green but wrong:** a unit test passes while the frame is wrong.
- **Green but slow:** correctness gates pass while the frame time regresses.
- **Green but fragile:** a title passes once and removes the device on the
  next run.

The fix is a **gate hierarchy** and a **composition policy**, not more unit
tests.

---

## 2. Gate hierarchy

| Gate | Scope | Proves | Does not prove |
|---|---|---|---|
| **G0 Instruction** | one instruction, one lane | exact semantics in isolation | interaction, scheduling, formats |
| **G1 Program** | one program, captured inputs | all lanes and memory words for that input | other inputs, other programs |
| **G2 Pass/frame** | one captured frame | the image of that frame | other scenes, timing |
| **G3 Title** | world load + first minutes | the title reaches and runs the world | long-run stability, correctness |
| **G4 Soak** | 30–60 min | stability, leaks, device removal | image correctness, performance |
| **G5 Performance** | fixed capture + budgets, preparation pass | frame/compile/code/bytes on that capture; preparation wall time and cache-hit rate | other scenes, other GPUs |
| **G6 Generality** | N titles × M GPUs | the layer is not one-title | absolute correctness |

A task names the gate it moves. A level closes only when its gates are green
**and** every earlier level's gates are still green.

---

## 3. Property → gate → task matrix

`P` = primary evidence; `S` = supporting; `–` = not addressed.

| End property | G0 | G1 | G2 | G3 | G4 | G5 | G6 | Tasks |
|---|---|---|---|---|---|---|---|---|
| Shader instruction semantics | P | S | – | – | – | – | – | T-004, T-020..T-023, T-030, T-050..T-052, T-063 |
| Program semantics | – | P | S | – | – | – | – | T-005, T-025, T-043 |
| Frame image correctness | – | – | P | S | – | – | S | T-007, T-025, T-044, T-064 |
| RT shadows/GI/material | – | S | P | S | – | – | – | T-012, T-060, T-062..T-064 |
| Title reaches the world | – | – | – | P | S | – | S | T-003, T-031..T-033, T-054, T-072 |
| Stability (no removal/watchdog) | – | – | – | S | P | – | S | T-006, T-011, T-036, T-074† |
| Leak-free (objects/memory) | – | – | – | – | P | S | – | T-010, T-036, T-075 |
| Performance (frame) | – | – | S | – | – | P | S | T-070, T-071†, T-073, T-075 |
| Compile latency | – | – | – | S | – | P | – | T-054, T-072 |
| Preparation warm and bounded (launch time) | – | – | – | S | – | P | – | T-076, T-077 |
| Code-size budget | – | – | – | S | – | P | – | T-041, T-042, T-054, T-071†, T-074† |
| Alias/generation invalidation | P | S | – | – | – | – | – | T-… (page generations) |
| Upscaler input validity (depth/normal/motion/jitter) | – | S | P | – | – | – | – | `09` §2.6; T-092 |
| Guest budget adherence / no evict stall | – | – | S | S | P | P | S | T-090, T-035, T-075 |
| Generality | – | – | – | – | – | – | P | T-001 + new titles |

**Rule:** a property with no `P` is unproven. A property with only `S` is
“supported, not established”. The confidence ledger in §9 uses this.

† Deferred to the NVIDIA tier (`12` §11). The property is **reported, not
gated** in iteration 1: AMD has no 512 MB driver shader heap.

---

## 4. Falsification: every gate must be able to fail

A green gate is evidence only if it can go red. For every gate:

1. **Sabotage the fix** (revert it, or inject the bug) on a scratch branch.
2. Run the gate. It **must** fail, with the expected diagnostic.
3. Record the sabotage commit and the failure in the task's PR.

Examples:

| Gate | Sabotage | Must fail with |
|---|---|---|
| C1 helper lanes | drop the quad-read ballot | edge pixel diff |
| C3 4 GiB carry | select the window before the add | boundary load/store |
| C4 cube arrays | discard the array slice | slice > 0 sample |
| R1 metadata parity | swap the two ring halves | assertion + dark bounce light |
| P3 heap budget | add a dummy 1 MB pipeline | code MB over cap |
| P4 release policy | never release | budget breach in 30 min |
| T-061 40-bit | force a high allocation | loud refusal |

A gate that passes under sabotage is a **false gate**: replace it before
relying on it. This is the single strongest answer to “how do we know”.

---

## 5. Oracles

Correctness needs a reference. We have five, in descending strength:

1. **ISA reference** — AMD machine-readable ISA and LLVM for decode/encoding.
2. **Reference interpreter** — program semantics, lane by lane.
3. **CPU brute force** — BVH traversal, geometry, culling.
4. **Frame captures** — regression against a known-good build; detects change,
   not absolute truth.
5. **Console captures** — the only absolute visual oracle. If the user can
   supply them, they become the G2/G3 reference; otherwise G2 is
   “regression-consistent”, not “console-correct”, and the confidence ledger
   says so.

Invariants supplement the oracle: no unexpected NaN/Inf in final targets, no
all-black frame, depth/lighting consistency, material-ID coverage, no skipped
draws that change the image.

---

## 6. Leading indicators

Track these every run; a wave is on track only if the trajectory moves.

| Indicator | Now | Target | Gate |
|---|---:|---:|---|
| Baseline corpus translation | 26,698 / 26,698 | 26,698 / 26,698 | G0/G1 |
| Direct-path MS | 0 / 9,282 (re-measure) | ≥2,321 (25%) | G1 |
| Lane-mask analysed | 4,317 / 26,698 (re-measure) | ≥16,019 (60%) | G1 |
| Unsupported forms | list in `10` | 0 that change the image | G0 |
| HLSL MB | 10,099 (re-measure) | ≤5,000 | G5 |
| Largest DXIL | 15.3 MB (re-measure) | ≤8 MB | G5 |
| Shader code at world load | 436 MB (NVIDIA only) | reported, not gated | — |
| Compile p99 after first frame | unmeasured | <100 ms | G5 |
| Preparation wall time (warm, same record set) | unmeasured; multi-hour on a cold rebuild | ≤600 s budget; warm pass strictly cheaper | G5 |
| Driver blobs reused at preparation | unmeasured | `from disk == made` on the second pass | G5 |
| Time to first presented frame | unmeasured | reported per run, not averaged across cache states | G5 |
| Frame p50/p99 | ~1–5 fps | 33 ms / <100 ms | G5 |
| Cross-domain bytes/frame | unmeasured | <50 MB | G5 |
| Guest budget ceiling vs host headroom | unmeasured | ceiling ≤ headroom − 1 GiB | G5 |
| Device removals / watchdog | >0 | 0 | G4 |
| Object/byte growth | unmeasured | bounded | G4 |

The "Now" column is a previous session's observation on a tree now 425 commits
stale. T-003 and T-025 replace it. Every target is a number: "rising/falling"
is not a gate.

---

## 7. Composition policy

1. **No merge may regress a green gate.** The verification lane runs the
   corpus gate and the affected gates after each merge.
2. **A wave does not close until the previous wave's gates are still green.**
   Local progress cannot buy global regression.
3. **A gate failure blocks the lane, not the board.** The integration owner
   reverts the single merge.
4. **A new feature adds its gate before it adds its optimization.** Otherwise
   the optimization is unmeasured.
5. **A budget breach is a failure**, not a warning: code MB, compile p99,
   frame p99, bytes/frame, object counts, preparation wall time and its
   cache-hit rate.

---

## 8. Representativeness

One title is not the population. The plan is honest only if it says so.

| Dimension | Current | Needed for G6 |
|---|---|---|
| Titles | 1 retail | ≥3, ideally different engines |
| GPUs | RX 7900 XTX (RADV) only | RDNA2/3/4, NVIDIA 30/40/50, Intel Arc |
| Drivers | one per GPU | 2–3 branches per vendor |
| Resolutions | 1080p/4K captures | 1080p/1440p/4K |
| APIs | D3D12 (Windows), vkd3d (Linux) | both, plus a Vulkan-native path if kept |
| Device profiles | Series X only | X, S and Pro tiers; per-profile settings diff |

The title itself ships a profile matrix: Series S selects 720p/FSR 4, Low
streaming, `MipBias -1.5`, no vehicle HD, Low BVH/hair budget/particle lighting;
Pro selects RT shadows and High GI. Gates must run at least X and S, because a
single profile exercises neither the memory floor nor the RT-shadow path. **[E]**

Until G6 exists, the claim is “works on the tested title and GPUs”, not “works”.

**Iteration 1 is deliberately one GPU.** The 7900 XTX is the target, so every
gate is calibrated on RDNA3 + RADV + vkd3d-proton. That makes G6 unreachable
until a second GPU class is added (`12` §11), and the ledger says so rather
than pretending otherwise. It also removes the vendor mismatch that makes bugs
loud: on AMD a wrong lowering looks plausible, so the differential gates in §4
carry **more** weight than they would on NVIDIA.

---

## 9. Confidence ledger (2026-11-28)

| Property | Confidence | Why | What raises it |
|---|---|---|---|
| Instruction semantics | **High** | G0 differential + sabotage; public corpus | more sabotage coverage |
| Program semantics | **Medium** | G1 on a sample, not all programs | full-corpus differential |
| Frame correctness | **Low–Medium** | G2 regression only; no console oracle | console captures; more scenes |
| RT correctness | **Low** | metadata contract diagnosed, not fixed; no console reference | R1/R3 + reference images |
| Title reaches world | **Medium** | observed on one title | more titles, more GPUs |
| Stability | **Medium** | soak exists; world-load failures known | 30–60 min green on 2 GPUs |
| Leak-free | **Medium** | detector specified; not yet enforced | 30-min bounded run |
| Performance | **Low** | no end-to-end 30 fps result | G5 on a fixed capture |
| Code-size budget | **Deferred** | NVIDIA's 512 MB wall only; no AMD equivalent | enable when an NVIDIA target exists (`12` §11) |
| Address discipline | **Medium** | fix known (#631); `MEM_TOP_DOWN` residual | 30-min run, no 40b |
| Generality | **Low** | one title | G6 |

This table is the honest answer to “how do we know”. It changes only when a
gate with a sabotage check moves it.

---

## 10. Kill criteria (when to change the plan)

- **Gate insensitivity:** a gate cannot be made to fail under sabotage → stop,
  redesign the gate before trusting any green.
- **Heap wall (NVIDIA tier only):** after P4 the world load still exceeds
  512 MB → the translation strategy is wrong for 32-lane GPUs; revisit wave64
  hardware, splitting, or per-title scope. Not an AMD kill criterion.
- **Frame oracle:** G2 cannot distinguish a known-bad build from a good one →
  the oracle is too weak; add console captures or stronger invariants.
- **Generality shock:** a second title exposes a class that invalidates an
  initiative → re-plan the initiative, not the title.
- **Budget impossibility:** the arithmetic shows 30 fps cannot be reached on
  the target tier even with all budgets → change the target tier or the
  architecture, and say so.

---

## 11. Release criteria (restated as evidence)

A release is justified only when:

1. G0–G5 are green with sabotage checks recorded.
2. G4 has 30–60 minutes with zero removals/watchdog kills on at least two
   GPUs.
3. G5 meets 30 fps at 1080p on the 7900 XTX, p99 < 100 ms, bytes/frame < 50 MB.
   The 400 MB code budget applies to the NVIDIA tier only (`12` §11).
4. G2/G3 are green on at least three scenes and one RT scene, with the oracle
   named.
5. G6 has at least three titles; otherwise the release is labelled
   “title-specific”.
6. The confidence ledger has no property below “Medium” for the claimed
   scope.

If any of these is missing, the release is a **milestone**, not a result.

---

## 12. What would falsify this plan

- A task that cannot name a gate.
- A gate that cannot fail.
- A property with no primary gate.
- A budget that is not measured.
- A title that passes once and fails the soak.
- A second title that requires a new instruction class the plan did not
  anticipate.

Each of these is a signal to stop and revise, not to add more tasks.
