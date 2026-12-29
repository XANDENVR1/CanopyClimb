#!/usr/bin/env python3
"""Patch all Godot Android source-set manifests for an immersive Quest launcher."""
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


def has_main_launcher(alias: ET.Element) -> bool:
    for intent_filter in alias.findall("intent-filter"):
        actions = {node.get(A + "name") for node in intent_filter.findall("action")}
        categories = {node.get(A + "name") for node in intent_filter.findall("category")}
        if MAIN_ACTION in actions and LAUNCHER_CATEGORY in categories:
            return True
    return False


def patch_one_manifest(manifest: Path) -> bool:
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    tree = ET.parse(manifest, parser=parser)
    root = tree.getroot()
    application = root.find("application")
    if application is None:
        return False

    aliases = application.findall("activity-alias")
    launcher_alias = next((a for a in aliases if has_main_launcher(a)), None)
    target_name = launcher_alias.get(A + "targetActivity") if launcher_alias is not None else None

    activities = application.findall("activity")
    target_activity = next(
        (node for node in activities if target_name and node.get(A + "name") == target_name),
        None,
    )
    if target_activity is None:
        # In a source-set overlay the alias can refer to an Activity in src/main.
        # Patch the Activity when present; otherwise remove the overlay alias so
        # the patched real Activity from src/main remains the only launcher.
        for activity in activities:
            if any(
                MAIN_ACTION in {a.get(A + "name") for a in intent.findall("action")}
                for intent in activity.findall("intent-filter")
            ):
                target_activity = activity
                break

    if target_activity is not None:
        main_filter = next(
            (
                intent
                for intent in target_activity.findall("intent-filter")
                if MAIN_ACTION in {a.get(A + "name") for a in intent.findall("action")}
            ),
            None,
        )
        if main_filter is None:
            main_filter = ET.SubElement(target_activity, "intent-filter")
            ET.SubElement(main_filter, "action", {A + "name": MAIN_ACTION})

        for category in (
            DEFAULT_CATEGORY,
            LAUNCHER_CATEGORY,
            QUEST_VR_CATEGORY,
            OPENXR_HMD_CATEGORY,
        ):
            ensure_category(main_filter, category)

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
        print(f"Quest immersive Activity: {target_activity.get(A + 'name')!r} in {manifest}")
    elif launcher_alias is None:
        # This source-set manifest has no launcher declaration to override.
        return False

    if launcher_alias is not None:
        application.remove(launcher_alias)
        print(f"Removed overriding launcher alias from {manifest}")

    application.set(A + "isGame", "true")
    application.set(A + "appCategory", "game")
    meta = next(
        (
            item
            for item in application.findall("meta-data")
            if item.get(A + "name") == "com.oculus.supportedDevices"
        ),
        None,
    )
    if meta is None:
        meta = ET.SubElement(application, "meta-data")
    meta.set(A + "name", "com.oculus.supportedDevices")
    meta.set(A + "value", "quest2")

    feature = next(
        (
            item
            for item in root.findall("uses-feature")
            if item.get(A + "name") == "android.hardware.vr.headtracking"
        ),
        None,
    )
    if feature is None:
        feature = ET.Element("uses-feature")
        insert_at = list(root).index(application)
        root.insert(insert_at, feature)
    feature.set(A + "name", "android.hardware.vr.headtracking")
    feature.set(A + "required", "true")
    feature.set(A + "version", "1")

    try:
        ET.indent(tree, space="  ")
    except AttributeError:
        pass
    tree.write(manifest, encoding="utf-8", xml_declaration=True)
    return True


def main() -> None:
    if not ROOT.is_dir():
        raise RuntimeError(f"Godot Android template folder not found: {ROOT}")

    # Godot generates src/debug after its first export. It can override
    # src/main at manifest-merge time, so patch every source-set manifest.
    manifests = sorted(
        path
        for path in ROOT.rglob("AndroidManifest.xml")
        if path.parent.parent.name == "src"
    )
    if not manifests:
        manifests = sorted(ROOT.rglob("AndroidManifest.xml"))
    if not manifests:
        raise RuntimeError(f"No AndroidManifest.xml found under {ROOT}")

    patched = []
    for manifest in manifests:
        if patch_one_manifest(manifest):
            patched.append(manifest)
    if not patched:
        raise RuntimeError(f"No Android source-set manifest could be patched under {ROOT}")

    print(f"Quest VR launcher category added: {QUEST_VR_CATEGORY}")
    for manifest in patched:
        print(f"Patched manifest: {manifest}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Quest Android preparation failed: {exc}", file=sys.stderr)
        raise
