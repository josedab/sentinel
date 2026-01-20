#!/usr/bin/env python
"""Script to run the Sentinel dashboard."""

import argparse
import os
import subprocess
import sys
from pathlib import Path


def main() -> None:
    """Run the Sentinel dashboard."""
    parser = argparse.ArgumentParser(description="Run Sentinel dashboard")
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("SENTINEL_DASHBOARD_PORT", "8501")),
        help="Port to bind to (default: 8501)",
    )
    parser.add_argument(
        "--api-url",
        default=os.getenv("SENTINEL_API_URL", "http://localhost:8000"),
        help="Sentinel API URL (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--theme",
        default="light",
        choices=["light", "dark"],
        help="Dashboard theme (default: light)",
    )
    parser.add_argument(
        "--browser",
        action="store_true",
        default=True,
        help="Open browser automatically (default: True)",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Don't open browser automatically",
    )

    args = parser.parse_args()

    # Find the dashboard app path
    dashboard_path = Path(__file__).parent.parent / "sentinel" / "dashboard" / "app.py"

    if not dashboard_path.exists():
        print(f"Error: Dashboard app not found at {dashboard_path}")
        sys.exit(1)

    # Set environment variables
    os.environ["SENTINEL_API_URL"] = args.api_url

    print(f"Starting Sentinel Dashboard...")
    print(f"  Port: {args.port}")
    print(f"  API URL: {args.api_url}")
    print(f"  Theme: {args.theme}")
    print()

    # Build streamlit command
    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(dashboard_path),
        "--server.port",
        str(args.port),
        "--theme.base",
        args.theme,
    ]

    if args.no_browser:
        cmd.extend(["--server.headless", "true"])

    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        print(f"Error running dashboard: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nDashboard stopped.")


if __name__ == "__main__":
    main()
