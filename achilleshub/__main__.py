"""Allow running AchillesHub via `python3 -m achilleshub`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
