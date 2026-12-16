# -*- coding: utf-8 -*-
"""피커 JSON 파일 읽기·쓰기."""
from __future__ import absolute_import

import io
import json
import os

from .model import PickerDocument, SCHEMA_VERSION


class PickerFileError(Exception):
    """파일을 읽거나 쓸 수 없을 때."""


class SchemaVersionError(PickerFileError):
    """이 플러그인보다 새로운 스키마로 저장된 파일일 때."""

    def __init__(self, found):
        PickerFileError.__init__(self, "schema %s > %s" % (found, SCHEMA_VERSION))
        self.found = found


def load(path):
    try:
        with io.open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (IOError, OSError, ValueError) as exc:
        raise PickerFileError(str(exc))
    if not isinstance(data, dict):
        raise PickerFileError("root is not an object")
    try:
        version = int(data.get("version", 1))
    except (TypeError, ValueError):
        raise PickerFileError("invalid version")
    if version > SCHEMA_VERSION:
        raise SchemaVersionError(version)
    try:
        return PickerDocument.from_dict(data)
    except (KeyError, TypeError, AttributeError) as exc:
        raise PickerFileError("invalid data: %s" % exc)


def save(doc, path):
    """임시 파일에 먼저 쓴 뒤 교체합니다. 쓰다가 실패해도 원본이 남습니다."""
    text = json.dumps(doc.to_dict(), ensure_ascii=False, indent=2)
    tmp = path + ".tmp"
    try:
        with io.open(tmp, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except (IOError, OSError) as exc:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise PickerFileError(str(exc))
