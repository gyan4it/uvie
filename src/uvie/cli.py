"""UVIE command-line interface.

Runs the UVIE MCP server over stdio by default (the integration target for
OpenCode and any other MCP-compatible AI client). Additional subcommands
provide diagnostics, configuration inspection, project-root management and
basic analysis/comparison without starting the server.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from uvie.application.config_loader import load_config

_STATE_DIR = Path.home() / ".uvie"
_PROJECT_ROOTS_FILE = _STATE_DIR / "project_roots.json"


def _print(data: Any, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(data, indent=2, default=str))
    else:
        if isinstance(data, dict):
            for key, value in data.items():
                print(f"{key}: {value}")
        elif isinstance(data, list):
            for item in data:
                print(item)
        else:
            print(data)


def _uvie_version() -> str:
    """Return the installed UVIE version without hardcoding it."""
    try:
        return version("uvie")
    except PackageNotFoundError:
        return "2.2.2"


def _load_project_roots() -> list[str]:
    if not _PROJECT_ROOTS_FILE.exists():
        return []
    try:
        data = json.loads(_PROJECT_ROOTS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [str(x) for x in data]
    except (json.JSONDecodeError, OSError):
        pass
    return []


def _save_project_roots(roots: list[str]) -> None:
    _STATE_DIR.mkdir(parents=True, exist_ok=True)
    _PROJECT_ROOTS_FILE.write_text(json.dumps(roots, indent=2), encoding="utf-8")


def cmd_doctor(args: argparse.Namespace) -> int:
    from uvie.security.path_validator import resolve_allowed_path

    results: dict[str, Any] = {}
    # Python
    results["python"] = sys.version.split()[0]
    # Config
    try:
        from uvie.application.config_loader import accepted_root_env_names

        config = load_config(getattr(args, "config", None))
        results["config"] = "ok"
        results["allowed_roots"] = config.security.allowed_input_roots
        results["allowed_roots_env_vars_set"] = accepted_root_env_names()
        results["allowed_roots_accepted_names"] = [
            "UVIE_SECURITY__ALLOWED_INPUT_ROOTS (canonical)",
            "UVIE_ALLOWED_INPUT_ROOTS (legacy alias)",
            "security.allowed_input_roots in config.yaml",
        ]
    except Exception as exc:  # noqa: BLE001
        results["config"] = f"error: {exc}"
        _print(results, as_json=args.json)
        return 1
    # Tesseract
    try:
        import pytesseract  # type: ignore[import-untyped]

        pytesseract.get_tesseract_version()
        results["tesseract"] = "available"
    except Exception as exc:  # noqa: BLE001
        results["tesseract"] = f"unavailable: {exc}"
    # Ollama
    try:
        from uvie.application.ollama_model_service import OllamaModelService

        service = OllamaModelService(
            base_url=config.models.ollama.base_url,
            vision_model_id=config.models.ollama.model_id,
            text_model_id=config.models.ollama.text_model_id,
            timeout_seconds=config.models.ollama.timeout_seconds,
            connection_timeout_seconds=min(config.models.ollama.connection_timeout_seconds, 5),
            vision_capability=config.models.ollama.vision_capability,
        )
        status = service.probe()
        service.close()
        results["ollama"] = status.status
        results["ollama_model"] = status.model_id
        results["ollama_model_available"] = status.model_available
        results["ollama_vision_capability"] = status.vision_capability
        results["ollama_message"] = status.message
    except Exception as exc:  # noqa: BLE001
        results["ollama"] = f"error: {type(exc).__name__}"
    # Path check (validate one root)
    try:
        if config.security.allowed_input_roots:
            resolve_allowed_path(
                config.security.allowed_input_roots[0], config.security.allowed_input_roots
            )
            results["path_validation"] = "ok"
        else:
            results["path_validation"] = "no roots configured"
    except Exception as exc:  # noqa: BLE001
        results["path_validation"] = f"error: {exc}"

    _print(results, as_json=args.json)
    return 0


def cmd_diagnose(args: argparse.Namespace) -> int:
    """Produce a redacted, bounded diagnostic report.

    Safe by design: no raw page content, no image payloads, no secrets.
    Reports process/system memory, stage timings (if a trace is provided),
    and configuration (redacted).
    """
    from uvie.observability.tracing import (
        TraceContext,
        build_diagnostic_report,
        format_diagnostic_report,
    )

    try:
        config = load_config(getattr(args, "config", None))
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1

    trace = TraceContext(subsystem="uvie", subsystem_version="0.1.0")
    report = build_diagnostic_report(
        trace=trace,
        include_memory=True,
        include_config=getattr(args, "include_config", False),
        config=config,
        redact=True,
    )

    if getattr(args, "json", False):
        _print(report, as_json=True)
    else:
        print(format_diagnostic_report(report))
    return 0


def cmd_config_show(args: argparse.Namespace) -> int:
    try:
        config = load_config(getattr(args, "config", None))
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1
    data = config.model_dump() if hasattr(config, "model_dump") else config.dict()
    _print(data, as_json=True)
    return 0


def cmd_project_register(args: argparse.Namespace) -> int:
    from uvie.security.project_roots import ProjectRootRegistry

    path = args.path
    try:
        registry = ProjectRootRegistry(_load_project_roots())
        resolved = registry.register(path)
        roots = [str(r) for r in registry.roots()]
        _save_project_roots(roots)
        _print({"registered": str(resolved), "roots": roots}, as_json=args.json)
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1


def cmd_project_list(args: argparse.Namespace) -> int:
    roots = _load_project_roots()
    _print(roots, as_json=args.json)
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    source = args.source
    if not os.path.exists(source):
        print(f"error: file not found: {source}", file=sys.stderr)
        return 1
    ext = Path(source).suffix.lower()
    result: dict[str, Any] = {"source": source, "extension": ext}
    if ext == ".pdf":
        from uvie.media.pdf_ingestor import PdfIngestor

        ingestor = PdfIngestor()
        info = ingestor.ingest(source)
        result["page_count"] = info["page_count"]
        result["selected_pages"] = info["selected_pages"]
        result["page_types"] = [p["page_type"] for p in info["pages"]]
    elif ext in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}:
        from uvie.intelligence.cv.image_quality import ImageQualityAnalyzer
        from uvie.media.validator import validate_media_file

        try:
            validate_media_file(source, allowed_roots=None)
        except Exception as exc:  # noqa: BLE001
            # Validation may require allowed roots; proceed with quality only.
            result["validation"] = f"skipped: {exc}"
        from uvie.domain.models import MediaAsset

        asset = MediaAsset(source_name=Path(source).name, mime_type="image/*", storage_ref=source)
        quality = ImageQualityAnalyzer().analyze(asset)
        result["quality"] = quality
    else:
        result["error"] = "unsupported file type"
        _print(result, as_json=args.json)
        return 1
    _print(result, as_json=args.json)
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    from uvie.application.image_comparison import ImageComparator, ImageComparisonError

    try:
        result = ImageComparator().compare(args.source, args.target, method=args.method)
    except ImageComparisonError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1
    _print(result, as_json=args.json)
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    from uvie.application.document_recreation_audit import DocumentRecreationAudit

    try:
        result = DocumentRecreationAudit().audit(args.source, args.target)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1
    _print(result, as_json=args.json)
    return 0


def cmd_perceive(args: argparse.Namespace) -> int:
    from uvie.adapters.mcp.server import build_default_server

    try:
        srv = build_default_server()
        result = srv._registry.call_tool("uvie_perceive", {"source": args.source})
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if result.get("status") != "completed":
        print(f"error: {result}", file=sys.stderr)
        return 1
    _print(result["result"], as_json=args.json)
    return 0


def cmd_tile(args: argparse.Namespace) -> int:
    from uvie.media.tiling import TilingEngine
    from uvie.media.validator import validate_media_file

    source = args.source
    if not os.path.exists(source):
        print(f"error: file not found: {source}", file=sys.stderr)
        return 1
    try:
        validate_media_file(source, allowed_roots=None)
    except Exception:  # noqa: BLE001, S110
        pass
    from PIL import Image

    with Image.open(source) as img:
        w, h = img.size
    engine = TilingEngine(tile_size=args.tile_size, overlap=args.overlap, max_tiles=args.max_tiles)
    tiles = engine.plan(w, h)
    _print({"tile_count": len(tiles), "tiles": [t.to_dict() for t in tiles]}, as_json=args.json)
    return 0


def cmd_job(args: argparse.Namespace) -> int:
    from uvie.application.job_queue import JobQueue, JobStore

    if getattr(args, "job_command", None) == "create":
        store = JobStore(Path.home() / ".uvie" / "jobs")
        queue = JobQueue(store, max_workers=1)
        m = queue.create_job(args.fingerprint, page_count=args.pages)
        _print(
            {"job_id": m.job_id, "status": m.status, "page_count": m.page_count}, as_json=args.json
        )
        return 0
    if getattr(args, "job_command", None) == "status":
        store = JobStore(Path.home() / ".uvie" / "jobs")
        loaded = store.load(args.job_id)
        if loaded is None:
            print(f"error: unknown job {args.job_id}", file=sys.stderr)
            return 1
        m = loaded
        _print(
            {
                "job_id": m.job_id,
                "status": m.status,
                "completed_pages": m.completed_pages,
                "failed_pages": m.failed_pages,
                "errors": m.errors,
            },
            as_json=args.json,
        )
        return 0
    print("error: expected 'job create|status'", file=sys.stderr)
    return 2


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="uvie", description="UVIE perception CLI")
    parser.add_argument(
        "--version",
        action="version",
        version=f"uvie {_uvie_version()}",
    )
    parser.add_argument("--config", default=None, help="Path to YAML config file.")
    parser.add_argument("--json", action="store_true", help="Output as JSON.")
    sub = parser.add_subparsers(dest="command")

    doctor = sub.add_parser("doctor", help="Run environment and service diagnostics.")
    doctor.add_argument("--json", action="store_true", help="Output as JSON.")

    diagnose = sub.add_parser("diagnose", help="Produce a redacted, bounded diagnostic report.")
    diagnose.add_argument("--json", action="store_true", help="Output as JSON.")
    diagnose.add_argument("--include-config", action="store_true", help="Include redacted config.")

    config = sub.add_parser("config", help="Configuration commands.")
    config_sub = config.add_subparsers(dest="config_command")
    config_show = config_sub.add_parser("show", help="Show resolved configuration.")
    config_show.add_argument("--json", action="store_true", help="Output as JSON.")

    project = sub.add_parser("project", help="Project root management.")
    project.add_argument("--json", action="store_true", help="Output as JSON.")
    project_sub = project.add_subparsers(dest="project_command")
    reg = project_sub.add_parser("register", help="Register an allowed project root.")
    reg.add_argument("path", help="Directory to register.")
    reg.add_argument("--json", action="store_true", help="Output as JSON.")
    project_list = project_sub.add_parser("list", help="List registered project roots.")
    project_list.add_argument("--json", action="store_true", help="Output as JSON.")

    analyze = sub.add_parser("analyze", help="Analyze a file (PDF or image).")
    analyze.add_argument("source", help="Path to input file.")
    analyze.add_argument("--json", action="store_true", help="Output as JSON.")

    compare = sub.add_parser("compare", help="Compare two images.")
    compare.add_argument("source", help="Path to source image.")
    compare.add_argument("target", help="Path to target image.")
    compare.add_argument(
        "--method", default="pixel_difference", choices=["pixel_difference", "ssim"]
    )
    compare.add_argument("--json", action="store_true", help="Output as JSON.")

    audit = sub.add_parser("audit", help="Audit a recreated DOCX against a source PDF.")
    audit.add_argument("source", help="Path to source PDF.")
    audit.add_argument("target", help="Path to target DOCX.")
    audit.add_argument("--json", action="store_true", help="Output as JSON.")

    perceive = sub.add_parser("perceive", help="Run perception contract v2.0 on an image.")
    perceive.add_argument("source", help="Path to input image.")
    perceive.add_argument("--json", action="store_true", help="Output as JSON.")

    tile = sub.add_parser("tile", help="Plan tiles for an image.")
    tile.add_argument("source", help="Path to input image.")
    tile.add_argument("--tile-size", type=int, default=768)
    tile.add_argument("--overlap", type=int, default=96)
    tile.add_argument("--max-tiles", type=int, default=8)
    tile.add_argument("--json", action="store_true", help="Output as JSON.")

    job = sub.add_parser("job", help="Job queue commands.")
    job_sub = job.add_subparsers(dest="job_command")
    job_create = job_sub.add_parser("create", help="Create a job manifest.")
    job_create.add_argument("fingerprint", help="Input fingerprint.")
    job_create.add_argument("--pages", type=int, default=0, help="Page count.")
    job_create.add_argument("--json", action="store_true", help="Output as JSON.")
    job_status = job_sub.add_parser("status", help="Show job status.")
    job_status.add_argument("job_id", help="Job ID.")
    job_status.add_argument("--json", action="store_true", help="Output as JSON.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    # Backward compatibility: no subcommand starts the MCP server.
    if args.command is None:
        from uvie.adapters.mcp.server import main as mcp_main

        try:
            mcp_main()
        except KeyboardInterrupt:
            return 130
        return 0

    if args.command == "doctor":
        return cmd_doctor(args)
    if args.command == "diagnose":
        return cmd_diagnose(args)
    if args.command == "config":
        if getattr(args, "config_command", None) == "show":
            return cmd_config_show(args)
        parser.error("expected 'config show'")
    if args.command == "project":
        if getattr(args, "project_command", None) == "register":
            return cmd_project_register(args)
        if getattr(args, "project_command", None) == "list":
            return cmd_project_list(args)
        parser.error("expected 'project register|list'")
    if args.command == "analyze":
        return cmd_analyze(args)
    if args.command == "compare":
        return cmd_compare(args)
    if args.command == "audit":
        return cmd_audit(args)
    if args.command == "perceive":
        return cmd_perceive(args)
    if args.command == "tile":
        return cmd_tile(args)
    if args.command == "job":
        return cmd_job(args)

    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
