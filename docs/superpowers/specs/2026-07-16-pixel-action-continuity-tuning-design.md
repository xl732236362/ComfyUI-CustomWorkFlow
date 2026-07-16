# Pixel Action Continuity Tuning Design

## Goal

Measure and improve temporal continuity in the existing pixel character action
pipeline without changing its public API, character-generation stage, output
contract, or the separate Wan 2.2 dual-mode workflow.

The benchmark is one deterministic side-view walking cycle: eight output frames
at 64 by 64 pixels from a fixed seed. A walk is the primary diagnostic because
it makes camera drift, character identity drift, foot sliding, uneven timing,
and frame-to-frame jumps visible in a compact sequence.

## Baseline

The API submits the current character workflow first, passes its RGB reference
to the Wan 2.2 image-to-video action workflow, removes the background, scales
with nearest-neighbor sampling, selects eight chronological frames, and creates
an RGBA sprite sheet.

Before changing configuration, run the benchmark once and retain its job
metadata, eight frames, and sprite sheet. Review frames in chronological order
and as an animation strip.

The baseline passes only when all conditions hold:

- The same character silhouette, costume, and facing direction persist in all
  eight frames.
- The camera remains side-on and stationary.
- Consecutive poses form a readable left-to-right walking progression with no
  abrupt body, limb, or prop discontinuity.
- Feet maintain plausible ground contact without obvious sliding or teleporting.
- The first and final poses can repeat in a loop without a large visual pop.
- Every exported frame is a non-empty 64 by 64 RGBA PNG and the sheet contains
  exactly eight frames in chronological row-major order.

## Tuning Order

Apply one category of change per comparison run while retaining the same input
and seed:

1. Strengthen action prompt and negative prompt constraints for one complete
   walk cycle, fixed side camera, stable character identity, grounded feet, and
   no scene or camera motion.
2. Adjust only the Wan action sampler settings if the baseline remains
   temporally unstable after prompt constraints. Preserve the installed model
   stack, source dimensions, and public request fields.
3. Adjust frame-selection policy only when the source batch shows smooth poses
   but the selected eight frames introduce timing gaps. Preserve exact requested
   frame count, chronological order, and endpoints.

Each candidate run is compared with the baseline by the same rubric. A change
is accepted only when it improves at least one continuity criterion and does
not regress character identity, alpha integrity, output geometry, or job state
handling. If no candidate improves the baseline, retain the current workflow
and report the observed limitation rather than making speculative changes.

## Verification

Run existing focused API tests before and after any workflow-source change. Add
a failing automated test before changing deterministic prompt construction or
frame selection. Confirm ComfyUI accepts every adjusted graph through
`/object_info`, then run the 64-pixel benchmark. After a successful candidate,
run the default production request of eight 128-pixel frames and verify that the
metadata records nine Wan source frames, eight RGBA outputs, and a 384 by 384
three-column sprite sheet.

## Scope Boundaries

This work does not add models, introduce custom nodes, change the HTTP API,
change the character-reference stage, add interpolation, or change the existing
Wan 2.2 dual-mode workflow. Runtime outputs remain ignored and are not staged.
