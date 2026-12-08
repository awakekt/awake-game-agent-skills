---
name: awake-character-animation
description: >
  Rig, skin, animate, retarget, and debug 3D characters in Awake (:awake:core:animation,
  :awake:core:geometry, :awake:scene:scene3d). Choose between Linear Blend Skinning and
  Dual-Quaternion Skinning, diagnose asymmetric weights or flattened shoulders before remeshing,
  wire IK solvers and pose-landmark retargeting, and auto-skin unrigged equipment. Use when
  setting up character rigs, choosing skinningMode, fixing shoulder/limb pinching or bulging,
  adding IK or motion retargeting, transferring skin weights to armor/clothes, or deciding
  whether to remesh a skinned character.
license: Apache-2.0
metadata:
  author: awake
  last-updated: '2026-12-08'
---

# Awake Character Animation, Rigging & Skinning

Inspect the skeleton and skin weights before tuning solvers, switching skinning modes, or altering
mesh topology. Most deformation defects come from missing or asymmetric joint weights rather than
skinning math.

## 1. Diagnose rig and weights first

When a limb pinches, flattens, dislocates, or bulges under animation, inspect the rig in this order:

1. **Validate the skeleton:** Run `Skeleton.validate` (returns `RigProblem` findings) and
   `validateSkinWeights`, then repair malformed indices/weights with
   `RigHealer.normalizeSkinWeights` or `RigHealer.compactUnusedJoints`.
2. **Inspect live bone alignment and weights** (see
   [render debug views](../awake-render-debug-views/SKILL.md)):
   - Enable `WorldDebugSettings.showSkeleton` to confirm bones sit inside the mesh and move with it.
   - Switch `renderDebugView` to `RenderDebugView.JointWeights` and
     `RenderDebugView.SelectedJointWeight` (stepping `renderDebugLayer` across shoulder/clavicle
     joints) with `showWireframe` enabled.
3. **Check L/R weight symmetry and bridge triangles:** Compare per-joint vertex counts on mirrored
   limb pairs (left vs right clavicle, left vs right upper arm). If one clavicle holds far fewer
   vertices than the opposite side — or triangles bridge directly from upper arm to spine
   bypassing the clavicle — fix the skin weights first. No skinning mode or solver can hide a
   broken bone assignment.

## 2. Choose the skinning mode (`SkinnedPose.skinningMode`)

Every skinned shader in Awake supports both Linear Blend Skinning (LBS) and Dual-Quaternion
Skinning (DQS) via a wave-uniform vertex check, with zero extra GPU cost on LBS draws.

| Use case | Recommended mode | Why |
|---|---|---|
| Default humanoid characters, overhead arm raises (`> 120°`), clothed/armored models, low-poly stylized rigs, mobile/WebGPU budgets | `SkinningMode.Linear` **(default)** | Lowest vertex ALU cost, clean concave folds at armpits/elbows/knees, no extreme-bend bulge. |
| Heavy axial twist without helper twist bones (bare forearms, wrists, waists, tails, ropes, elastic stylized limbs) | `SkinningMode.DualQuaternion` | Preserves full cylindrical volume under twist instead of LBS candy-wrapper collapse. |
| Mixed overhead hinge bends and extreme twist on bare organic meshes | `SkinningMode.Linear` + clavicle weights (or authored twist bones) | Pure DQS produces an outward joint bulge on `> 120°` overhead bends; prefer clean clavicle weighting with LBS unless twist collapse is the dominant artifact. |

- Set `SkinnedPose.skinningMode` per character; `AnimationSystem`, `ModularSkeletalSystem`, and
  `IkSystem` automatically re-encode palettes when the mode changes.
- In hot loops, always reuse a pre-allocated palette buffer via
  `AnimationPose.jointPalette` or `AnimationPose.dualQuaternionPalette` (0 B/frame steady state).
- Use `SkinnedPose.getJointMatrix` / `Skin.jointTransform` for sockets and weapon attachments; both
  decode DQS-encoded matrix slots transparently.

