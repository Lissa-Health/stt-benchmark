"""Command line entry point: python -m bench.cli <command>."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import is_ready, load_dataset, load_models
from .report import build_report
from .runner import Runner


def _cmd_list_models(args: argparse.Namespace) -> int:
    for model in load_models(Path(args.models)):
        ready = "ready" if is_ready(model) else "not-configured"
        print(f"{model.id:32} {model.kind:10} {model.provider or model.adapter:20} {ready}")
    return 0


def _consent(args: argparse.Namespace) -> tuple[str, ...]:
    return tuple(x.strip() for x in args.allow_consent.split(",") if x.strip())


def _cmd_validate_dataset(args: argparse.Namespace) -> int:
    items = load_dataset(Path(args.manifest), allow_consent=_consent(args))
    missing = [i.id for i in items if not Path(i.path).exists()]
    no_ref = [i.id for i in items if not i.ref]
    print(f"items: {len(items)}; missing audio: {len(missing)}; without reference: {len(no_ref)}")
    for item_id in missing:
        print(f"  missing audio: {item_id}")
    return 1 if missing else 0


def _cmd_run(args: argparse.Namespace) -> int:
    models = load_models(Path(args.models))
    if args.model:
        models = [m for m in models if m.id in args.model]
    items = load_dataset(Path(args.manifest), allow_consent=_consent(args))
    runner = Runner(
        models,
        items,
        Path(args.out),
        glossary_path=Path(args.glossary) if args.glossary else None,
        retries=args.retries,
        limit=args.limit,
    )
    stats = runner.run()
    print(json.dumps(stats, ensure_ascii=False))
    return 0 if not stats["failed"] else 1


def _cmd_report(args: argparse.Namespace) -> int:
    report = build_report(Path(args.input))
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
    else:
        sys.stdout.write(report)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stt-bench")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("list-models")
    p.add_argument("--models", default="config/models.yaml")
    p.set_defaults(func=_cmd_list_models)

    p = sub.add_parser("validate-dataset")
    p.add_argument("--manifest", default="dataset/manifest.yaml")
    p.add_argument("--allow-consent", default="deidentified,synthetic,partner",
                   help="comma-separated consent values the dataset may contain")
    p.set_defaults(func=_cmd_validate_dataset)

    p = sub.add_parser("run")
    p.add_argument("--models", default="config/models.yaml")
    p.add_argument("--manifest", default="dataset/manifest.yaml")
    p.add_argument("--allow-consent", default="deidentified,synthetic,partner",
                   help="comma-separated consent values the dataset may contain")
    p.add_argument("--glossary", default="config/medical_terms.yaml")
    p.add_argument("--out", required=True)
    p.add_argument("--model", action="append", help="model id (repeatable)")
    p.add_argument("--limit", type=int)
    p.add_argument("--retries", type=int, default=2)
    p.set_defaults(func=_cmd_run)

    p = sub.add_parser("report")
    p.add_argument("--input", required=True)
    p.add_argument("--out")
    p.set_defaults(func=_cmd_report)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
