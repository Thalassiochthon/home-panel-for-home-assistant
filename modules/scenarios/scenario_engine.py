"""Portable scenario format v1. The host supplies available channels, reads and writes."""
import json
import math
import sqlite3
import uuid
from contextlib import closing


class Stale(ValueError):
    pass


def validate(scene, channels):
    if not isinstance(scene, dict) or scene.keys() != {"name", "conditions", "actions"}:
        raise ValueError("Неверный формат сценария")
    if not isinstance(scene["name"], str) or not 1 <= len(scene["name"].strip()) <= 80:
        raise ValueError("Название должно содержать от 1 до 80 символов")
    for group, permission, minimum in (("conditions", "read", 0), ("actions", "write", 1)):
        steps = scene[group]
        if not isinstance(steps, list) or not minimum <= len(steps) <= 24:
            raise ValueError("Нужно хотя бы одно действие. Максимум 24 блока каждого типа")
        for step in steps:
            if not isinstance(step, dict) or step.keys() != {"channel", "value"}:
                raise ValueError("Неверный формат блока")
            key = step["channel"]
            spec = channels.get(key) if isinstance(key, str) else None
            if not spec or not spec.get(permission):
                raise ValueError("Канал недоступен для этого блока")
            value = step["value"]
            if "options" in spec:
                if not isinstance(value, str) or value not in spec["options"]:
                    raise ValueError("Недопустимый режим")
            elif (type(value) not in (int, float) or not spec["min"] <= value <= spec["max"]
                  or not math.isclose((value-spec["min"])/spec["step"], round((value-spec["min"])/spec["step"]), abs_tol=1e-7)):
                raise ValueError("Значение вне диапазона")


class ScenarioStore:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS scenarios (id TEXT PRIMARY KEY, rev INTEGER NOT NULL, body TEXT NOT NULL)")

    def list(self):
        with closing(sqlite3.connect(self.path)) as db:
            return [dict(id=key, rev=rev, **json.loads(body)) for key, rev, body in
                    db.execute("SELECT id,rev,body FROM scenarios ORDER BY rowid")]

    def change(self, operation, key, revision, scene, channels):
        if type(revision) is not int or revision < 0:
            raise ValueError("Неверная версия")
        with closing(sqlite3.connect(self.path)) as db, db:
            if operation == "save":
                validate(scene, channels)
                body = json.dumps(scene, ensure_ascii=False, allow_nan=False)
                if key is None and revision == 0:
                    key = uuid.uuid4().hex
                    db.execute("INSERT INTO scenarios VALUES (?,1,?)", (key, body))
                    return key
                changed = db.execute("UPDATE scenarios SET body=?, rev=rev+1 WHERE id=? AND rev=?", (body,key,revision))
            elif operation == "delete":
                changed = db.execute("DELETE FROM scenarios WHERE id=? AND rev=?", (key,revision))
            else:
                raise ValueError("Неизвестная операция")
            if changed.rowcount != 1:
                raise Stale("Сценарий изменён на другом устройстве. Обновите список")
            return key

    def load(self, key, revision):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT body FROM scenarios WHERE id=? AND rev=?", (key, revision)).fetchone()
            if not row:
                raise Stale("Версия сценария изменилась. Обновите список")
            return json.loads(row[0])


async def execute(scene, channels, read, write):
    validate(scene, channels)
    for condition in scene["conditions"]:
        key = condition["channel"]
        current = read(key)
        if current is None:
            raise ValueError("Нет данных: " + channels[key]["title"])
        if current != condition["value"]:
            return {"message": "Условие не выполнено · " + channels[key]["title"]}
    for index, action in enumerate(scene["actions"], 1):
        key = action["channel"]
        try:
            await write(key, action["value"])
        except Exception as error:
            raise ValueError(f"Ошибка на шаге {index} · {channels[key]['title']}. Предыдущих отправленных команд: {index-1}") from error
    return {"message": f"Команды отправлены: {len(scene['actions'])}"}
