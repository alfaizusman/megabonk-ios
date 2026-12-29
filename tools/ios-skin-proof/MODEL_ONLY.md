# Model-only custom character experiment

This proof does not implement custom characters, weapons or passives. It
creates a soloSkin manifest for an existing character, validates the original
model's rig, recovers its editable assets, and retains only the model,
selected skin icon/materials and their transitive GUID dependencies.
Unrelated audio, weapon objects and script assets are excluded before Unity
imports the project. The final iOS bundle must contain only the declared
visual addresses, the same rig/mesh/animation counts and the bounded iOS
shader; audio, scripts and particles are rejected.

A locally supplied example was inspected and prepared successfully: a
2,502-vertex mesh, 31-bone rig, five animation clips, 12 visual source
assets retained and 33 unrelated assets removed. Actual iOS compilation
and on-device appearance remain to be verified for this new mode.

`convert_model_only.py` accepts a full character archive, an existing
target character ID (default 2, Sir Oofie), and the exact existing skin
variant (default Black). `--inspect-only` reads metadata and
`--prepare-only` recovers and prunes the local project before compilation.
This is separate from the supported skin-only converter on main. No mod
assets are included in this source branch.
