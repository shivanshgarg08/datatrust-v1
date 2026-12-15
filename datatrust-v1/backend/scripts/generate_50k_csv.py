"""Deterministic 50,000-row CSV generator with seeded data quality errors."""

from __future__ import annotations

import argparse
import csv
import random
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SeededStats:
    """Exact counts of intentionally injected errors for verification."""

    total_rows: int
    null_errors: int
    type_errors: int
    duplicate_errors: int


def generate_csv(
    output_path: str | Path,
    num_rows: int = 50_000,
    seed: int = 42,
) -> SeededStats:
    """Write a deterministic CSV with known null, type, and duplicate errors."""
    rng = random.Random(seed)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    null_errors = 0
    type_errors = 0
    duplicate_errors = 0

    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["id", "name", "age", "balance", "signup_date", "is_active"])

        for idx in range(1, num_rows + 1):
            row_id = str(idx)
            name = f"User {idx}"
            age = str(rng.randint(18, 80))
            balance = f"{rng.uniform(10.0, 9999.99):.2f}"
            month = rng.randint(1, 12)
            day = rng.randint(1, 28)
            signup_date = f"2025-{month:02d}-{day:02d}"
            is_active = "true" if idx % 2 == 0 else "false"

            # Disjoint deterministic anomaly rows for exact count verification
            if idx % 500 == 0:
                name = ""
                null_errors += 1
            elif idx % 500 == 100:
                age = "not_an_int"
                type_errors += 1
            elif idx % 500 == 200:
                balance = "bad_float"
                type_errors += 1
            elif idx % 500 == 300:
                signup_date = "not-a-date"
                type_errors += 1
            elif idx % 500 == 400 and idx > 1:
                row_id = str(idx - 1)
                duplicate_errors += 1

            writer.writerow([row_id, name, age, balance, signup_date, is_active])

    return SeededStats(
        total_rows=num_rows,
        null_errors=null_errors,
        type_errors=type_errors,
        duplicate_errors=duplicate_errors,
    )


def main() -> None:
    """CLI entrypoint for generating a 50k-row benchmark CSV."""
    parser = argparse.ArgumentParser(description="Generate deterministic 50k-row test CSV.")
    parser.add_argument(
        "--output",
        default="sample_50k.csv",
        help="Destination CSV file path (default: sample_50k.csv)",
    )
    parser.add_argument(
        "--rows",
        type=int,
        default=50_000,
        help="Number of data rows to generate (default: 50000)",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    args = parser.parse_args()

    stats = generate_csv(args.output, num_rows=args.rows, seed=args.seed)
    print(
        f"Generated {stats.total_rows} rows at {args.output} "
        f"(nulls={stats.null_errors}, types={stats.type_errors}, duplicates={stats.duplicate_errors})"
    )


if __name__ == "__main__":
    main()
