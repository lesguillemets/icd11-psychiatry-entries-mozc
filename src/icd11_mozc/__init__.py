import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="icd11-mozc")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("extract", help="build build/terms.tsv from data/")
    args = parser.parse_args()

    match args.command:
        case "extract":
            from icd11_mozc import extract

            extract.main()
        case _:
            parser.error(f"unknown command: {args.command}")
