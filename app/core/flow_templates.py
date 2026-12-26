"""完整流程模板的导入、导出及图片管理。"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
from pathlib import Path, PureWindowsPath

from app.utils import config

FORMAT = "diplodocos-flow"
VERSION = 1
NODE_PORTS = {
    "flow.StartNode": (set(), {"out"}),
    "flow.StepNode": ({"in"}, {"out"}),
    "flow.IfNode": ({"in"}, {"true", "false"}),
    "flow.EndNode": ({"in"}, set()),
}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp"}
MAX_TEMPLATE_BYTES = 64 * 1024 * 1024


def _image_name(name: str) -> str:
    if (not isinstance(name, str) or not name or PureWindowsPath(name).name != name
            or PureWindowsPath(name).is_reserved() or ":" in name
            or Path(name).suffix.lower() not in IMAGE_SUFFIXES):
        raise ValueError("模板图片名称无效")
    return name


def validate_session(session: dict) -> None:
    if not isinstance(session, dict) or not isinstance(session.get("nodes"), dict):
        raise ValueError("缺少流程节点")
    nodes = session["nodes"]
    if not nodes:
        raise ValueError("流程没有节点")
    for node in nodes.values():
        if not isinstance(node, dict) or node.get("type_") not in NODE_PORTS:
            raise ValueError("流程包含不支持的节点类型")
    connections = session.get("connections", [])
    if not isinstance(connections, list):
        raise ValueError("流程连线格式无效")
    for connection in connections:
        try:
            out_id, out_port = connection["out"]
            in_id, in_port = connection["in"]
            out_type = nodes[out_id]["type_"]
            in_type = nodes[in_id]["type_"]
            if out_port not in NODE_PORTS[out_type][1] or in_port not in NODE_PORTS[in_type][0]:
                raise ValueError("流程端口无效")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("流程连线无效") from exc
    # 在载入画布之前检查节点参数中的 JSON。
    list(_image_references(session))


def _image_references(session: dict):
    for node in session["nodes"].values():
        custom = node.get("custom", {})
        if not isinstance(custom, dict):
            raise ValueError("节点参数格式无效")
        for key, kind_key, kind in (
            ("step_json", "type", "click_image"),
            ("condition_json", "kind", "image_exists"),
        ):
            if key not in custom:
                continue
            try:
                value = json.loads(custom[key])
            except (TypeError, ValueError) as exc:
                raise ValueError("节点参数 JSON 无效") from exc
            if not isinstance(value, dict):
                raise ValueError("节点参数格式无效")
            if value.get(kind_key) == kind and value.get("image"):
                yield custom, key, value, _image_name(value.get("image", ""))


def make_template(session: dict, images_dir: Path, use_for_schedule: bool = False,
                  require_images: bool = True) -> dict:
    validate_session(session)
    images = {}
    for _, _, _, name in _image_references(session):
        path = images_dir / name
        if not path.is_file():
            if require_images:
                raise ValueError(f"找不到引用的图片 {name}")
            continue
        images[name] = base64.b64encode(path.read_bytes()).decode("ascii")
    return {"format": FORMAT, "version": VERSION, "flow_graph": session,
            "use_flow_for_schedule": bool(use_for_schedule), "images": images}


def write_template(path: Path, template: dict) -> None:
    content = json.dumps(template, ensure_ascii=False, indent=2).encode("utf-8")
    if len(content) > MAX_TEMPLATE_BYTES:
        raise ValueError("模板超过 64 MiB，请减少引用图片")
    config.atomic_write(path, content)


def read_template(path: Path) -> dict:
    if path.stat().st_size > MAX_TEMPLATE_BYTES:
        raise ValueError("模板超过 64 MiB")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("模板格式无效")
    if data.get("format") == FORMAT:
        if data.get("version") != VERSION:
            raise ValueError("不支持的模板版本")
    elif "flow_graph" in data:
        # 兼容现有 config.json。
        data = {"flow_graph": data["flow_graph"],
                "use_flow_for_schedule": data.get("use_flow_for_schedule", False), "images": {}}
    elif "nodes" in data:
        # 兼容 NodeGraphQt 原始会话文件。
        data = {"flow_graph": data, "images": {}}
    else:
        raise ValueError("无法识别流程模板")
    validate_session(data.get("flow_graph"))
    if not isinstance(data.get("images", {}), dict):
        raise ValueError("模板图片格式无效")
    return data


def prepare_template(template: dict, images_dir: Path) -> dict:
    """校验图片，遇到同名不同内容时生成新文件名，保留已有图片。"""
    session = copy.deepcopy(template["flow_graph"])
    pending = {}
    resolved = {}
    for custom, key, value, name in _image_references(session):
        if name not in resolved:
            encoded = template.get("images", {}).get(name)
            if encoded is None:
                if not (images_dir / name).is_file():
                    raise ValueError(f"模板缺少图片 {name}")
                resolved[name] = name
            else:
                try:
                    content = base64.b64decode(encoded, validate=True)
                except (ValueError, TypeError) as exc:
                    raise ValueError(f"图片数据无效 {name}") from exc
                if not content:
                    raise ValueError(f"图片为空 {name}")
                dest = images_dir / name
                if dest.exists() and dest.read_bytes() != content:
                    digest = hashlib.sha256(content).hexdigest()
                    original = Path(name)
                    name = f"{original.stem[:80]}_{digest}{original.suffix.lower()}"
                    dest = images_dir / name
                    if dest.exists() and dest.read_bytes() != content:
                        raise ValueError(f"图片名称冲突 {name}")
                resolved[value["image"]] = name
                if not dest.exists():
                    pending[dest] = content
        new_name = resolved[value["image"]]
        if new_name != value["image"]:
            value["image"] = new_name
            custom[key] = json.dumps(value, ensure_ascii=False)
    for path, content in pending.items():
        # 不覆盖并发导入期间已经存在的文件。
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("xb") as handle:
                handle.write(content)
        except FileExistsError:
            if path.read_bytes() != content:
                raise ValueError(f"图片名称冲突 {path.name}")
    return session
