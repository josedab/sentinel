#!/usr/bin/env python
"""Script to run the Sentinel API server."""

import argparse
import os
import sys

import uvicorn


def main() -> None:
    """Run the Sentinel API server."""
    parser = argparse.ArgumentParser(description="Run Sentinel API server")
    parser.add_argument(
        "--host",
        default=os.getenv("SENTINEL_API_HOST", "127.0.0.1"),
        help="Host to bind to (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("SENTINEL_API_PORT", "8000")),
        help="Port to bind to (default: 8000)",
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Enable auto-reload for development",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Number of worker processes (default: 1)",
    )
    parser.add_argument(
        "--log-level",
        default="info",
        choices=["debug", "info", "warning", "error", "critical"],
        help="Log level (default: info)",
    )
    parser.add_argument(
        "--db-path",
        default=os.getenv("SENTINEL_STORAGE_SQLITE_PATH", "sentinel.db"),
        help="Path to SQLite database (default: sentinel.db)",
    )

    args = parser.parse_args()

    # Set environment variables for configuration
    os.environ["SENTINEL_API_HOST"] = args.host
    os.environ["SENTINEL_API_PORT"] = str(args.port)
    os.environ["SENTINEL_STORAGE_SQLITE_PATH"] = args.db_path

    print(f"Starting Sentinel API server...")
    print(f"  Host: {args.host}")
    print(f"  Port: {args.port}")
    print(f"  Database: {args.db_path}")
    print(f"  Workers: {args.workers}")
    print(f"  Reload: {args.reload}")
    print(f"  Log level: {args.log_level}")
    print()
    print(f"API documentation available at: http://{args.host}:{args.port}/docs")
    print()

    uvicorn.run(
        "sentinel.api.app:create_app",
        factory=True,
        host=args.host,
        port=args.port,
        reload=args.reload,
        workers=args.workers if not args.reload else 1,
        log_level=args.log_level,
    )


if __name__ == "__main__":
    main()
