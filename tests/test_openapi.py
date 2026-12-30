"""openapi.yaml（Expo 側と共有する API 契約）の検証。DB は使わない。"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate

from main import app

SPEC_PATH = Path(__file__).resolve().parent.parent / "openapi.yaml"
SPEC = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))
METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}


def operations(spec: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {
        (method, path): operation
        for path, item in spec["paths"].items()
        for method, operation in item.items()
        if method in METHODS
    }


def resolve(ref: str) -> Any:
    assert ref.startswith("#/"), f"外部参照は使わない: {ref}"
    node: Any = SPEC
    for part in ref[2:].split("/"):
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def walk(node: Any, path: str = "#") -> Iterator[tuple[str, dict[str, Any]]]:
    if isinstance(node, dict):
        yield path, node
        for key, value in node.items():
            # 例の中身はただのデータなので、仕様としては読まない
            if key not in {"example", "examples"}:
                yield from walk(value, f"{path}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from walk(value, f"{path}/{index}")


def collect_examples() -> Iterator[tuple[str, dict[str, Any], Any]]:
    """(場所, スキーマ, 例の値) を列挙する。"""
    for path, node in walk(SPEC):
        if path.endswith("/properties"):
            continue  # "example" という名前のプロパティと区別する
        # メディアタイプ・パラメーター・ヘッダーは schema を持つ。それ以外はスキーマ自身
        schema = node.get("schema", node)
        if "example" in node:
            yield f"{path}/example", schema, node["example"]
        examples = node.get("examples")
        if isinstance(examples, dict):
            for name, example in examples.items():
                if "$ref" in example:
                    example = resolve(example["$ref"])
                yield f"{path}/examples/{name}", schema, example["value"]
        elif isinstance(examples, list):
            for index, value in enumerate(examples):
                yield f"{path}/examples/{index}", schema, value


EXAMPLES = list(collect_examples())


def test_spec_is_valid_openapi():
    validate(SPEC)


def test_spec_version_and_operations():
    assert SPEC["openapi"] == "3.1.0"
    assert SPEC["info"]["version"] == "1.1.0"
    ids = [operation["operationId"] for operation in operations(SPEC).values()]
    assert len(ids) == 35
    assert len(set(ids)) == 35


def test_all_references_resolve():
    for path, node in walk(SPEC):
        if isinstance(node.get("$ref"), str):
            try:
                resolve(node["$ref"])
            except KeyError:
                pytest.fail(f"{path}: 参照先がない {node['$ref']}")


def test_examples_exist():
    assert EXAMPLES


@pytest.mark.parametrize(
    ("schema", "value"),
    [pytest.param(schema, value, id=path) for path, schema, value in EXAMPLES],
)
def test_example_matches_schema(schema: dict[str, Any], value: Any):
    # スキーマ内の "#/components/..." を解決できるよう components を同じ文書に置く
    document = {"components": SPEC["components"], "allOf": [schema]}
    validator = Draft202012Validator(document, format_checker=FormatChecker())
    errors = [f"{e.json_path}: {e.message}" for e in validator.iter_errors(value)]
    assert not errors, "\n".join(errors)


def test_implemented_routes_are_in_spec():
    """/v1 に実装した操作は、パス・メソッド・operationId が契約と一致する。"""
    contract = {
        (method, f"/v1{path}"): operation["operationId"]
        for (method, path), operation in operations(SPEC).items()
    }
    for key, operation in operations(app.openapi()).items():
        if key == ("get", "/healthz"):
            continue  # 動作確認用。契約には含めない
        assert key in contract, f"openapi.yaml にない操作: {key}"
        assert operation["operationId"] == contract[key]
