# Projects Memory (Synthetic Demo)

<!-- visibility: work -->
## Cache Build Pipeline
- **Problem**: Unvalidated cache manifest caused cold builds to skip missing assets silently.
- **Mechanism**: Added strict schema validation plus SHA-256 parity check prior to artifact upload.
- **Verified Metrics**: Cold build debug time dropped from `40m` to `6m`; regression suite covers `42` edge fixtures with `0` silent skips.

<!-- visibility: work -->
## CLI Benchmark Suite
- **Problem**: Prompt tweaks broke CLI formatting without triggering test failures.
- **Mechanism**: Deterministic exit-code assertions and numeric/URL parity gate on candidate prose.
- **Verified Metrics**: False-positive rate stayed at `2.1%` across `48` human notes.

<!-- visibility: private -->
## Unreleased Experiment (Private)
- Prototype codename `Project-Helios` uses token `INTERNAL-KEY-9042` on staging only.
