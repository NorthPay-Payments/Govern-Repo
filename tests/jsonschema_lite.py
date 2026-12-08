"""A very small JSON-Schema checker, just enough for Team 1's two schema files.

Why: the Planner team publishes JSON Schemas, but the 'jsonschema' package is not installed everywhere
this project runs. This covers the keywords their schemas use ($ref, type, required, properties,
additionalProperties, items, enum, const, anyOf, min/max length, minimum/maximum). It is NOT a general
validator. If their schemas start using other keywords, `unsupported_keywords()` says so and a test fails.
"""
import re

SUPPORTED = {"$ref", "$defs", "$schema", "type", "required", "properties", "additionalProperties",
             "items", "enum", "const", "anyOf", "minLength", "maxLength", "minimum", "maximum",
             "exclusiveMinimum", "exclusiveMaximum", "pattern", "minItems", "default", "description", "title"}


def _is(value, kind):
    if kind == "object":
        return isinstance(value, dict)
    if kind == "array":
        return isinstance(value, list)
    if kind == "string":
        return isinstance(value, str)
    if kind == "boolean":
        return isinstance(value, bool)
    if kind == "null":
        return value is None
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    raise ValueError(f"unsupported type {kind}")


def validate(instance, schema, root=None, path="$"):
    """Return a list of problems (an empty list means valid)."""
    root = root or schema
    if "$ref" in schema:
        return validate(instance, root["$defs"][schema["$ref"].split("/")[-1]], root, path)
    if "anyOf" in schema:
        if any(not validate(instance, option, root, path) for option in schema["anyOf"]):
            return []
        return [f"{path}: does not match any allowed shape"]
    problems = []
    if "const" in schema and instance != schema["const"]:
        problems.append(f"{path}: must be {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        problems.append(f"{path}: must be one of {schema['enum']}")
    kinds = schema.get("type")
    if kinds:
        kinds = kinds if isinstance(kinds, list) else [kinds]
        if not any(_is(instance, k) for k in kinds):
            return problems + [f"{path}: must be {' or '.join(kinds)}"]
    if isinstance(instance, dict):
        props = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in instance:
                problems.append(f"{path}: missing '{name}'")
        for name, value in instance.items():
            if name in props:
                problems += validate(value, props[name], root, f"{path}.{name}")
            elif schema.get("additionalProperties", True) is False:
                problems.append(f"{path}: unknown field '{name}'")
            elif isinstance(schema.get("additionalProperties"), dict):
                problems += validate(value, schema["additionalProperties"], root, f"{path}.{name}")
    if isinstance(instance, list) and len(instance) < schema.get("minItems", 0):
        problems.append(f"{path}: needs at least {schema['minItems']} item(s)")
    if isinstance(instance, list) and "items" in schema:
        for i, value in enumerate(instance):
            problems += validate(value, schema["items"], root, f"{path}[{i}]")
    if isinstance(instance, str):
        if len(instance) < schema.get("minLength", 0):
            problems.append(f"{path}: too short")
        if len(instance) > schema.get("maxLength", float("inf")):
            problems.append(f"{path}: too long")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            problems.append(f"{path}: does not match {schema['pattern']}")
    if _is(instance, "number"):
        if "minimum" in schema and instance < schema["minimum"]:
            problems.append(f"{path}: below {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            problems.append(f"{path}: above {schema['maximum']}")
        if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]:
            problems.append(f"{path}: must be above {schema['exclusiveMinimum']}")
        if "exclusiveMaximum" in schema and instance >= schema["exclusiveMaximum"]:
            problems.append(f"{path}: must be below {schema['exclusiveMaximum']}")
    return problems


def unsupported_keywords(schema):
    """Keywords in a schema that this checker would silently ignore."""
    found = set()

    def walk(node, in_properties=False):
        if isinstance(node, dict):
            for key, value in node.items():
                if not in_properties and key not in SUPPORTED:
                    found.add(key)
                walk(value, in_properties=key in ("properties", "$defs"))
        elif isinstance(node, list):
            for item in node:
                walk(item)
    walk(schema)
    return found