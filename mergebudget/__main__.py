"""Command-line interface for local files."""

import argparse
from contextlib import suppress
import json
import sys
from pathlib import Path

from . import analyze, parse_scenario
from .model import MAX_BYTES


def _load(path):
    try:
        with path.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
    except OSError as exc:
        raise ValueError(f"input: {exc.strerror}") from None
    return parse_scenario(raw)


def _write_demo(scenario, source, destination):
    from .demo import render

    try:
        if destination.exists() and source.samefile(destination):
            raise ValueError("--out: input and output must be different files")
        destination.write_bytes(render(scenario).encode("utf-8"))
    except OSError as exc:
        raise ValueError(f"--out: {exc.strerror}") from None


def main(argv=None):
    parser = argparse.ArgumentParser(prog="mergebudget", description="Analyze additive budgets offline.")
    commands = parser.add_subparsers(dest="command", required=True)
    report = commands.add_parser("analyze", allow_abbrev=False, help="write a JSON report")
    report.add_argument("input", type=Path)
    report.add_argument("--select", metavar="ID", nargs="*", action="extend",
                        help="select these changes (default: all, bare flag: none)")
    demo = commands.add_parser("demo", allow_abbrev=False, help="write a standalone HTML sandbox")
    demo.add_argument("input", type=Path)
    demo.add_argument("--out", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        scenario = _load(args.input)
        if args.command == "analyze":
            result = analyze(scenario, args.select)
            output = json.dumps(result, sort_keys=True, indent=2) + "\n"
            try:
                sys.stdout.buffer.write(output.encode("utf-8"))
                sys.stdout.buffer.flush()
            except OSError as exc:
                # A second flush at shutdown would replace exit 2 with 120.
                with suppress(OSError):
                    sys.stdout.close()
                raise ValueError(f"stdout: {exc.strerror}") from None
        else:
            _write_demo(scenario, args.input, args.out)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
