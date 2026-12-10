# Purpose: Entry point to launch the Smart Campus web interface on 127.0.0.1.

from __future__ import annotations

import argparse
import sys
import threading
import webbrowser
from pathlib import Path
from typing import List, Optional

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui.server import create_server


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """Parse --port and --no-browser command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Launch the Smart Campus AI Decision Support web interface."
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8765,
        help="Starting port to bind on 127.0.0.1 (default: 8765).",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open the web browser.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    """Start the local HTTP server and open the UI in the default browser."""
    args = parse_args(argv)
    server, actual_port = create_server(port=args.port)
    url = f"http://127.0.0.1:{actual_port}/"
    print(f"Smart Campus UI running at {url}")
    print("Press Ctrl+C to stop.")

    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Smart Campus UI.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
