# I1 — Pixel Semantics · worker brief

You are the sole worker on initiative **I1**. You own one repository, one
branch, and the tasks listed here.

| | |
|---|---|
| Repo | `https://github.com/xcl-dev/xcl` |
| Worktree | `$SRC` |
| Branch | `xcl-main-amd-linux` (or the T-094 rebase result); task branches pushed to the `dudenudem/xcl` fork for XCL PRs |
| HEAD at handover | `e3fd690e5501888f878a387b0192272ffa08c650` |
| Build target | `x86_64-pc-windows-gnu` |
| Machine | AMD Radeon RX 7900 XTX (RADV NAVI31), Vulkan 1.4.363, Mesa 26.3.1-arch1.3, kernel 7.3.6 |
| Wine stack | GE-Proton11-14-viewtree, vkd3d-proton **3.1.0** in `prefix/` |
| Retail dump | `$WORK/$GAME_DUMP` — read-only |
| Runner | `$WORK/run-xcl.sh` |
| Prior art | `trustno1-coder/VIctory-NVIDIA` — the only public source of pixel faults *on this card* (§5) |

Read first: the repo's `AGENTS.md` and `CONTRIBUTING.md`, then
`11-implementation-plan.md`, `12-work-breakdown.md` (§I1),
`13-engineering-standards.md`, `14-validation-strategy.md`, and `07-prior-art.md`
§7 in `$RESEARCH/`. `13` is binding.

---

## 0. You are blocked until T-002 lands. Read this before doing anything.

Your tasks depend on `T-002` (split `recomp/emit.rs` by instruction family),
which depends on `T-001` (bring the tree up to date). Both belong to the I0
worker. **Check first:**

```bash
cd $SRC
ls crates/xcl/src/gpu/recomp/emit/        # should list valu.rs salu.rs memory.rs ...
git log --oneline -3 -- crates/xcl/src/gpu/recomp/emit/
```

- **`emit/` exists and is merged** → skip to §2 and work the tasks.
- **`emit/` does not exist** → do §1 (phase A) only. It is real work, it needs
  no repository change, and it is the input every task below needs. Then stop
  and report that you are waiting on T-002.

Do not edit `emit.rs` while it is still a single file. Two workers editing a
7,823-line module across a 47-file merge is how a semantic regression gets in
unnoticed.

**Hard rules, on top of the repo's own:**

1. **No frame-time claim in any ticket here.** This initiative is correctness.
   The one public measurement on this GPU put wave size, FMA, fast reciprocals,
   raw picked buffers and barrier elision at *"nothing to 0.1 ms each"*, and
   exact RDNA float rules at 0.8 ms. If a change here makes the frame faster,
   that is a side effect you may report as an observation — never as the reason
   for the change, and never as an acceptance criterion.
2. **A fix is proven by a named program going fail → pass,** not by the image
   looking better. §6 explains why this card makes "looks right" worthless.
3. **Prior art is findings, not code.** `VIctory-NVIDIA` is GPL-3.0-or-later,
   so the licence permits copying, but its shader crate emits HLSL from a
   different architecture. Take findings and test shapes; never paste code.
4. **No game data, no keys, no SDK headers in the repo.** The manifest in §1 is
   written outside the repo for exactly this reason.
5. **Local only, except your task-branch push to the `dudenudem/xcl` fork.**
   Once a task passes its gates, push its branch there as the PR head for
   `xcl-dev/xcl`: `git remote add dudenudem https://github.com/dudenudem/xcl &&
   git push -u dudenudem task/<ID>-<slug>`. No other pushes, no force-push, and
   you do not open the PR — the owner does. `scripts/pr_check.py` rejects a PR
   whose AI use section names a small or open-weight model, so this branch is
   not upstreamable as it stands — that is the owner's call, not yours, and you
   never falsify the disclosure to get past it.
