"""Remove every controlled copy for one pilot position and invalidate derivatives."""

if __name__ == "__main__":
    from .commands import run
    raise SystemExit(run(erase=True))
