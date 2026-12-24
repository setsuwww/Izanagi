import argparse

from izanagi import __version__


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="izanagi",
        description="Izanagi - A Python web framework built around MCRV architecture.",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    return parser


def main() -> None:
    parser = create_parser()
    parser.parse_args()


if __name__ == "__main__":
    main()