## 3. Repair weights vs remesh topology

Pick the lightest intervention that matches the art style and asset problem:

| Symptom / goal | Recommended tool | Avoid |
|---|---|---|
| Crisp low-poly character has one flattened or pinched shoulder while the opposite side bends cleanly | Fix asymmetric L/R clavicle weights, then apply at most **1 pass** of `smoothSkinWeights` (`iterations = 1`, `strength = 0.45f`) with LBS | Catmull-Clark quad remeshing (blurs crisp low-poly silhouettes and risks UV seam lines) or heavy smoothing (`>= 3` passes on 1-ring shoulders, which leaks arm weights onto the chest) |
| Static unrigged armor, hair, cape, or clothing needs to follow a rigged body | `transferSkinWeights` with `SkinWeightTransferConfig` against the rigged body reference | Manual per-vertex weight authoring when a matching rigged body already exists |
| Sliver triangles or uneven density break Spline/FABRIK IK bending on an organic mesh | `MeshRemesher.remesh` for uniform isotropic density, then `transferSkinWeights` | Leaving single-span long triangles across curved tails, tentacles, or spines |
| Editor quad wireframes, organic subdivision modeling, or LOD generation | `MeshQuadrangulator.quadrangulate` / `subdivideCatmullClark`, `MeshSimplifier`, `QuadSimplifier`, `QuadUnsubdivider` | Running subdivision blindly as a workaround for broken bone weights |

**Regression check:** After any weight edit or smoothing pass, verify the character's existing
idle, run, and jump clips side by side against the original mesh so the rest silhouette stays
unchanged.

## 4. Wire IK solvers cleanly

Choose the solver that matches the kinematic chain:

| Chain / task | Solver | Notes |
|---|---|---|
| Arms and legs (2-segment hinge + pole target) | `TwoBoneIkSolver` | Closed-form, predictable knee/elbow pole control |
| Foot grounding on slopes and stairs | `FootPlacementSolver` | Pelvis drop + ankle pitch alignment |
| Multi-bone chains (arms with clavicle, tentacles, whips) | `FabrikIkSolver` or `CcdIkSolver` | Add `IkJointConstraint` (`Hinge`, `Cone`) to prevent unnatural bends |
| Spines, tails, ribbons, and cables | `SplineIkSolver` | Smooth curve fit along control points |
| Head and torso gaze tracking | `LookAtIkSolver` | Apply after locomotion playback with angular clamps |

Attach runtime IK through `IkRig` and run `IkSystem` after `AnimationSystem` in the ECS schedule.
Reuse `IkPoseWorkspace` so per-frame IK solves allocate nothing.

## 5. Retarget clips and 3D pose landmarks

- **Clip-to-clip transfer:** Match both skeletons with `RigProfile.Humanoid` (or custom bone
  mappings) and transfer animations with `AnimationRetargeter`.
- **3D pose landmarks (motion capture / video landmarks):** Use `PoseLandmarkSolver` with
  `HumanoidLandmarkFrame` and `LandmarkSolveConfig`:
  - **Always set `targetForward`** to match the target character's bind-pose facing axis (for
    example `Vec3f(0f, 0f, -1f)` for `-Z`-facing rigs). A mismatched forward vector mirrors
    left/right chirality and flips knees and forward reaches backward.
  - **Share overhead lift with clavicles:** Tune `clavicleFollowWeight` (`0.28f` default; up to
    `~0.42f` on rigs with well-weighted clavicle rings) so overhead raises split rotation across
    clavicle and upper arm instead of folding one joint past `115°`.
  - **Keep upper-limb twist bounded:** Rely on `maxUpperLimbTwistRadians` so pole-plane alignment
    ramps smoothly instead of snapping shoulder roll near rest poses.

See [rigging-and-skinning-cookbook.md](references/rigging-and-skinning-cookbook.md) for worked
code examples across skinning modes, IK wiring, weight transfer, and retargeting.
