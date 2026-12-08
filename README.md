# transcriptor
The transcriptor: a circuit that maps one encoding or encryption directly to another, treating text as a transformation between discrete symbol systems. Concept and architecture by Aidan Collins.

## Implementation (2026-12-08)

The runnable core is `src/transcriptor`, standard library only except a lazy NumPy import in the flat-table batch path. Tests: `PYTHONPATH=src python -m unittest discover -s tests`. Held-out numbers and the run command are in `BENCHMARKS.md`. What was executed, and what was not, is in `AUDIT.md`. The regular-tier optimality argument is `docs/OPTIMALITY.md`.
