#!/usr/bin/env python3
"""The four plugin catalogs must list the same plugins.

Each vendored plugin's Cursor manifest declares its skills directory and, if
shipped, its agents directory. The plugin folder carries a MIT licence and a
README, so a copied plugin keeps both.
"""

import json
import posixpath
import shutil
import sys
import tempfile
from pathlib import Path

CATALOGS = (
    ".claude-plugin/marketplace.json",
    ".cursor-plugin/marketplace.json",
    ".grok-plugin/marketplace.json",
    "package.json",
)


def plugin_directory(source, skills_list):
    if not isinstance(source, str):
        return None, f"not a plugin path: {source!r}"
    parts = posixpath.normpath(source).split("/")
    if skills_list:
        if len(parts) != 3 or parts[0] != "plugins" or parts[2] != "skills" or not parts[1]:
            return None, f"not a plugin skills path: {source}"
    elif len(parts) != 2 or parts[0] != "plugins" or not parts[1]:
        return None, f"not a plugin path: {source}"
    return parts[1], None


def listed_plugins(catalog, data):
    if catalog == "package.json":
        skills = data.get("pi", {}).get("skills") if isinstance(data.get("pi"), dict) else None
        if not isinstance(skills, list):
            return None, "package.json has no pi.skills list"
        names = []
        for item in skills:
            name, error = plugin_directory(item, skills_list=True)
            if error:
                return None, f"package.json {error}"
            names.append(name)
        return names, None

    plugins = data.get("plugins")
    if not isinstance(plugins, list):
        return None, f"{catalog} has no plugins list"
    names = []
    for item in plugins:
        if not isinstance(item, dict):
            return None, f"{catalog} has a plugin entry that is not an object"
        source = item.get("source")
        if isinstance(source, dict):
            source = source.get("path")
        directory, error = plugin_directory(source, skills_list=False)
        if error:
            return None, f"{catalog} {error}"
        name = item.get("name")
        if name != directory:
            return None, f"{catalog} entry {name!r} points at plugins/{directory}"
        names.append(name)
    return names, None


def catalog_sets(root):
    found = {}
    errors = []
    for catalog in CATALOGS:
        path = Path(root) / catalog
        try:
            data = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{catalog}: {exc}")
            continue
        names, error = listed_plugins(catalog, data)
        if error:
            errors.append(error)
            continue
        if len(names) != len(set(names)):
            errors.append(f"{catalog} lists a plugin more than once")
            continue
        found[catalog] = set(names)
    if errors:
        return None, errors
    baseline = CATALOGS[0]
    for catalog in CATALOGS[1:]:
        if found[catalog] != found[baseline]:
            errors.append(
                f"catalog mismatch: {baseline} has {fmt(found[baseline])}; "
                f"{catalog} has {fmt(found[catalog])}"
            )
    return found[baseline], errors


def fmt(names):
    return ", ".join(sorted(names)) if names else "(empty)"


def copy_errors(root, plugins):
    errors = []
    for plugin in sorted(plugins):
        base = Path(root) / "plugins" / plugin
        manifest_path = base / ".cursor-plugin" / "plugin.json"
        try:
            manifest = json.loads(manifest_path.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"plugins/{plugin}/.cursor-plugin/plugin.json: {exc}")
            continue
        if manifest.get("skills") != "./skills/":
            errors.append(
                f'plugins/{plugin}/.cursor-plugin/plugin.json must declare "skills": "./skills/"'
            )
        if not (base / "skills").is_dir():
            errors.append(f"plugins/{plugin} is missing skills/")
        if (base / "agents").is_dir() and manifest.get("agents") != "./agents/":
            errors.append(
                f'plugins/{plugin}/.cursor-plugin/plugin.json must declare "agents": "./agents/"'
            )
        licence = base / "LICENSE"
        try:
            licence_text = licence.read_text()
        except OSError as exc:
            errors.append(f"plugins/{plugin}/LICENSE: {exc}")
        else:
            if not licence_text.startswith("MIT License\n"):
                errors.append(f"plugins/{plugin}/LICENSE is not the MIT licence")
        readme = base / "README.md"
        try:
            readme_text = readme.read_text()
        except OSError as exc:
            errors.append(f"plugins/{plugin}/README.md: {exc}")
        else:
            if not readme_text.startswith(f"# minime-{plugin}\n"):
                errors.append(f"plugins/{plugin}/README.md must start with '# minime-{plugin}'")
    return errors


def check_skills_only():
    with tempfile.TemporaryDirectory() as tmp:
        plugin = Path(tmp) / "plugins" / "fixture"
        (plugin / "skills").mkdir(parents=True)
        (plugin / ".cursor-plugin").mkdir()
        (plugin / ".cursor-plugin" / "plugin.json").write_text('{"skills": "./skills/"}\n')
        (plugin / "LICENSE").write_text("MIT License\n")
        (plugin / "README.md").write_text("# minime-fixture\n")
        errors = copy_errors(tmp, {"fixture"})
        if errors:
            sys.exit("skills-only fixture rejected:\n" + "\n".join(errors))
        (plugin / "agents").mkdir()
        errors = copy_errors(tmp, {"fixture"})
        expected = 'plugins/fixture/.cursor-plugin/plugin.json must declare "agents": "./agents/"'
        if errors != [expected]:
            sys.exit(f"agents fixture reported the wrong failure: {errors!r}")
    print("skills-only fixture accepted; missing agents declaration rejected")


def deliberate_mismatch(root):
    """Drop one pi skill from a copy of the catalogs and require that exact rejection."""
    live, live_errors = catalog_sets(root)
    if live_errors:
        return "deliberate mismatch needs matching catalogs"
    if not live:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for catalog in CATALOGS:
            dest = stage / catalog
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(Path(root) / catalog, dest)
        package = json.loads((stage / "package.json").read_text())
        skills = package["pi"]["skills"]
        if not skills:
            return "deliberate mismatch had no pi skill to drop"
        removed = skills.pop()
        plugin, path_error = plugin_directory(removed, skills_list=True)
        if path_error or plugin not in live:
            return f"deliberate mismatch could not drop {removed!r}: {path_error}"
        (stage / "package.json").write_text(json.dumps(package) + "\n")
        _plugins, errors = catalog_sets(stage)
        expected = (
            f"catalog mismatch: {CATALOGS[0]} has {fmt(live)}; "
            f"package.json has {fmt(live - {plugin})}"
        )
        text = "\n".join(errors)
        if text != expected:
            return f"deliberate mismatch reported the wrong failure:\n{text}\nexpected:\n{expected}"
        return text


def main():
    root = Path(__file__).resolve().parent.parent
    plugins, errors = catalog_sets(root)
    if plugins is not None:
        errors.extend(copy_errors(root, plugins))
    if errors:
        sys.exit("\n".join(errors))
    print(f"catalogs match: {fmt(plugins)}")
    check_skills_only()
    mismatch = deliberate_mismatch(root)
    if mismatch is None:
        return
    if not mismatch.startswith("catalog mismatch:"):
        sys.exit(mismatch)
    print("deliberate mismatch rejected:")
    print(mismatch)


if __name__ == "__main__":
    main()
