import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from newtrobat_editor import AgentRequestError, execute_request


class CopilotEditorTests(unittest.TestCase):
    def test_catalog_separates_logic_functions_and_sensors(self) -> None:
        logic = execute_request({"action": "catalog", "kind": "logic", "category": "operators"})
        functions = execute_request({"action": "catalog", "kind": "functions", "query": "SIN"})
        sensors = execute_request({"action": "catalog", "kind": "sensors", "category": "date_time"})
        self.assertEqual(logic["items"][0]["name"], "LOGICAL_OR")
        self.assertTrue(logic["items"][0]["logical"])
        self.assertTrue(any(item["name"] == "SIN" for item in functions["items"]))
        self.assertTrue(any(item["name"] == "DATE_YEAR" for item in sensors["items"]))

    def test_agent_edits_and_validates_project(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "agent.newtrobat")
            execute_request({"action": "create", "path": path, "name": "Agent project"})
            execute_request({"action": "add_object", "path": path, "name": "Sprite"})
            execute_request({
                "action": "add_script",
                "path": path,
                "scene_index": 0,
                "object_index": 1,
                "type": "StartScript",
            })
            result = execute_request({
                "action": "add_brick",
                "path": path,
                "scene_index": 0,
                "object_index": 1,
                "script_index": 0,
                "type": "WaitBrick",
                "formulas": {"TIME_TO_WAIT_IN_SECONDS": "1 + 2"},
            })
            self.assertEqual(result["name"], "Agent project")
            self.assertEqual(result["scenes"][0]["objects"][1]["scripts"][0]["bricks"][0]["type"], "WaitBrick")
            self.assertTrue(execute_request({"action": "validate", "path": path})["valid"])

    def test_create_clicker_builds_valid_tap_counter(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "clicker.newtrobat")
            result = execute_request({
                "action": "create_clicker",
                "path": path,
                "name": "Кликер",
                "variable": "Клики",
            })
            self.assertEqual(result["name"], "Кликер")
            self.assertEqual(result["scenes"][0]["objects"][0]["scripts"][0]["type"], "StartScript")
            self.assertEqual(
                [brick["type"] for brick in result["scenes"][0]["objects"][0]["scripts"][0]["bricks"]],
                ["SetVariableBrick", "ShowTextColorSizeAlignmentBrick"],
            )
            self.assertEqual(
                result["scenes"][0]["objects"][0]["scripts"][1]["type"],
                "WhenTouchDownScript",
            )
            self.assertEqual(
                result["scenes"][0]["objects"][0]["scripts"][1]["bricks"][0]["type"],
                "ChangeVariableBrick",
            )
            self.assertTrue(execute_request({"action": "validate", "path": path})["valid"])
            with zipfile.ZipFile(path) as archive:
                root = ET.fromstring(archive.read("code.xml"))
            display_brick = root.find(".//brick[@type='ShowTextColorSizeAlignmentBrick']")
            self.assertIsNotNone(display_brick)
            self.assertEqual(
                {formula.get("category") for formula in display_brick.findall("./formulaList/formula")},
                {"X_POSITION", "Y_POSITION", "SIZE", "COLOR"},
            )
            self.assertIsNotNone(display_brick.find("userVariable"))

    def test_json_command_line(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "cli.newtrobat")
            request = {"action": "create", "path": path, "name": "CLI project"}
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("newtrobat_editor.py")), "--json"],
                input=json.dumps(request),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            response = json.loads(result.stdout)
            self.assertTrue(response["ok"])
            self.assertEqual(response["result"]["name"], "CLI project")

    def test_invalid_archive_returns_agent_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "invalid.newtrobat"
            path.write_bytes(b"not a zip archive")
            with self.assertRaisesRegex(AgentRequestError, "Unable to open project"):
                execute_request({"action": "inspect", "path": str(path)})

    def test_catalog_rejects_non_string_filters(self) -> None:
        with self.assertRaisesRegex(AgentRequestError, "'query' must be a string"):
            execute_request({"action": "catalog", "kind": "functions", "query": 3})

    def test_inspect_identifies_legacy_flat_projects(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "legacy.catrobat"
            xml = (
                "<program><header><programName>Legacy</programName></header>"
                '<objectList><object type="Sprite" name="Old"><scriptList/></object></objectList>'
                "</program>"
            )
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("code.xml", xml)
            result = execute_request({"action": "inspect", "path": str(path)})
            self.assertEqual(result["layout"], "legacy_flat")
            self.assertEqual(result["objects_without_scenes"][0]["name"], "Old")


if __name__ == "__main__":
    unittest.main()
