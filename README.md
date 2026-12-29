# Canopy Climb - Meta Quest OpenXR Starter

A small original forest movement test for Meta Quest, made with Godot 4.6 and OpenXR.

## Features
- OpenXR headset startup on Android.
- ARM64 Quest export preset.
- Tracked left and right grip-pose controllers.
- Procedural forest clearing with ground, trees, rocks, stepping pads, and a welcome sign.
- Early hand-contact push locomotion prototype with a capped horizontal speed.
- Desktop preview with WASD or arrow keys and mouse look.

## Build
The GitHub Actions workflow named Build Canopy Climb Quest OpenXR APK installs Godot 4.6, Android SDK platform tools, imports the project, exports a debug APK, verifies its ZIP structure and Android signature, and uploads the APK as an artifact.

This is an early prototype, not a finished Gorilla Tag clone. The movement needs comfort and controller testing on a physical headset. It has no multiplayer, cosmetics, menus, save system, or full avatar rig.

## Headset test
Install the workflow APK on a Quest 2 for a first smoke test. Confirm that the app launches in immersive stereo, the headset view tracks, and both controller poses appear. Test movement gently in a clear play area. Stop if uncomfortable.

The source project and build have not been physically tested on a headset by this repository workflow.