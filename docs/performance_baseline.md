# Terminal startup measurements

On this Apple Silicon Mac with 1,000 tasks, the median time from launching Python to exit was 92 ms for `todo list` and 96 ms for `todo`. The same commands took 627 ms and 380 ms in the previous checkout. At 10,000 tasks both took about 0.2 seconds here. Your filesystem, Python version, terminal and task content can affect the results.

## Run the same check

From the repository root, run the following.

```sh
uv sync --locked --python 3.12
uv run --locked python scripts/benchmark_cli_startup.py
```

The script seeds one temporary inbox. It rotates four priorities, adds two tags and a context to each task and completes every fifth task. It verifies the task count with an unlimited JSON listing before measuring. It gives each command one warm-up and five timed runs in separate Python processes. See `--help` for dataset sizes, repetitions and machine-readable output.

## Results

| Tasks | Command | Previous median (ms) | 0.3.0 median (ms) | 0.3.0 range (ms) |
| ---: | --- | ---: | ---: | ---: |
| 0 | `todo --help` | 331.17 | 80.72 | 77.93–87.22 |
| 0 | `todo` | 349.72 | 78.32 | 76.85–85.22 |
| 0 | `todo list` | 351.29 | 77.61 | 76.42–82.31 |
| 0 | `todo add --dry-run` | 392.35 | 88.14 | 83.55–92.62 |
| 100 | `todo --help` | 410.27 | 80.68 | 78.49–87.65 |
| 100 | `todo` | 384.89 | 84.41 | 81.06–87.61 |
| 100 | `todo list` | 600.03 | 83.31 | 81.11–87.82 |
| 100 | `todo add --dry-run` | 381.21 | 87.80 | 82.50–93.30 |
| 1,000 | `todo --help` | 369.49 | 78.85 | 77.80–87.09 |
| 1,000 | `todo` | 379.52 | 95.89 | 94.27–97.74 |
| 1,000 | `todo list` | 626.55 | 92.25 | 88.81–92.61 |
| 1,000 | `todo add --dry-run` | 352.15 | 86.57 | 85.47–88.98 |
| 10,000 | `todo --help` | 339.41 | 77.29 | 73.29–81.41 |
| 10,000 | `todo` | 502.43 | 211.12 | 208.61–221.40 |
| 10,000 | `todo list` | 723.40 | 198.61 | 190.09–207.07 |
| 10,000 | `todo add --dry-run` | 368.22 | 89.75 | 88.53–92.01 |

## Interpretation

Measured December 12, 2026 on macOS arm64 with Python 3.12.16. The previous implementation came from `e35114a`. Its runner used an isolated home with the seeded config at the default location because that version could silently ignore `--config`. Both versions ran from their own source with the same interpreter. Each wrote its own Markdown format.

Elapsed time includes Python startup, imports, argument handling, applicable file reads, formatting and exit. Standard output went to the null device with color off. The results exclude package installation, terminal painting, shell initialization and the interactive dashboard's first frame. The add preview parses a tagged task due tomorrow without writing it. The list uses each version's default view, which changed in this release. The measurements reflect the everyday commands with their respective output formats.

The new command registry defers optional imports. Help does not read project files. The list limits printed results to 50 by default. Reading all tasks and sorting them still takes work as the folder grows. The fullscreen list draws the visible rows. Use `todo list --limit 0 --all --json` when you need a complete inventory.

[Terminal review](TERMINAL_REVIEW.md) · [Development](../WARP.md)
