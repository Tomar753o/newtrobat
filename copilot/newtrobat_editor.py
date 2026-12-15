#!/usr/bin/env python3
"""JSON command interface for AI agents editing NewCatroid project archives."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import newtrobat_catalog as C  # noqa: E402
from newtrobat_core import (  # noqa: E402
    FormulaSyntaxError,
    Project,
    brick_title,
    child,
    child_text,
    make_brick,
    make_object,
    make_scene,
    make_script,
    make_variable,
    parse_formula_text,
    set_formula,
    validate,
)


CATALOG_PATH = Path(__file__).with_name("catalog.json")


class AgentRequestError(ValueError):
    """Request is incomplete, malformed, or refers to a missing project node."""


def _required_string(request: dict[str, Any], key: str) -> str:
    value = request.get(key)
    if not isinstance(value, str) or not value:
        raise AgentRequestError(f"'{key}' must be a non-empty string")
    return value


def _index(request: dict[str, Any], key: str, default: int = 0) -> int:
    value = request.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise AgentRequestError(f"'{key}' must be a non-negative integer")
    return value


def _item(items: list[ET.Element], index: int, kind: str) -> ET.Element:
    if index >= len(items):
        raise AgentRequestError(f"{kind} index out of range: {index}")
    return items[index]


def _scene_objects(project: Project, scene_index: int) -> list[ET.Element]:
    scene = _item(project.scenes(), scene_index, "scene")
    objects = child(scene, "objectList")
    return list(objects) if objects is not None else []


def _object_scripts(project: Project, scene_index: int, object_index: int) -> list[ET.Element]:
    obj = _item(_scene_objects(project, scene_index), object_index, "object")
    scripts = child(obj, "scriptList")
    return list(scripts) if scripts is not None else []


def _inspect(project: Project) -> dict[str, Any]:
    def inspect_objects(objects_node: ET.Element | None) -> list[dict[str, Any]]:
        objects = []
        for obj in objects_node if objects_node is not None else []:
            scripts_node = child(obj, "scriptList")
            scripts = []
            for script in scripts_node if scripts_node is not None else []:
                bricks_node = child(script, "brickList")
                scripts.append({
                    "type": script.get("type", script.tag),
                    "bricks": [
                        {"type": brick.get("type", brick.tag), "title": brick_title(brick.get("type", brick.tag))}
                        for brick in (bricks_node if bricks_node is not None else [])
                    ],
                })
            objects.append({
                "name": obj.get("name", ""),
                "type": obj.get("type", "Sprite"),
                "scripts": scripts,
            })
        return objects

    scenes = []
    for scene in project.scenes():
        objects_node = child(scene, "objectList")
        scenes.append({"name": child_text(scene, "name"), "objects": inspect_objects(objects_node)})
    legacy_objects_node = child(project.root, "objectList") if not scenes else None
    return {
        "path": str(project.path) if project.path else None,
        "name": child_text(child(project.root, "header"), "programName"),
        "layout": "legacy_flat" if legacy_objects_node is not None else "scene_based",
        "scenes": scenes,
        "objects_without_scenes": inspect_objects(legacy_objects_node),
        "files": sorted(project.files),
    }


def _catalog(kind: str, category: str | None = None, query: str | None = None) -> dict[str, Any]:
    if category is not None and not isinstance(category, str):
        raise AgentRequestError("'category' must be a string")
    if query is not None and not isinstance(query, str):
        raise AgentRequestError("'query' must be a string")
    try:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise AgentRequestError(f"Unable to read catalog: {error}") from error
    key_map = {
        "blocks": "blocks",
        "functions": "functions",
        "sensors": "sensors",
        "logic": "logic",
        "scripts": "scripts",
    }
    if kind not in key_map:
        raise AgentRequestError("'kind' must be one of: blocks, functions, sensors, logic, scripts")
    result = catalog[key_map[kind]]
    if kind == "blocks":
        if category:
            result = {name: block for name, block in result.items() if block.get("cat") == category}
        if query:
            q = query.casefold()
            result = {
                name: block for name, block in result.items()
                if q in name.casefold() or q in block.get("title", "").casefold()
                or q in block.get("purpose", "").casefold()
            }
    elif kind in ("functions", "sensors"):
        if category:
            result = [item for item in result if item["group"] == category]
        if query:
            q = query.casefold()
            result = [
                item for item in result
                if q in item["name"].casefold()
                or q in (item.get("description") or "").casefold()
            ]
    elif kind == "logic" and category:
        if category not in result:
            raise AgentRequestError("logic category must be 'operators' or 'control_blocks'")
        result = result[category]
    elif kind == "scripts" and query:
        q = query.casefold()
        result = [name for name in result if q in name.casefold()]
    return {"kind": kind, "category": category, "items": result}


def _find_category(brick_type: str, category: str, value: str, brick: ET.Element) -> None:
    fields = C.BRICK_FIELDS.get(brick_type, [])
    if category not in fields:
        raise AgentRequestError(
            f"Unknown formula category {category!r} for {brick_type}; valid categories: {', '.join(fields)}"
        )
    try:
        formula = parse_formula_text(value)
    except FormulaSyntaxError as error:
        raise AgentRequestError(f"Invalid formula {value!r}: {error}") from error
    set_formula(brick, category, formula)


def _create_clicker(request: dict[str, Any]) -> dict[str, Any]:
    path = Path(_required_string(request, "path"))
    name = request.get("name", "Кликер")
    scene_name = request.get("scene", "Сцена")
    variable_name = request.get("variable", "Клики")
    if not all(isinstance(value, str) and value for value in (name, scene_name, variable_name)):
        raise AgentRequestError("'name', 'scene' and 'variable' must be non-empty strings")

    project = Project.new(name=name, scene=scene_name)
    scene = _item(project.scenes(), 0, "scene")
    objects = child(scene, "objectList")
    if objects is None or not len(objects):
        raise AgentRequestError("New project has no default background object")
    background = objects[0]
    scripts = child(background, "scriptList")
    if scripts is None:
        scripts = ET.SubElement(background, "scriptList")

    def add_counter_brick(
        brick_list: ET.Element,
        brick_type: str,
        formulas: dict[str, str],
        variable: ET.Element,
        groups: dict[ET.Element, list[ET.Element]],
    ) -> None:
        brick = make_brick(brick_type)
        for category, expression in formulas.items():
            _find_category(brick_type, category, expression, brick)
        reference = ET.Element("userVariable", {"reference": "."})
        insert_at = 0
        for index, field in enumerate(brick):
            if field.tag in ("brickId", "commentedOut", "formulaList"):
                insert_at = index + 1
        brick.insert(insert_at, reference)
        brick_list.append(brick)
        groups.setdefault(variable, []).append(reference)

    try:
        with project.edit() as groups:
            variable = make_variable(variable_name)
            variables = child(project.root, "programVariableList")
            if variables is None:
                variables = ET.SubElement(project.root, "programVariableList")
            variables.append(variable)

            start_script = make_script("StartScript")
            scripts.append(start_script)
            start_bricks = child(start_script, "brickList")
            add_counter_brick(start_bricks, "SetVariableBrick", {"VARIABLE": "0"}, variable, groups)
            add_counter_brick(
                start_bricks,
                "ShowTextColorSizeAlignmentBrick",
                {
                    "X_POSITION": "100",
                    "Y_POSITION": "200",
                    "SIZE": "120",
                    "COLOR": '"#FF0000"',
                },
                variable,
                groups,
            )

            touch_script = make_script("WhenTouchDownScript")
            scripts.append(touch_script)
            touch_bricks = child(touch_script, "brickList")
            add_counter_brick(touch_bricks, "ChangeVariableBrick", {"VARIABLE_CHANGE": "1"}, variable, groups)
        project.save(str(path), backup=False)
    except (FormulaSyntaxError, OSError, ValueError, KeyError) as error:
        raise AgentRequestError(f"Unable to create clicker: {error}") from error
    return _inspect(project)


def _edit(request: dict[str, Any]) -> dict[str, Any]:
    action = _required_string(request, "action")
    path = Path(_required_string(request, "path"))
    try:
        project = Project.open(str(path))
    except (OSError, ValueError, ET.ParseError, zipfile.BadZipFile) as error:
        raise AgentRequestError(f"Unable to open project: {error}") from error

    try:
        with project.edit():
            if action == "set_name":
                header = child(project.root, "header")
                name = child(header, "programName") if header is not None else None
                if name is None:
                    raise AgentRequestError("Project has no header/programName")
                name.text = _required_string(request, "name")
            elif action == "add_scene":
                scenes_node = child(project.root, "scenes")
                if scenes_node is None:
                    raise AgentRequestError("Project has no scenes element")
                scenes_node.append(make_scene(_required_string(request, "name")))
            elif action == "add_object":
                scene = _item(project.scenes(), _index(request, "scene_index"), "scene")
                objects = child(scene, "objectList")
                if objects is None:
                    objects = ET.SubElement(scene, "objectList")
                objects.append(make_object(_required_string(request, "name")))
            elif action == "add_script":
                obj = _item(
                    _scene_objects(project, _index(request, "scene_index")),
                    _index(request, "object_index"),
                    "object",
                )
                scripts = child(obj, "scriptList")
                if scripts is None:
                    scripts = ET.SubElement(obj, "scriptList")
                script_type = _required_string(request, "type")
                if script_type not in C.SCRIPTS:
                    raise AgentRequestError(f"Unknown script type: {script_type}")
                scripts.append(make_script(script_type))
            elif action == "add_brick":
                script = _item(
                    _object_scripts(
                        project,
                        _index(request, "scene_index"),
                        _index(request, "object_index"),
                    ),
                    _index(request, "script_index"),
                    "script",
                )
                brick_type = _required_string(request, "type")
                if brick_type not in C.BLOCKS or brick_type in C.HEADER_BRICKS:
                    raise AgentRequestError(f"Unknown executable brick type: {brick_type}")
                brick = make_brick(brick_type)
                formulas = request.get("formulas", {})
                if not isinstance(formulas, dict):
                    raise AgentRequestError("'formulas' must be an object mapping field names to expressions")
                for category, expression in formulas.items():
                    if not isinstance(category, str) or not isinstance(expression, str):
                        raise AgentRequestError("Formula fields and expressions must be strings")
                    _find_category(brick_type, category, expression, brick)
                bricks = child(script, "brickList")
                if bricks is None:
                    bricks = ET.SubElement(script, "brickList")
                bricks.append(brick)
            elif action == "set_formula":
                script = _item(
                    _object_scripts(
                        project,
                        _index(request, "scene_index"),
                        _index(request, "object_index"),
                    ),
                    _index(request, "script_index"),
                    "script",
                )
                bricks_node = child(script, "brickList")
                bricks = list(bricks_node) if bricks_node is not None else []
                brick = _item(bricks, _index(request, "brick_index"), "brick")
                brick_type = brick.get("type", brick.tag)
                _find_category(
                    brick_type,
                    _required_string(request, "category"),
                    _required_string(request, "expression"),
                    brick,
                )
            elif action == "delete_object":
                scene = _item(project.scenes(), _index(request, "scene_index"), "scene")
                objects = child(scene, "objectList")
                if objects is None:
                    raise AgentRequestError("Scene has no objectList")
                objects.remove(_item(list(objects), _index(request, "object_index"), "object"))
            else:
                raise AgentRequestError(f"Unsupported editing action: {action}")
        project.save(str(path), backup=False)
        return _inspect(project)
    except AgentRequestError:
        raise
    except (ValueError, KeyError, IndexError, OSError) as error:
        raise AgentRequestError(str(error)) from error


def execute_request(request: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(request, dict):
        raise AgentRequestError("JSON request must be an object")
    action = _required_string(request, "action")
    if action == "catalog":
        return _catalog(
            _required_string(request, "kind"),
            request.get("category"),
            request.get("query"),
        )
    if action == "create":
        path = Path(_required_string(request, "path"))
        name = request.get("name", "Новый проект")
        scene_name = request.get("scene", "Сцена")
        if not isinstance(name, str) or not isinstance(scene_name, str):
            raise AgentRequestError("'name' and 'scene' must be strings")
        project = Project.new(name=name, scene=scene_name)
        project.save(str(path), backup=False)
        return _inspect(project)
    if action == "create_clicker":
        return _create_clicker(request)
    path_value = request.get("path")
    if not isinstance(path_value, str) or not path_value:
        raise AgentRequestError("'path' is required")
    try:
        project = Project.open(path_value)
    except (OSError, ValueError, ET.ParseError, zipfile.BadZipFile) as error:
        raise AgentRequestError(f"Unable to open project: {error}") from error
    try:
        if action == "inspect":
            return _inspect(project)
        if action == "validate":
            issues = [
                {"level": level, "element": element.tag, "message": message}
                for level, element, message in validate(project)
            ]
            return {"valid": not any(issue["level"] == "ОШИБКА" for issue in issues), "issues": issues}
        if action == "xml":
            return {"xml": project.to_xml_bytes().decode("utf-8")}
    finally:
        # Project.open does not hold external handles; the object is used only
        # for this request and no mutable archive data escapes.
        del project
    return _edit(request)


def main() -> int:
    parser = argparse.ArgumentParser(description="JSON API for NewCatroid project editing")
    parser.add_argument("--json", action="store_true", help="Read one JSON request from stdin")
    parser.add_argument("project", nargs="?", help="Inspect a project and print JSON")
    args = parser.parse_args()
    try:
        if args.json:
            request = json.load(sys.stdin)
        elif args.project:
            request = {"action": "inspect", "path": args.project}
        else:
            parser.error("provide --json or a project path")
            return 2
        result = execute_request(request)
        print(json.dumps({"ok": True, "result": result}, ensure_ascii=False))
        return 0
    except (json.JSONDecodeError, OSError, AgentRequestError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
