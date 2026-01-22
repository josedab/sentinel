"""Entry point for Sentinel Kubernetes operator."""

import logging
import sys

import kopf


def main() -> None:
    """Run the Sentinel operator."""
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # Import handlers to register them
    import sentinel.operator.handlers  # noqa: F401

    # Run the operator
    kopf.run()


if __name__ == "__main__":
    sys.exit(main() or 0)
