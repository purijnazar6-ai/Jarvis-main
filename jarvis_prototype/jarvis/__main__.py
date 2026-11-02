import argparse

def main() -> None:
    parser = argparse.ArgumentParser(description="Jarvis personal assistant")
    parser.add_argument(
        "--cli", action="store_true", help="use the text-only command-line interface",
    )
    args = parser.parse_args()
    if args.cli:
        from .cli import main as cli_main

        cli_main()
        return

    from .gui import main as gui_main

    gui_main()


if __name__ == "__main__":
    main()
