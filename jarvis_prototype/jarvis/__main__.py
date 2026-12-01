import argparse
import logging
import os

from . import PRODUCT_TITLE, __version__, config
from .i18n import SUPPORTED, normalize_language


def _language_argument(value: str) -> str:
    base = value.strip().replace("_", "-").lower().split("-", 1)[0]
    if base not in SUPPORTED and base != "jp":
        choices = ", ".join(SUPPORTED)
        raise argparse.ArgumentTypeError(f"choose a supported language code: {choices}")
    return normalize_language(value)

def main() -> None:
    parser = argparse.ArgumentParser(description=f"{PRODUCT_TITLE} · local-first assistant")
    parser.add_argument(
        "--version", action="version",
        version=f"{PRODUCT_TITLE} ({__version__})",
    )
    parser.add_argument(
        "--debug", action="store_true",
        help="write detailed diagnostics to the terminal and local log file",
    )
    parser.add_argument(
        "--cli", action="store_true", help="use the text-only command-line interface",
    )
    parser.add_argument(
        "--local", action="store_true",
        help="start built-in skills without an account (offline unless --online is set)",
    )
    parser.add_argument(
        "--online", action="store_true",
        help="allow internet commands and AI/web search in local mode (may use API credits)",
    )
    parser.add_argument(
        "--gui", action="store_true",
        help="use the graphical interface with --local",
    )
    parser.add_argument(
        "--mcp", action="store_true",
        help="serve read-only local utilities to an MCP client over stdio",
    )
    parser.add_argument(
        "--lang", type=_language_argument, choices=SUPPORTED, default=None,
        metavar="CODE", help="assistant language for --local (for example: ja, ja-JP)",
    )
    args = parser.parse_args()
    if args.debug:
        os.environ["BUTLER_DEBUG"] = "1"
    config.setup_logging()
    logging.getLogger(__name__).debug(
        "Launch options: local=%s online=%s gui=%s cli=%s language=%s",
        args.local, args.online, args.gui, args.cli, args.lang or "saved/default",
    )
    if args.mcp:
        from .mcp_server import serve

        serve()
        return
    if args.local or args.online:
        if args.gui:
            from .gui import main_local

            main_local(args.lang, online=args.online)
        else:
            from .cli import run_local_assistant

            run_local_assistant(args.lang, online=args.online)
        return
    if args.cli:
        from .cli import main as cli_main

        cli_main()
        return

    from .gui import main as gui_main

    gui_main()


if __name__ == "__main__":
    main()
