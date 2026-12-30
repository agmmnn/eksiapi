"""Produce a deterministic Retrofit endpoint inventory from an Ekşi APK.

The script is intentionally read-only: it prints JSON to stdout so callers can
review or redirect it themselves. It requires ``jadx`` on PATH unless an
existing JADX output directory is supplied with ``--jadx-dir``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

GET_PATH_ANCHOR = "/v2/clientsettings/time"
POST_PATH_ANCHOR = "/v2/account/anonymoustoken"
INTERFACE_ANCHOR = "v2/entry/add"
ENDPOINT_ANNOTATION = re.compile(r'@(\w+)\(\s*"(?P<path>[^"]*)"\s*\)')
METHOD_ANNOTATION = re.compile(r"@(\w+)")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_path(path: str) -> str:
    return "/" + path.strip().lstrip("/")


def find_interface(output: Path) -> Path:
    candidates: list[tuple[int, Path]] = []
    for path in output.rglob("*.java"):
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "interface " not in source or INTERFACE_ANCHOR not in source:
            continue
        score = len(ENDPOINT_ANNOTATION.findall(source))
        candidates.append((score, path))
    if not candidates:
        raise SystemExit("Retrofit interface was not found")
    candidates.sort(key=lambda item: (-item[0], str(item[1])))
    return candidates[0][1]


def detect_http_annotations(source: str) -> dict[str, str]:
    get_match = re.search(
        r'@(\w+)\(\s*"' + re.escape(GET_PATH_ANCHOR.lstrip("/")) + r'"\s*\)',
        source,
    ) or re.search(
        r'@(\w+)\(\s*"' + re.escape(GET_PATH_ANCHOR) + r'"\s*\)',
        source,
    )
    post_match = re.search(
        r'@(\w+)\(\s*"' + re.escape(POST_PATH_ANCHOR.lstrip("/")) + r'"\s*\)',
        source,
    ) or re.search(
        r'@(\w+)\(\s*"' + re.escape(POST_PATH_ANCHOR) + r'"\s*\)',
        source,
    )
    if get_match is None or post_match is None:
        raise SystemExit("Could not detect HTTP GET/POST Retrofit annotations")
    return {get_match.group(1): "GET", post_match.group(1): "POST"}


def preceding_annotations(source: str, position: int) -> list[str]:
    lines = source[:position].splitlines()
    annotations: list[str] = []
    for line in reversed(lines):
        stripped = line.strip()
        if not stripped:
            if annotations:
                break
            continue
        if not stripped.startswith("@"):
            break
        match = METHOD_ANNOTATION.match(stripped)
        if match:
            annotations.append(match.group(1))
        break
    return list(reversed(annotations))


def parse_interface(source: str) -> tuple[list[dict[str, object]], dict[str, str]]:
    http_annotations = detect_http_annotations(source)
    annotation_names = "|".join(re.escape(name) for name in http_annotations)
    pattern = re.compile(
        rf"@(?P<annotation>{annotation_names})\(\s*\"(?P<path>[^\"]*)\"\s*\)"
        r"(?P<block>.*?);",
        re.DOTALL,
    )

    form_annotations: set[str] = set()
    matches = list(pattern.finditer(source))
    for match in matches:
        if normalize_path(match.group("path")) != normalize_path(INTERFACE_ANCHOR):
            continue
        block = match.group("block")
        block_annotations = METHOD_ANNOTATION.findall(block[: block.find("(")])
        form_annotations.update(
            name
            for name in preceding_annotations(source, match.start()) + block_annotations
            if name not in http_annotations
        )

    endpoints: list[dict[str, object]] = []
    for match in matches:
        block = match.group("block")
        method_match = None
        for candidate in re.finditer(r"([A-Za-z_$][\w$]*)\s*\(", block):
            if candidate.start() > 0 and block[: candidate.start()].rstrip().endswith(
                "@"
            ):
                continue
            method_match = candidate
            break
        if method_match is None:
            continue
        method_name = method_match.group(1)
        prefix = block[: method_match.start()]
        method_annotations = [
            name
            for name in preceding_annotations(source, match.start())
            + METHOD_ANNOTATION.findall(prefix)
            if name not in http_annotations
        ]
        params_start = method_match.end()
        params_end = block.rfind(")")
        params_text = (
            block[params_start:params_end] if params_end >= params_start else ""
        )
        parameters = [
            {"annotation": annotation, "name": name or None}
            for annotation, name in re.findall(
                r"@(\w+)(?:\(\s*(?:\"([^\"]*)\")\s*)?\)?", params_text
            )
        ]
        fields = [param["name"] for param in parameters if param["name"]]
        endpoints.append(
            {
                "http_method": http_annotations[match.group("annotation")],
                "path": normalize_path(match.group("path")),
                "java_method": method_name,
                "fields": fields,
                "parameters": parameters,
                "method_annotations": method_annotations,
                "form_urlencoded": any(
                    name in form_annotations for name in method_annotations
                ),
            }
        )
    return endpoints, http_annotations


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("apk", type=Path)
    parser.add_argument(
        "--jadx-dir",
        type=Path,
        help="Use an existing JADX output directory instead of decompiling again",
    )
    args = parser.parse_args()
    apk = args.apk.resolve()
    if not apk.is_file():
        parser.error(f"APK does not exist: {apk}")
    if shutil.which("jadx") is None and args.jadx_dir is None:
        parser.error("jadx is required on PATH unless --jadx-dir is supplied")

    with tempfile.TemporaryDirectory(prefix="eksiapi-jadx-") as temporary:
        output = args.jadx_dir or Path(temporary)
        if args.jadx_dir is None:
            subprocess.run(
                ["jadx", "--show-bad-code", "-d", str(output), str(apk)],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        interface = find_interface(output)
        source = interface.read_text(encoding="utf-8", errors="replace")
        endpoints, http_annotations = parse_interface(source)
        result = {
            "apk": apk.name,
            "sha256": sha256(apk),
            "jadx_version": subprocess.run(
                ["jadx", "--version"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip(),
            "retrofit_interface": str(interface.relative_to(output)),
            "http_annotations": {
                method: annotation for annotation, method in http_annotations.items()
            },
            "endpoint_count": len(endpoints),
            "endpoints": endpoints,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
