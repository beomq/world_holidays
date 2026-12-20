# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "holidays==0.111",
#   "pydantic==2.14.4",
#   "typer==0.29.5",
# ]
# ///
"""Synchronize hosted and bundled holiday datasets.

Usage:
    uv run tool/sync_holidays.py
    uv run tool/sync_holidays.py --current-year 2026 --check
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer
from holiday_sync import build_repository, check_repository, default_check_year
from holiday_sync.generator import SITE_PAGE, read_input
from holiday_sync.labels import NAMES_RELATIVE_PATH
from holiday_sync.providers import PythonHolidaysProvider

app = typer.Typer(add_completion=False)


@app.command()
def sync(
    root: Annotated[
        Path | None,
        typer.Option(exists=True, file_okay=False),
    ] = None,
    current_year: Annotated[
        int | None,
        typer.Option(min=1900, max=2200),
    ] = None,
    check: Annotated[bool | None, typer.Option()] = None,
) -> None:
    """Generate current data or verify checked-in output.

    --check regenerates a temporary copy for --current-year, defaulting to
    the year that produced the checked-in index, and fails on outdated
    files or unresolved review differences. Generation defaults to the
    current UTC year and reports pending review issues without failing.
    Both modes require an official review for every curated year, so a
    deleted review file or directory is reported instead of ignored.
    Both read --root only: its index.html coverage block and its
    data/holiday-names.json are required, never taken from this checkout.
    """
    root = (root or Path.cwd()).resolve()
    try:
        provider = _provider(root)
        if check is True:
            _run_check(root, current_year or default_check_year(root), provider)
            return
        build = build_repository(
            root,
            current_year or datetime.now(tz=UTC).year,
            provider,
            generated_on=datetime.now(tz=UTC).date(),
            require_reviews=True,
        )
    except (ValueError, OSError) as error:
        typer.echo(f"invalid input: {error}", err=True)
        raise typer.Exit(code=2) from error
    for issue in build.issues:
        typer.echo(f"pending review: {issue}", err=True)
    pending = len(build.issues)
    typer.echo(
        f"Generated {len(build.written)} files; {pending} review issues pending."
    )


def _provider(root: Path) -> PythonHolidaysProvider:
    """Require the site page and build the baseline from ``root``'s names.

    A missing ``index.html`` would otherwise skip the coverage block, and a
    missing name table would otherwise surface as an ``OSError``.
    """
    _ = read_input(root, SITE_PAGE)
    _ = read_input(root, NAMES_RELATIVE_PATH.as_posix())
    return PythonHolidaysProvider(root=root)


def _run_check(root: Path, current_year: int, provider: PythonHolidaysProvider) -> None:
    result = check_repository(
        root,
        current_year,
        provider,
        require_reviews=True,
    )
    for path in result.mismatches:
        typer.echo(f"outdated: {path.relative_to(root)}", err=True)
    for issue in result.issues:
        typer.echo(f"unresolved: {issue}", err=True)
    if not result.ok:
        raise typer.Exit(code=1)
    typer.echo(f"Holiday data is synchronized and reviewed for {current_year}.")


if __name__ == "__main__":
    app()
