#!/usr/bin/env python3
"""Export the maintained NewCatroid catalog as a portable JSON document."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import newtrobat_catalog as source  # noqa: E402


OBJECT_PROPERTIES = {
    "OBJECT_X", "OBJECT_Y", "OBJECT_TRANSPARENCY", "OBJECT_BRIGHTNESS", "OBJECT_COLOR",
    "OBJECT_SIZE", "OBJECT_WIDTH", "OBJECT_HEIGHT", "WIDTH", "HEIGHT", "MOTION_DIRECTION",
    "LOOK_DIRECTION", "OBJECT_LAYER", "OBJECT_DISTANCE_TO", "OBJECT_NAME", "COLLIDES_WITH_EDGE",
    "COLLIDES_WITH_FINGER", "OBJECT_X_VELOCITY", "OBJECT_Y_VELOCITY", "OBJECT_ANGULAR_VELOCITY",
    "OBJECT_LOOK_NUMBER", "OBJECT_LOOK_WIDTH", "OBJECT_LOOK_HEIGHT", "OBJECT_LOOK_NAME",
    "OBJECT_NUMBER_OF_LOOKS", "OBJECT_BACKGROUND_NUMBER", "OBJECT_BACKGROUND_NAME",
    "NFC_TAG_ID", "NFC_TAG_MESSAGE",
}

BOOLEAN_SENSORS = {
    "FACE_DETECTED", "SECOND_FACE_DETECTED", "DRONE_FLYING", "DRONE_INITIALIZED",
    "DRONE_USB_ACTIVE", "DRONE_CAMERA_READY", "DRONE_RECORDING", "DRONE_RECORD_READY",
    "GAMEPAD_RIGHT_PRESSED", "GAMEPAD_LEFT_PRESSED", "GAMEPAD_DOWN_PRESSED",
    "GAMEPAD_UP_PRESSED", "GAMEPAD_B_PRESSED", "GAMEPAD_A_PRESSED", "FINGER_TOUCHED",
    "COLLIDES_WITH_FINGER", "COLLIDES_WITH_EDGE", "NFC_IS_WRITABLE",
}

SENSOR_GROUPS = (
    (("X_ACCELERATION", "Y_ACCELERATION", "Z_ACCELERATION", "INCLINATION", "COMPASS"), "orientation"),
    (("LATITUDE", "LONGITUDE", "ALTITUDE", "LOCATION_ACCURACY"), "location"),
    (("DATE_", "TIME_", "TIMER"), "date_time"),
    (("FACE_", "SECOND_FACE_", "HEAD_", "NECK_", "NOSE_", "EYE_", "EAR_", "MOUTH_", "SHOULDER_", "ELBOW_", "WRIST_", "PINKY_", "INDEX_", "THUMB_", "HIP_", "KNEE_", "ANKLE_", "HEEL_", "FOOT_"), "vision_pose"),
    (("TEXT_",), "text_recognition"),
    (("GAMEPAD_",), "gamepad"),
    (("DRONE_",), "drone"),
    (("NXT_", "EV3_"), "lego"),
    (("PHIRO_",), "phiro"),
    (("NFC_",), "nfc"),
    (("MOUSE_", "KEYBOARD_"), "mouse_keyboard"),
    (("FINGER_", "LAST_FINGER_", "NUMBER_CURRENT_TOUCHES"), "touch"),
    (("LOUDNESS", "MICRO"), "audio"),
    (("OBJECT_", "COLLIDES_"), "object"),
    (("STAGE_", "WIDTH", "HEIGHT", "FPS", "ARCH", "BATTARY", "IP", "PORT", "FREQ", "INTERNET", "USER_LANGUAGE", "SPEECH_RECOGNITION_LANGUAGE"), "system"),
)

FUNCTION_GROUPS = {
    "math": {"ABS", "ARCCOS", "ARCSIN", "ARCTAN", "ARCTAN2", "CEIL", "COS", "DELTA", "DISTAN", "EXP", "FLOOR", "LN", "LOG", "MAX", "MIN", "MOD", "PI", "POWER", "RAND", "ROUND", "ROUNDTO", "SIN", "SQRT", "TAN", "CLAMP", "TRUE", "FALSE", "TO_DEC", "TO_HEX"},
    "strings": {"CHAR_TO_UNICODE", "CONTAINS_STR", "JOIN", "JOIN3", "JOINNUMBER", "LENGTH", "LETTER", "LOWER", "REGEX", "REPEAT", "REPLACE", "REVERSE", "RANDOM_STR", "SUBTEXT", "UNESCAPE_UTF", "UNICODE_TO_CHAR", "UPPER"},
    "lists": {"CONNECT", "CONTAINS", "FIND", "FLATTEN", "INDEX_OF_ITEM", "INTERSECT_LIST", "LIST_ITEM", "NUMBER_OF_ITEMS"},
    "variables": {"VAR", "VARNAME", "VARVALUE"},
    "tables": {"TABLE_ELEMENT", "TABLE_JOIN", "TABLE_X", "TABLE_Y"},
    "json": {"JSON_GET", "JSON_IS_VALID", "JSON_SET"},
    "files": {"ALL_FILES", "FILE", "FILES_PATH", "FILE_LAST_MODIFIED", "FILE_MD5", "FILE_SHA256", "FILE_SIZE", "FILE_TO_BASE64", "IMAGE_HEIGHT", "IMAGE_WIDTH", "MEDIA_DURATION", "READ_FILE"},
    "network": {"HTTP_RESPONSE_CODE", "HTTP_RESPONSE_HEADER", "HTTP_RESPONSE_TEXT", "MQTT_MESSAGE"},
    "tensor": {"PT_ARGMAX", "PT_DUMP", "PT_SAMPLE", "PT_SHAPE", "PT_TOTALSIZE", "PT_VALUE", "PT_VALUEND"},
    "fast2d": {name for name in source.FUNCTIONS if name.startswith("F2D_")},
    "3d": {name for name in source.FUNCTIONS if name.startswith(("GET_3D_", "GET_CAMERA_", "GET_RAY_", "RAY_", "VOXEL_"))} | {"GET_ANGLE", "GET_DIRECTION_X", "GET_DIRECTION_Y"},
    "touch_collision": {"COLLIDES_WITH_COLOR", "COLOR_AT_XY", "COLOR_EQUALS_COLOR", "COLOR_TOUCHES_COLOR", "COLLISION_LIST", "ID_OF_DETECTED_OBJECT", "IS_MOUSE_BUTTON_DOWN", "MULTI_FINGER_TOUCHED", "MULTI_FINGER_X", "MULTI_FINGER_Y", "OBJECT_INTERSECTS_OBJECT", "OBJECT_TOUCHES_OBJECT", "OBJECT_WITH_ID_VISIBLE", "TOUCHES_OBJECT_BY_NAME"},
    "camera_view": {"CAMERA_ROTATION", "CAMERA_X", "CAMERA_Y", "CAMERA_ZOOM", "VIEW_HEIGHT", "VIEW_WIDTH", "VIEW_X", "VIEW_Y", "VIDEO_PLAYING", "VIDEO_TIME"},
    "hardware": {"ARDUINOANALOG", "ARDUINODIGITAL", "RASPIDIGITAL"},
}

OPERATOR_INFO = {
    "LOGICAL_OR": ("or", 1, True, "Логическое ИЛИ"),
    "LOGICAL_AND": ("and", 2, True, "Логическое И"),
    "EQUAL": ("=", 3, True, "Равно"),
    "NOT_EQUAL": ("!=", 4, True, "Не равно"),
    "SMALLER_OR_EQUAL": ("<=", 4, True, "Меньше или равно"),
    "GREATER_OR_EQUAL": (">=", 4, True, "Больше или равно"),
    "SMALLER_THAN": ("<", 4, True, "Меньше"),
    "GREATER_THAN": (">", 4, True, "Больше"),
    "LOGICAL_NOT": ("not", 4, True, "Логическое отрицание"),
    "PLUS": ("+", 5, False, "Сложение"),
    "MINUS": ("-", 5, False, "Вычитание; также унарный минус"),
    "STRING_CONCAT": ("&", 5, False, "Конкатенация строк"),
    "MULT": ("*", 6, False, "Умножение"),
    "DIVIDE": ("/", 6, False, "Деление"),
    "MOD": ("mod", 6, False, "Остаток от деления"),
    "POW": ("^", 7, False, "Возведение в степень"),
}


def sensor_group(name: str) -> str:
    for prefixes, group in SENSOR_GROUPS:
        if any(name.startswith(prefix) for prefix in prefixes):
            return group
    return "device_system"


def build_catalog() -> dict[str, Any]:
    functions = []
    for name in sorted(source.FUNCTIONS):
        help_item = source.FUNC_HELP.get(name)
        group = next((key for key, names in FUNCTION_GROUPS.items() if name in names), "other")
        functions.append({
            "name": name,
            "group": group,
            "arguments": help_item[0] if help_item else None,
            "description": help_item[1] if help_item else None,
        })

    operators = []
    for name in source.OPERATORS:
        symbol, precedence, logical, description = OPERATOR_INFO[name]
        operators.append({
            "name": name,
            "symbol": symbol,
            "precedence": precedence,
            "logical": logical,
            "description": description,
        })

    control_blocks = {
        name: block for name, block in sorted(source.BLOCKS.items())
        if block.get("cat") == "Управление"
    }

    return {
        "schema_version": "1.0",
        "catalog_version": "NewCatroid 2.2.0",
        "language_version": "1.18",
        "source": {
            "blocks": "../python/newtrobat_catalog.py",
            "format_spec": "../spec/newtrobat_format_spec_2.2.0.md",
            "block_reference": "../blocks/newtrobat_blocks_reference_2.2.0.md",
        },
        "blocks": {
            name: block for name, block in sorted(source.BLOCKS.items())
        },
        "functions": functions,
        "sensors": [
            {
                "name": name,
                "group": sensor_group(name),
                "kind": "object_property" if name in OBJECT_PROPERTIES else "device_or_system",
                "returns_boolean": name in BOOLEAN_SENSORS,
            }
            for name in sorted(source.SENSORS)
        ],
        "logic": {
            "operators": operators,
            "control_blocks": control_blocks,
        },
        "scripts": sorted(source.SCRIPTS),
        "counts": {
            "blocks": len(source.BLOCKS),
            "functions": len(functions),
            "sensors": len(source.SENSORS),
            "operators": len(operators),
            "control_blocks": len(control_blocks),
            "scripts": len(source.SCRIPTS),
        },
    }


def main() -> None:
    output = Path(__file__).with_name("catalog.json")
    output.write_text(
        json.dumps(build_catalog(), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
