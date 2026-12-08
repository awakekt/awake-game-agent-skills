# Rigging, Skinning & Retargeting Cookbook

Worked recipes for `:awake:core:animation`, `:awake:core:geometry`, and `:awake:scene:scene3d`.

## 1. Opt into Dual-Quaternion Skinning per character

`SkinnedPose.skinningMode` defaults to `SkinningMode.Linear`. Opt into DQS only on entities where
axial twist volume preservation outweighs overhead hinge-bend bulge:

```kotlin
val pose = SkinnedPose(FloatArray(skin.joints.size * 16)).apply {
    // Default is SkinningMode.Linear; switch per character when twist collapse appears.
    skinningMode = SkinningMode.DualQuaternion
}
world.add(entity, pose)
```

For custom systems writing joint palettes directly (0 B/frame):

```kotlin
// 16 floats/joint (LBS or DQS-in-matrix-slot for Awake skinned shaders)
animationPose.jointPalette(skin, reusableMatrixPalette, SkinningMode.DualQuaternion)

// Compact 8 floats/joint (32 B/joint) for CPU skinning or network/physics consumers
animationPose.dualQuaternionPalette(skin, reusableDqPalette)
```

## 2. Auto-skin unrigged armor or clothing from a body mesh

Use `transferSkinWeights` with `SkinWeightTransferConfig` to upgrade a static
`PositionNormalColorUv` equipment mesh to `PositionNormalColorUvSkin`:

```kotlin
val riggedArmor = staticArmorMesh.transferSkinWeights(
    reference = riggedBodyMesh,
    config = SkinWeightTransferConfig(
        smoothingIterations = 2,
        smoothingStrength = 0.45f,
    ),
)
```

For low-poly stylized bare meshes that already have proper clavicle rings, keep smoothing tight
(`iterations = 1`, `strength = 0.45f`) so shoulder weights only blend across adjacent bone rings
(`Spine <-> Clavicle` and `Clavicle <-> UpperArm`) without leaking onto the chest.

## 3. Solve 3D pose landmarks without chirality flips or shoulder strain

Always align `targetForward` with the character's bind-pose facing direction, and let topology
clavicle follow-through share overhead arm elevation:

```kotlin
val profileMatch = skeleton.matchProfile(RigProfile.Humanoid)
val solver = PoseLandmarkSolver(
    skeleton = skeleton,
    match = profileMatch,
    config = LandmarkSolveConfig(
        targetForward = Vec3f(0f, 0f, -1f), // Match the character's bind-pose facing axis.
        clavicleFollowWeight = 0.35f,       // Shares overhead arm lift across clavicle + upper arm.
        maxUpperLimbTwistRadians = 0.85f,   // Prevents sudden shoulder/hip roll snaps.
    ),
)

val yawAlign = solver.computeInitialYawAlignment(firstFrame)
val clip = solver.buildClip(
    name = "mocap_wave",
    frames = capturedFrames,
    yawAlignmentRadians = yawAlign,
)
```

## 4. Validate and debug a skinned rig in a live scene

Turn on skeleton lines, joint-weight paint, and wireframe together to spot broken or asymmetric
bone assignments in one frame:

```kotlin
val problems = skeleton.validate(skin)
if (problems.isNotEmpty()) {
    RigHealer.normalizeSkinWeights(jointIndices, jointWeights, skin.joints.size)
}

world.debugSettings().apply {
    showSkeleton = true
    showWireframe = true
    renderDebugView = RenderDebugView.SelectedJointWeight
    renderDebugLayer = clavicleJointIndex // Compare L vs R clavicle coverage directly.
}
```
