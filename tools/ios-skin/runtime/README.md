# Runtime skin integration

The Unity conversion experiment has passed for a real Windows x64 skin:
Unity 2023.2.22f1 built a native iOS AssetBundle, preserving two meshes,
126 bind poses per mesh, five clips, four materials and three textures.
All six declared asset references resolved. This proves conversion, not
device rendering or animation behavior.

This separate prototype applies an enabled custom model to an existing
character's visual renderer. It does not add a character, replace its
weapon/passive, modify the official skin list, or save a mod index into
game progression. The existing external-model material/flash path is
reused. A vanilla model is used if no valid mod is selected. Hats are
temporarily hidden for custom rigs to avoid assigning a vanilla mesh to
them.

## Prepare the experimental source

Use the existing pinned reconstruction source and apply only to a disposable
reconstructed workspace before compiling the separate experimental IPA:

```sh
python test_runtime_patch.py /path/to/original/PlayerRenderer.cs -v
python apply_runtime_patch.py /path/to/Assembly-CSharp --assets /path/to/Assets
```

The patcher refuses unfamiliar or already-patched player renderer source.
Five patch tests and C# syntax checks passed against the pinned baseline.
The experimental IPA compiled and the converted skin rendered correctly in the menu and active Forest gameplay on iPhone. The combined public ZIP workflow remains untested end to end.

## Intended first device test

The existing build workflow already exposes Documents in iOS Files.
The runtime proof creates a `Mods` directory on iPhone. Place exactly
one **converted iOS** soloSkin ZIP in it, relaunch the app, and choose
the matching original character. One ZIP enables automatically; if several
are present, a plain `active.txt` containing the desired ZIP filename
selects one. A file containing `off` disables mods. Remove the ZIP and
restart to restore the original visual. ZIPs are never merged into the IPA.

The native startup launcher appears over the Unity main menu once per launch, with Play and Mods. Import or select a converted ZIP before Play, or choose the original skin. Play dismisses the entire overlay; no mod button remains in gameplay. Settings and save tools are deferred until the core loader is device-tested. Apply with --assets pointing to the Unity Assets directory to include the picker. This is a minimal launcher, not a Windows plugin loader. The final launcher should provide file import,
selection, enable/disable, and removal controls. Windows AssetBundles
must still be converted/rebuilt for iOS first. Physics/jiggle bones,
exact shaders and animation fidelity remain to be tested. The proof
accepts ordinary visual rig components and rejects unsupported components;
it is not a security sandbox for arbitrary Unity assets.
