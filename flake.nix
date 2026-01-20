{
  description = "Sentinel - Real-time ML Monitoring Platform";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = nixpkgs.legacyPackages.${system};
        python = pkgs.python311;
        pythonPackages = python.pkgs;
      in
      {
        devShells.default = pkgs.mkShell {
          name = "sentinel-dev";

          buildInputs = with pkgs; [
            # Python
            python
            pythonPackages.pip
            pythonPackages.virtualenv

            # Development tools
            just
            pre-commit
            git

            # Documentation
            # mkdocs and plugins are installed via pip

            # Optional: for running services
            sqlite
          ];

          shellHook = ''
            echo "========================================"
            echo "  Sentinel ML Development Environment"
            echo "========================================"
            echo ""
            echo "Python version: $(python --version)"
            echo ""
            echo "Quick start:"
            echo "  1. Create virtualenv:  python -m venv .venv"
            echo "  2. Activate:           source .venv/bin/activate"
            echo "  3. Install deps:       pip install -e '.[all]'"
            echo "  4. Install hooks:      pre-commit install"
            echo "  5. Run tests:          just test"
            echo ""
            echo "Common commands:"
            echo "  just lint      - Run linters"
            echo "  just test      - Run tests"
            echo "  just docs      - Build documentation"
            echo "  just run-api   - Start API server"
            echo ""

            # Auto-activate virtualenv if it exists
            if [ -d ".venv" ]; then
              source .venv/bin/activate
              echo "Activated existing virtualenv at .venv"
            fi
          '';

          # Environment variables
          PYTHONDONTWRITEBYTECODE = "1";
          PYTHONUNBUFFERED = "1";
        };

        # Package definition (for future use)
        packages.default = pythonPackages.buildPythonPackage {
          pname = "sentinel-ml";
          version = "0.1.0";
          src = ./.;
          format = "pyproject";

          nativeBuildInputs = with pythonPackages; [
            hatchling
          ];

          propagatedBuildInputs = with pythonPackages; [
            fastapi
            uvicorn
            pydantic
            httpx
            aiosqlite
            numpy
            scipy
            pandas
          ];

          # Skip tests during build
          doCheck = false;

          meta = with pkgs.lib; {
            description = "Real-time ML monitoring platform for drift detection";
            homepage = "https://github.com/sentinel-ml/sentinel";
            license = licenses.mit;
            maintainers = [ ];
          };
        };
      });
}