6. **`cargo test --lib` under Wine is known red** (upstream issue #3067). Record
   its counts in the report; never present it as a pass, and never gate on it.

**The worktree is not yours during phase A.** I0 is rebasing or merging into
`$SRC` while you work. Read `tools/features.tsv.gz` and
write the manifest, and **do not** `git switch`, `git checkout`, `git stash` or
commit anything there — a branch switch under a running merge is how the merge
gets lost. If you need the repository state, read it with `git show
`<ref>:<path>` and never by checking out. If I0 is rebasing rather than merging,
the same applies — `git rerere` is on with `autoupdate`, so a checkout of yours
could pick up an auto-staged resolution that is not yours to accept.

---

## 1. Phase A — the per-feature PS manifest (do this while blocked)

The census is the only checked-in measurement: `tools/features.tsv.gz` in
`$RESEARCH/`, 26,698 rows, tab-separated,
columns:

```
name api hw wave64 wave_hazard insts wqm saveexec cmpx readlane readfirst
dswizzle dsperm permlane barrier bvh indirect interp lds atomic fmamix
mullegacy cvt16 mbcnt clamp omod cube
```

`api` is the API stage (`VS PS GS CS MS`), `hw` the hardware stage, and every
other feature column is a 0/1 flag.

Produce **`$RESEARCH/analysis/ps-features.md`** —
outside the repo, so this phase changes no repository file. For each of your
tasks, the **exact list of programs** that exercise its feature, so each fix has
a ready differential input set instead of a guess:

| Task | Columns | Expected reach (verify, do not trust) | Known signature on the 7900 XTX |
|---|---|---|---|
| T-020 helper lanes / WQM | `wqm`, `cmpx`, `saveexec` | `wqm` ≈ 10,333; `wqm & cmpx` ≈ 9,176 | square holes, dashed shadow edges |
| T-021 FMA / CLAMP / OMOD | `fmamix`, `mullegacy`, `clamp`, `omod`, `cvt16` | `mullegacy` ≈ 24,327 (91%), `clamp` ≈ 24,560 (92%) | blurred cube reflections, wrong materials |
| T-022 cube arrays | `cube` | ≈ 64 — cheap task, do it early | same blurred-reflection signature |
| T-023 cross-lane | `readlane`, `readfirst`, `dswizzle`, `dsperm`, `permlane` | `readfirst` ≈ 16,963 | none reported |
| T-024 interpolation / derivatives | `interp` | count it | dashed edges at primitive boundaries |
| T-025 ranked failure list | all of the above | the input set is the union | §5 is the hypothesis list |

The last column is what prior art bought us: a symptom on the target GPU that
each task is now expected to explain. Read §5 before you fill the column in.

Rules for the manifest:

- Restrict to `api == PS` (12,101 rows) unless a task says otherwise; a VS-only
  program is not evidence about pixel semantics.
- Report **intersections**, not just totals. "24,560 programs use CLAMP" is
  weaker than "3,102 PS programs use CLAMP and OMOD together".
- Name the specific programs you will use as differential cases — a fix with a
  named failing program is reviewable, a fix with "the corpus" is not. This list
  is where the "Programs affected: N" line in the report contract comes from.
- **Split the PS set by pass if the pack exposes it.** Prior art's helper-lane
  artifact surfaced in a **shadow** pass, so the T-020/T-024 case set must hold
  at least one shadow-mask PS. If you cannot classify passes from the pack, say
  so and name the programs you chose instead, with the reason.
- Cross-check your totals against `10-shader-and-rt-correctness.md` §2. If they
  disagree, the document is stale and your number wins; say so in the report.

---

## 2. Step 1 — the "already upstream?" gate, for every task

Upstream has landed some of this. **Check before writing code:**

```bash
git log --oneline origin/main -- <files the task names>
git log origin/main --oneline --grep='<keyword>' -i
git diff origin/main -- <file> | head -200
```

| Task | Believed status on `origin/main` | Consequence |
|---|---|---|
| T-020 | quad-read ballot **landed** (#2872) | verify it, then the task is the remaining helper-lane cases, not the ballot |
| T-022 | cube arrays present in **both** trees (#149) | T-022 is **test-only**; write the slice>0 / mip>0 GPU test, do not reimplement |
| T-023 | wave64 fail-closed **landed** (#2964) | verify; the remaining work is `readlane`/DPP/permlane/partial-EXEC |
| T-021 | believed open | — |
| T-024 | believed open | — |

A task already satisfied upstream closes as **"already upstream, verified by
<test>"**. That is a success, not a wasted ticket.

---

## 3. Task order

All five fix tasks are in the `shader-core` lane, so they are **strictly
serial** — one `emit/*.rs` editor at a time. Order is by census reach, not by
task number:

```
T-021  (CLAMP 92%, mul_legacy 91% — widest reach, cheapest correctness win)
T-020  (WQM 38.7% — the visible edge artifacts)
T-024  (depends on T-020; derivatives follow from helper lanes)
T-022  (64 programs — small, closes a known hole)
T-023  (readfirst 16,963 — largest single-instruction reach, hardest)
T-025  (verification lane; starts as soon as T-005 exists, in parallel with the above)
T-026  (after T-025 publishes the ranked list)
```

**Why T-025 runs in parallel with the fixes and that is correct:** the L2 fixes
are justified by the *census* — it says which features matter. It cannot say
which *programs* compute the wrong value. T-025 supplies that. Running it
alongside is the intended shape (`12` T-025 explains this); it is not a
dependency inversion. If T-025 ranks a cause that one of your in-flight fixes
already addresses, fold it in rather than duplicating the fix.

---

## 4. Per-task notes

### T-021 — FMA, CLAMP, OMOD, DX9 multiply

Keep explicit `mad`/`mad_nf`/`mul_legacy` semantics; `v_mul_legacy_f32(0, x)`
is **0**, not NaN. Verify every CLAMP/OMOD form rather than the two you can
think of. Pass `-Gis` where DXC can still reassociate, and **put the compiler
flags in the cache key** — a stale cache that hides a flag change is a silent
wrong-answer generator. Fix `saturate(double)` and the integer saturation gaps.

Files: `gpu/recomp/emit/valu.rs`, `gpu/recomp/dxc.rs`.

**From prior art, two one-line causes to check while you are in this file.**
Their finding, verbatim: *"Cube reflections too blurred, wrong materials: DXIL's
`Log` is base 2, and normalized buffer codes were one step off."* Treat the
**base** of every `v_log_*` / `v_exp_*` lowering as unverified until a
differential says which base the console instruction actually computes — a
base mismatch is not a precision issue, it is a different function, and it looks
like soft material rather than a hard failure. Also check any normalization or
packing that turns a float into a stored code: off-by-one-step in the encoding
survives every "looks plausible" check.

**Sabotage check (required, `14` §4):** remove the CLAMP from one lowered form
on a scratch branch; the differential must go red naming that form.

### T-020 — helper lanes and WQM

SM 6.6 `WaveActiveBallot` excludes helper lanes; console `s_wqm` activates
them. Reconstruct with the quad-read `ballot_px`/`rla` pattern, keep `EXEC` per
lane, `mask_live` for loops. **Do not use `[WaveOpsIncludeHelperLanes]`** — it
hangs the device.

Edge cases: first lane is a helper; the RDNA2 loop back-edge loses helper
registers; wave32/64 halves; derivatives at primitive edges.

Files: `gpu/recomp/emit/pixel.rs`, `gpu/recomp/emit.rs` (→ `emit/pixel.rs` after
T-002).

**This is the task prior art has a symptom for, on our card.** *"Square holes
and dashed edges in shadows: pixel shaders that read their quad's neighbours
with wave reads; **on AMD helper lanes take no part in them**."* Two
consequences for the work: the acceptance case is a **shadow-mask PS**, not only
the two named PS programs the task inherited, and the artifact is *spatial* —
holes and dashes, not colour — so a pixel diff on the shadow pass is the right
oracle and a full-frame visual check will not show it at 1440p.

**Sabotage check:** drop the quad-read ballot → the edge pixel diff must fail.

### T-024 — PS interpolation and derivatives

Depends on T-020. Interpolation modes (`linear`, `centroid`, `no-perspective`,
`linear-centroid`), `ds_swizzle`-based derivative reconstruction, and the
`v_interp_*` forms in the census (`interp` column). A derivative computed from
the wrong quad is a subtly-wrong mip selection, which is exactly the class of
bug RDNA3-on-RDNA3 hides — see §6.

**Shared signature with T-020.** Prior art's "dashed edges" appeared where a
shader read across its quad at a primitive boundary, which is the same failure
surface this task owns. When T-020's fix lands, re-run this task's case set
against it before declaring independence — if the dashes persist after the
ballot fix, the cause is interpolation or derivative reconstruction and it
belongs here.

### T-022 — cube arrays and array slices

**Test-only** (already fixed, #149). Keep `TextureCubeArray`, `cube_slice(face)`
and `get_resinfo` depth `* 6`; support `NumCubes > 1`, mips, `SampleLevel`,
`Gather`. Write the GPU test that samples **slice > 0 and mip > 0** and compares
against a CPU reference. Sabotage: discard the array slice → that test must fail.

**Prior art saw this failure as a picture, not as a compile error**: blurred cube
reflections attributed to normalized buffer codes one step off. So the test must
compare **sampled values**, not just that the pipeline builds — a cube array that
builds and samples the wrong face at the wrong mip is the exact bug that reaches
the screen.

### T-023 — cross-lane semantics

`v_readlane`, `v_readfirstlane`, DPP16/8, `ds_swizzle`, `ds_bpermute`,
`v_permlane`, for wave64 and partial `EXEC`. Document the helper-lane
first-lane rule and the half-wave mapping.

**AMD-only this iteration.** The NVIDIA half of this task (lane ≥ 32 on a 32-lane
host, lane-from-SGPR, `ds_bpermute` across halves) is deferred — RDNA3 is
wave64-native and RADV honours per-pipeline subgroup size, so that hazard class
largely disappears (`12` §11). Write the code so the 32-lane case is a policy
flag, not a rewrite, but do not gate on it.

**Do not size this task from prior art's numbers.** Their `VICTORY_HOST_WAVE=32`
run found 22 of 25,760 programs with a wave64 form and no wave32 lowering. That
is a 32-lane-host problem, and our host is wave64-native. The reach that matters
here is the census: `readfirst` ≈ 16,963.

### T-025 — publish the ranked PS failure list

Measurement, not fixing. Run the PS corpus through the program differential
(T-005) on the **merged, unfixed** tree and publish: program name, failing
instruction, expected/actual, and how many programs each distinct cause
accounts for, sorted by count. Every mismatch has a named cause or is listed as
unexplained. This list is what T-026 works.

**Shape the comparison after the one RT oracle that works without a console.**
Prior art pins its hardware ray/node instruction with a fixed, checked-in case
list, a plain-Rust reference, and a **bit-exact GPU comparison over 311 cases**.
The transferable part is the discipline, not the domain: the case list is data
in the repo, regenerating it is not allowed, and the comparison is exact where
exactness is meaningful. For PS output: bit-exact for integer and bitwise
results, ULP-bounded for float with the bound stated in the test — the `14` gate
is "≥95 % of sampled PS programs match within ULP tolerance", so report exact
mismatch counts *and* the ULP distribution, or the gate number is unreproducible.

**Start from §5.** It is a hypothesis list with a named symptom per row, taken
from measurements on this card. Your job is to confirm or eliminate each one
with evidence, not to rediscover them.

### T-026 — fix the ranked failures

Work the list in descending program count. Each fix names the cause, the
programs it recovers, and the differential that proves it. A fix that belongs to
an L2 task is folded into that task instead of duplicated. A title-side data bug
is recorded and closed — **do not patch the title**.

---

## 5. Hypothesis list for T-025 — measured on this card

`trustno1-coder/VIctory-NVIDIA`, `docs/findings.md`, first section: **"What was
learned on the RX 7900 XTX"** — our exact target GPU, 1440p Series X profile,
2026-11-23..25. It is the only public source that names pixel-level faults on
this card together with their causes. Every row below is theirs unless marked.

| # | Symptom | Cause they established | Ours? |
|---|---|---|---|
| 1 | Square holes, dashed shadow edges | PS reads its quad's neighbours with wave reads; **AMD helper lanes take no part** | T-020, T-024 |
| 2 | Cube reflections blurred, wrong materials | DXIL `Log` is base 2 | T-021 |
| 3 | Same | normalized buffer codes one step off | T-021, T-022 |
| 4 | Mip selection subtly wrong at edges | derivative reconstructed from the wrong quad | T-024 — ours, not theirs |
| 5 | Blocky patches in indirect-lit regions | indirect dispatch cut at 65,535 groups | T-042/T-044 (I3), not yours — recorded so you do not chase it |

Rows 1–3 are hypotheses with a **named symptom on the target GPU**. Treat each
as: find the programs in the manifest that exercise the feature, run the
differential, and either reproduce the fault or record that it does not occur
here. "Not reproduced" is a result worth publishing — it means our lowering
differs from theirs at that point, which is information.

**What they measured and discarded, so you do not re-spend it.** Wave sizes,
fused multiply-adds, fast reciprocals, raw picked buffers and omitted barriers:
*"nothing to 0.1 ms each"*. Exact RDNA float rules: **0.8 ms**. This is why
rule 1 in §0 exists. It does not make any of your tasks less necessary — they
exist because the HLSL round-trip loses semantics — it forbids selling them as
performance.

---

## 6. The AMD trap — read this twice

RDNA3 is **closer** to Arden (RDNA2 gfx10.3-class) than NVIDIA is. A wrong
lowering therefore produces a *plausible* image instead of an obvious artifact.
There is no vendor mismatch to make the bug loud.

Consequences for your work:

1. A frame that "looks right" proves nothing. Only the differential and the
   census-selected programs prove anything.
2. Do not tune a lowering until the image "looks better". That is how a
   plausible-but-wrong result gets committed.
3. Every fix you land must make a **named program** go from fail to pass, and
   must not change the output of any program in the manifest that was already
   passing.
4. **The stack is not yours to change.** This tree is `rf/linux/stack-amd-dev`
   plus two picks — the combination that was built and run upstream. If a fault
   disappears when you swap a component, that is a finding to report, not a fix
   to ship. The same applies to the renderer: `prefix/` carries vkd3d-proton
   **3.1.0**, the version prior art saw crash at `vkCreateComputePipelines`, and
   an older `dxil-spirv` than the stack was validated against. A fault that only
   appears on 3.1.0 is not automatically ours.

The prior-art fault list is the proof of this rule: every one of their AMD bugs
was found by a differential or a measured comparison, and each one presented as
a plausible picture first.

---

## 7. Report contract

Every task returns exactly this:

```
ID: T-0xx
Branch / commits / fork SHA: ...  (push task/<ID>-<slug> to dudenudem/xcl after the gate passes)
Files changed: ...
Already upstream? yes/no — evidence (commit hash or "no match for <query>")
Programs affected: N (from analysis/ps-features.md, with the query)
Prior-art row: which §5 hypothesis this confirms or eliminates, or "none"
Tests run: ... (exact commands and their real output)
Sabotage: what you reverted, and the failure it produced
Gate moved: Vx (before -> after)
Run: ./run-xcl.sh exit code, frames shown, and the log lines you checked
Standards: U/E/R/S/P/T IDs satisfied, and how
Risks / follow-ups: ...
```

A fix with no sabotage check and no named failing program is not finished.

---

## 8. What not to do

- Do not edit `emit.rs` while it is a single file, or before T-002 is merged.
- Do not implement the NVIDIA half of any task here (`12` §11).
- Do not fix everything T-025 might find before T-025 exists.
- Do not write a frame-time claim into a T-020..T-024 ticket (§0 rule 1).
- Do not size T-023 from prior art's 22-of-25,760 wave32 figure; that is a
  32-lane-host problem and our host is wave64-native.
- Do not paste code from `VIctory-NVIDIA` — different architecture, and their RT
  path does not work by their own account.
- Do not touch I0's harness files, I3's barrier analysis, or I5's RT code.
- Do not report a differential you did not run, or a program you did not name.
