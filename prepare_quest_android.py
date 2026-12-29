#!/usr/bin/env python3
"""Configure the real Godot activity as the native immersive Meta Quest launcher."""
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
DEFAULT_CATEGORY = "android.intent.category.DEFAULT"
LAUNCHER_CATEGORY = "android.intent.category.LAUNCHER"
QUEST_VR_CATEGORY = "com.oculus.intent.category.VR"
OPENXR_HMD_CATEGORY = "org.khronos.openxr.intent.category.IMMERSIVE_HMD"


def ensure_category(intent_filter: ET.Element, category_name: str) -> None:
    if not any(node.get(A + "name") == category_name for node in intent_filter.findall("category")):
        ET.SubElement(intent_filter, "category", {A + "name": category_name})


def patch_manifest() -> Path:
    manifests = sorted(ROOT.rglob("AndroidManifest.xml"))
    if not manifests:
        raise RuntimeError(f"No AndroidManifest.xml found under {ROOT}")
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

    # Godot 4.6's template places MAIN/LAUNCHER on an activity-alias.
    # Resolve its target, then make the actual Godot Activity the sole launcher.
    aliases = application.findall("activity-alias")
    target_name = None
    launcher_alias = None
    for alias in aliases:
        for intent_filter in alias.findall("intent-filter"):
            actions = {node.get(A + "name") for node in intent_filter.findall("action")}
            categories = {node.get(A + "name") for node in intent_filter.findall("category")}
            if MAIN_ACTION in actions and LAUNCHER_CATEGORY in categories:
                launcher_alias = alias
                target_name = alias.get(A + "targetActivity")
                break
        if launcher_alias is not None:
            break

    activities = application.findall("activity")
    target_activity = next(
        (node for node in activities if node.get(A + "name") == target_name),
        None,
    ) if target_name else None

    if target_activity is None:
        # Support templates where the real activity is already the launcher.
        for activity in activities:
            for intent_filter in activity.findall("intent-filter"):
                actions = {node.get(A + "name") for node in intent_filter.findall("action")}
                if MAIN_ACTION in actions:
                    target_activity = activity
                    break
            if target_activity is not None:
                break

    if target_activity is None:
        names = [f"{node.tag}:{node.get(A + 'name')}" for node in list(application)
                 if node.tag in ("activity", "activity-alias")]
        raise RuntimeError(f"Could not find the real Godot MAIN activity. Found: {names}")

    # Keep any explicit label/icon from the alias when promoting its target.
    if launcher_alias is not None:
        for attr in ("label", "icon", "roundIcon", "enabled"):
            if launcher_alias.get(A + attr) is not None and target_activity.get(A + attr) is None:
                target_activity.set(A + attr, launcher_alias.get(A + attr))

    main_filter = None
    for intent_filter in target_activity.findall("intent-filter"):
        actions = {node.get(A + "name") for node in intent_filter.findall("action")}
        if MAIN_ACTION in actions:
            main_filter = intent_filter
            break
    if main_filter is None:
        main_filter = ET.SubElement(target_activity, "intent-filter")
        ET.SubElement(main_filter, "action", {A + "name": MAIN_ACTION})

    # Meta requires the VR category on the actual exported Activity's launcher filter.
    ensure_category(main_filter, DEFAULT_CATEGORY)
    ensure_category(main_filter, LAUNCHER_CATEGORY)
    ensure_category(main_filter, QUEST_VR_CATEGORY)
    ensure_category(main_filter, OPENXR_HMD_CATEGORY)

    target_activity.set(A + "exported", "true")
    target_activity.set(A + "screenOrientation", "landscape")
    target_activity.set(A + "launchMode", "singleTask")
    target_activity.set(A + "resizeableActivity", "false")
    target_activity.set(A + "excludeFromRecents", "true")
    target_activity.set(A + "theme", "@android:style/Theme.Black.NoTitleBar.Fullscreen")
    target_activity.set(
        A + "configChanges",
        "density|keyboard|keyboardHidden|navigation|orientation|screenLayout|screenSize|uiMode",
    )

    # The alias is no longer needed: the real Godot Activity is now the sole launcher.
    if launcher_alias is not None:
        application.remove(launcher_alias)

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
    print(f"Quest immersive Activity: {target_activity.get(A + 'name')!r}")
    print(f"Quest VR launcher category added: {QUEST_VR_CATEGORY}")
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
