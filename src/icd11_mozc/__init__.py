import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="icd11-mozc")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("extract", help="build build/terms.tsv from data/")
    sub.add_parser("user-dict", help="build Mozc user dictionaries in build/user/")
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
        case "user-dict":
            from icd11_mozc import dictionary

            dictionary.main()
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
