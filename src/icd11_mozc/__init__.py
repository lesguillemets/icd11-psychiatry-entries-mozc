import argparse
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(prog="icd11-mozc")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("extract", help="build build/terms.tsv from data/")
    sub.add_parser(
        "cddr-codes", help="re-extract the CDDR codes into build/ (reproduction only)"
    )
    sub.add_parser("user-dict", help="build Mozc user dictionaries in build/user/")
    sd = sub.add_parser("system-dict", help="build files to build into Mozc")
    sd.add_argument(
        "--id-def",
        type=Path,
        default=Path("third_party/mozc/id.def"),
        help="id.def of the target Mozc (default: %(default)s)",
    )
    dt = sub.add_parser("dist", help="package build/user and build/mozc")
    dt.add_argument(
        "--id-def",
        type=Path,
        default=Path("third_party/mozc/id.def"),
        help="id.def the system dictionary was built with (default: %(default)s)",
    )
    rd = sub.add_parser("readings", help="manage readings/").add_subparsers(
        dest="readings_command", required=True
    )
    rd.add_parser(
        "sync", help="move accepted lines of readings/todo.tsv and regenerate it"
    )
    rd.add_parser(
        "changes", help="list registered readings that differ from Sudachi drafts"
    )
    ex = rd.add_parser("explain", help="show how titles are read")
    ex.add_argument("queries", nargs="+", metavar="CODE_OR_TEXT")
    args = parser.parse_args()

    match args.command:
        case "extract":
            from icd11_mozc import extract

            extract.main()
        case "cddr-codes":
            from icd11_mozc import sources

            sources.check_cddr_codes()
        case "user-dict":
            from icd11_mozc import dictionary

            dictionary.main()
        case "system-dict":
            from icd11_mozc import dictionary

            dictionary.system_main(args.id_def)
        case "dist":
            from icd11_mozc import dist

            dist.main(args.id_def)
        case "readings":
            from icd11_mozc import readings

            match args.readings_command:
                case "sync":
                    readings.sync()
                case "changes":
                    readings.changes()
                case "explain":
                    readings.explain(args.queries)
        case _:
            parser.error(f"unknown command: {args.command}")
