#!/usr/bin/env python3
"""Prepare Godot 4.6's Android Gradle template for a Meta Quest OpenXR build.

Adds the Khronos Android loader dependency and marks the launcher activity as
an immersive OpenXR / Meta Quest activity. Fails loudly if the template layout
or expected Godot Gradle structures are not found.
"""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path("android/build")
ANDROID_NS = "http://schemas.android.com/apk/res/android"
A = "{" + ANDROID_NS + "}"
ET.register_namespace("android", ANDROID_NS)


def matching_brace(source: str, opening: int) -> int:
    depth = 0
    quote = None
    escaped = False
    line_comment = False
    block_comment = False
    i = opening
    while i < len(source):
        ch = source[i]
        nxt = source[i + 1] if i + 1 < len(source) else ""
        if line_comment:
            if ch == "\n":
                line_comment = False
        elif block_comment:
            if ch == "*" and nxt == "/":
                block_comment = False
                i += 1
        elif quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
        elif ch == "/" and nxt == "/":
            line_comment = True
            i += 1
        elif ch == "/" and nxt == "*":
            block_comment = True
            i += 1
        elif ch in ("'", '"'):
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise RuntimeError("Unclosed Gradle block")


def ensure_block_line(source: str, block_name: str, line: str) -> str:
    match = re.search(r"\b" + re.escape(block_name) + r"\s*\{", source)
    if not match:
        raise RuntimeError(f"Could not find {block_name} {{}} block in Gradle file")
    opening = source.find("{", match.start())
    closing = matching_brace(source, opening)
    block = source[opening + 1:closing]
    if re.search(r"(?m)^\s*" + re.escape(line.split()[0]) + r"\b", block):
        return source
    return source[:closing] + "\n    " + line + "\n" + source[closing:]


def patch_gradle() -> Path:
    candidates = list(ROOT.rglob("*.gradle"))
    candidates = [p for p in candidates if p.is_file()]
    app_gradle = [p for p in candidates if p.as_posix().endswith("/app/build.gradle")]
    app_gradle += [p for p in candidates if p.name == "build.gradle" and p not in app_gradle]
    gradle_file = next((p for p in app_gradle if "com.android.application" in p.read_text(encoding="utf-8", errors="replace")), None)
    if gradle_file is None:
        raise RuntimeError("Could not find the Godot Android application build.gradle file")

    source = gradle_file.read_text(encoding="utf-8")
    dependency = "implementation 'org.khronos.openxr:openxr_loader_for_android:1.0.34'"
    dep_match = re.search(r"\bdependencies\s*\{", source)
    if dep_match:
        opening = source.find("{", dep_match.start())
        closing = matching_brace(source, opening)
        block = source[opening + 1:closing]
        if "org.khronos.openxr:openxr_loader_for_android" not in block:
            source = source[:closing] + "\n    " + dependency + "\n" + source[closing:]
    else:
        source += "\n\ndependencies {\n    " + dependency + "\n}\n"

    source = ensure_block_line(source, "android", "buildFeatures { prefab true }") if not re.search(r"\bbuildFeatures\s*\{", source) else source
    if re.search(r"\bbuildFeatures\s*\{", source):
        # Use the buildFeatures block, not the android block, for prefab support.
        source = ensure_block_line(source, "buildFeatures", "prefab true")
    gradle_file.write_text(source, encoding="utf-8")
    return gradle_file


def patch_manifest() -> Path:
    manifests = list(ROOT.rglob("AndroidManifest.xml"))
    if not manifests:
        raise RuntimeError("No AndroidManifest.xml found under android/build")
    preferred = [p for p in manifests if p.as_posix().endswith("/src/main/AndroidManifest.xml")]
    manifest = preferred[0] if preferred else manifests[0]

    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    tree = ET.parse(manifest, parser=parser)
    root = tree.getroot()
    application = root.find("application")
    if application is None:
        raise RuntimeError("Android manifest has no <application> element")

    launcher_activity = None
    launcher_filter = None
    for activity in application.findall("activity"):
        for intent_filter in activity.findall("intent-filter"):
            actions = {node.get(A + "name") for node in intent_filter.findall("action")}
            categories = {node.get(A + "name") for node in intent_filter.findall("category")}
            if "android.intent.action.MAIN" in actions and "android.intent.category.LAUNCHER" in categories:
                launcher_activity = activity
                launcher_filter = intent_filter
                break
        if launcher_activity is not None:
            break
    if launcher_activity is None or launcher_filter is None:
        raise RuntimeError("Could not find the MAIN/LAUNCHER Godot activity in AndroidManifest.xml")

    for category_name in (
        "org.khronos.openxr.intent.category.IMMERSIVE_HMD",
        "com.oculus.intent.category.VR",
    ):
        found = any(node.get(A + "name") == category_name for node in launcher_filter.findall("category"))
        if not found:
            ET.SubElement(launcher_filter, "category", {A + "name": category_name})

    launcher_activity.set(A + "screenOrientation", "landscape")
    launcher_activity.set(A + "launchMode", "singleTask")
    launcher_activity.set(A + "resizeableActivity", "false")
    launcher_activity.set(A + "theme", "@android:style/Theme.Black.NoTitleBar.Fullscreen")
    launcher_activity.set(A + "configChanges", "density|keyboard|keyboardHidden|navigation|orientation|screenLayout|screenSize|uiMode")
    launcher_activity.set(A + "exported", "true")

    meta = next((m for m in application.findall("meta-data") if m.get(A + "name") == "com.oculus.supportedDevices"), None)
    if meta is None:
        meta = ET.SubElement(application, "meta-data")
    meta.set(A + "name", "com.oculus.supportedDevices")
    meta.set(A + "value", "quest2")

    feature = next((f for f in root.findall("uses-feature") if f.get(A + "name") == "android.hardware.vr.headtracking"), None)
    if feature is None:
        feature = ET.Element("uses-feature")
        # uses-feature must appear before application.
        app_index = list(root).index(application)
        root.insert(app_index, feature)
    feature.set(A + "name", "android.hardware.vr.headtracking")
    feature.set(A + "required", "true")
    feature.set(A + "version", "1")

    try:
        ET.indent(tree, space="  ")
    except AttributeError:
        pass
    tree.write(manifest, encoding="utf-8", xml_declaration=True)
    return manifest


def main() -> None:
    if not ROOT.is_dir():
        raise RuntimeError(f"Godot Android template folder not found: {ROOT}")
    gradle_file = patch_gradle()
    manifest_file = patch_manifest()
    print(f"Prepared Gradle loader dependency: {gradle_file}")
    print(f"Prepared immersive Quest manifest: {manifest_file}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Quest Android preparation failed: {exc}", file=sys.stderr)
        raise
