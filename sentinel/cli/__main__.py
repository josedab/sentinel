"""Entry point for running sentinel.cli as a module.

Allows running the CLI with: python -m sentinel.cli
"""

from sentinel.cli.app import main

if __name__ == "__main__":
    main()
