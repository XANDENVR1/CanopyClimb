# Meta Quest immersive launch

Canopy Climb is a native Android game package built with Godot 4.6 and OpenXR. Android still installs games as APK packages, but the Quest launcher must classify the entry point as immersive VR.

Godot 4.6's Android template uses `GodotAppLauncher` as an `activity-alias` for the `GodotApp` activity. The `com.oculus.intent.category.VR` category must therefore be applied to the launcher's MAIN/LAUNCHER intent filter, not only to the target activity.

The build workflow prepares the official Godot Android Gradle template, updates that launcher alias, and checks the merged APK manifest for the Quest VR category, Khronos immersive HMD category, Quest 2 device metadata, Android game classification, and ARM64 native code.

Godot 4.6 includes the Khronos OpenXR loader for Android. A successful APK build and manifest check still do not replace testing on an actual Quest headset.
