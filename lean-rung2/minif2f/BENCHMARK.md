# miniF2F re-check — benchmark provenance

The rung-2 miniF2F re-check (Part 2 of ../RESULT.md) ran inside the
benchmark's own pinned project, not in the study project.

- Benchmark: miniF2F, Lean 4 port — upstream github.com/yangky11/miniF2F-lean4 (local checkout `miniF2F-lean4`)
- Benchmark git HEAD: 5746b7d6c47855ce1294bed87329618ff7f1bc31
  ("Merge pull request #33 from mertunsall/fix/correct-erroneous-formalizations")
- Toolchain: Lean v4.24.0 + Mathlib v4.24.0 (benchmark's lake-manifest.json,
  lakefile.lean, lean-toolchain included in this folder)

Files:
- `AttemptInProject.lean` — Alfred's proof of `induction_12dvd4expnp1p20`,
  checked in-project: `lake env lean AttemptInProject.lean` -> exit 0, no output.
- `AxiomsCheck.lean` — the same file with `#print axioms` appended:
  output `'induction_12dvd4expnp1p20' depends on axioms: [propext, Quot.sound]`.
- `induction_12dvd4expnp1p20.lean` — the benchmark's own statement file
  (MiniF2F/Test/), against which the proof was checked.
- Cache fetch that unblocked the re-check: `TAR_OPTIONS=--no-same-owner
  lake exe cache get` -> 7,335/7,335 files, completed successfully
  (full account in ../RESULT.md, Part 2).
