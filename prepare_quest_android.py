#!/usr/bin/env python3
"""Mark Godot 4.6's launcher alias as a native immersive Meta Quest game.

Godot 4.6's Android manifest uses an <activity-alias> (.GodotAppLauncher)
for MAIN/LAUNCHER. The immersive category must be on that actual launcher
entry; adding it to the non-launcher .GodotApp activity alone does not make
Horizon OS launch the app as VR.
"""
from pathlib import Path
import os
import sys
import xml.etree.ElementTree as ET

ROOT = Path(os.environ.get("GODOT_ANDROID_TEMPLATE_ROOT", "android/build"))
ANDROID_NS = "http://schemas.android.com/apk/res/android"
A = "{" + ANDROID_NS + "}"
ET.register_namespace("android", ANDROID_NS)
ET.register_namespace("tools", "http://schemas.android.com/tools")

MAIN_ACTION = "android.intent.action.MAIN"
LAUNCHER_CATEGORY = "android.intent.category.LAUNCHER"
QUEST_VR_CATEGORY = "com.oculus.intent.category.VR"
OPENXR_HMD_CATEGORY = "org.khronos.openxr.intent.category.IMMERSIVE_HMD"


def find_main_launcher(application: ET.Element):
    """Return (launcher element, intent filter) for activity or activity-alias."""
    candidates = list(application.findall("activity")) + list(application.findall("activity-alias"))
    for component in candidates:
        for intent_filter in component.findall("intent-filter"):
            actions = {node.get(A + "name") for node in intent_filter.findall("action")}
            categories = {node.get(A + "name") for node in intent_filter.findall("category")}
            if MAIN_ACTION in actions and LAUNCHER_CATEGORY in categories:
                return component, intent_filter
    return None, None


def ensure_category(intent_filter: ET.Element, category_name: str) -> None:
    if not any(node.get(A + "name") == category_name for node in intent_filter.findall("category")):
        ET.SubElement(intent_filter, "category", {A + "name": category_name})


def patch_manifest() -> Path:
    manifests = sorted(ROOT.rglob("AndroidManifest.xml"))
    if not manifests:
        raise RuntimeError(f"No AndroidManifest.xml found under {ROOT}")

    # Prefer the application module manifest, rather than a library/test manifest.
    preferred = [p for p in manifests if p.as_posix().endswith("/app/src/main/AndroidManifest.xml")]
    if not preferred:
        preferred = [p for p in manifests if p.as_posix().endswith("/src/main/AndroidManifest.xml")]
    manifest = preferred[0] if preferred else manifests[0]

    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    tree = ET.parse(manifest, parser=parser)
    root = tree.getroot()
    application = root.find("application")
    if application is None:
        raise RuntimeError(f"Android manifest has no <application>: {manifest}")

    # The default Godot 4.6 Android template launches through an activity-alias.
    launcher, launcher_filter = find_main_launcher(application)
    if launcher is None or launcher_filter is None:
        # Include component names in the error to make future template changes diagnosable.
        names = [f"{node.tag}:{node.get(A + 'name')}" for node in list(application)
                 if node.tag in ("activity", "activity-alias")]
        raise RuntimeError(
            "Could not find the MAIN/LAUNCHER component in AndroidManifest.xml. "
            f"Found: {names}"
        )

    # Quest checks the launcher intent entry to decide whether to open a 2D panel
    # or an immersive VR activity. Keep Android's normal launcher category too.
    ensure_category(launcher_filter, QUEST_VR_CATEGORY)
    ensure_category(launcher_filter, OPENXR_HMD_CATEGORY)
    launcher.set(A + "exported", "true")

    # Apply immersive window settings to the real Godot activity. For an alias,
    # Android inherits the target activity's implementation and UI configuration.
    target_name = launcher.get(A + "targetActivity") if launcher.tag == "activity-alias" else launcher.get(A + "name")
    target_activity = None
    for node in application.findall("activity"):
        if node.get(A + "name") == target_name:
            target_activity = node
            break
    if target_activity is None:
        raise RuntimeError(
            f"Launcher {launcher.tag} targets {target_name!r}, but no matching <activity> exists."
        )

    target_activity.set(A + "screenOrientation", "landscape")
    target_activity.set(A + "launchMode", "singleTask")
    target_activity.set(A + "resizeableActivity", "false")
    target_activity.set(A + "theme", "@android:style/Theme.Black.NoTitleBar.Fullscreen")
    target_activity.set(
        A + "configChanges",
        "density|keyboard|keyboardHidden|navigation|orientation|screenLayout|screenSize|uiMode",
    )

    # Android/Quest should classify this package as a game and list Quest 2 support.
    application.set(A + "isGame", "true")
    application.set(A + "appCategory", "game")
    meta = next(
        (m for m in application.findall("meta-data")
         if m.get(A + "name") == "com.oculus.supportedDevices"),
        None,
    )
    if meta is None:
        meta = ET.SubElement(application, "meta-data")
    meta.set(A + "name", "com.oculus.supportedDevices")
    meta.set(A + "value", "quest2")

    feature = next(
        (f for f in root.findall("uses-feature")
         if f.get(A + "name") == "android.hardware.vr.headtracking"),
        None,
    )
    if feature is None:
        feature = ET.Element("uses-feature")
        root.insert(list(root).index(application), feature)
    feature.set(A + "name", "android.hardware.vr.headtracking")
    feature.set(A + "required", "true")
    feature.set(A + "version", "1")

    try:
        ET.indent(tree, space="  ")
    except AttributeError:
        pass
    tree.write(manifest, encoding="utf-8", xml_declaration=True)

    print(f"Quest immersive launcher: <{launcher.tag} android:name={launcher.get(A + 'name')!r}>")
    print(f"Quest target activity: {target_activity.get(A + 'name')!r}")
    print(f"Patched manifest: {manifest}")
    return manifest


def main() -> None:
    if not ROOT.is_dir():
        raise RuntimeError(f"Godot Android template folder not found: {ROOT}")
    patch_manifest()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Quest Android preparation failed: {exc}", file=sys.stderr)
        raise
