import Lake
open Lake DSL

package «lean-mathlib-study» where
  version := v!"0.1.0"

require mathlib from git
  "https://github.com/leanprover-community/mathlib4" @ "v4.24.0"

@[default_target]
lean_lib «LeanMathlibStudy» where
