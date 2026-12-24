from izanagi.cli import create_parser


def test_cli_parser_name():
    parser = create_parser()

    assert parser.prog == "izanagi"


def test_cli_parser_description():
    parser = create_parser()

    assert "MCRV architecture" in parser.description
