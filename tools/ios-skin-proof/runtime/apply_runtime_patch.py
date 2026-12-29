#!/usr/bin/env python3
"""Apply the experimental visual-only player renderer patch to one known source tree."""
from pathlib import Path
import argparse

def patch(source):
    def replace(old,new):
        nonlocal source
        if source.count(old)!=1:
            raise ValueError("Unexpected PlayerRenderer source: "+old[:70])
        source=source.replace(old,new,1)
    replace("private GameObject rendererObject;","private GameObject rendererObject;\n\tprivate bool usingIosSkin;")
    replace("externalHatAnchor = null;\n\t\tif (characterData == null)", "externalHatAnchor = null;\n\t\tusingIosSkin = false;\n\t\tif (characterData == null)")
    replace("if (characterData.prefab == null) return;\n\t\trendererObject = Instantiate(characterData.prefab, transform);",
            "GameObject skinPrefab = IosSkinMods.GetPrefab(characterData.eCharacter);\n\t\tusingIosSkin = skinPrefab != null;\n\t\tGameObject visualPrefab = usingIosSkin ? skinPrefab : characterData.prefab;\n\t\tif (visualPrefab == null) return;\n\t\trendererObject = Instantiate(visualPrefab, transform);")
    replace("if (characterData is OpenBonkExternalCharacterData external)\n\t\t{\n\t\t\trendererObject.transform.localScale = Vector3.one * external.modelScale;",
            "var external = characterData as OpenBonkExternalCharacterData;\n\t\tif (external != null || usingIosSkin)\n\t\t{\n\t\t\tif (external != null && !usingIosSkin) rendererObject.transform.localScale = Vector3.one * external.modelScale;")
    replace("externalAnimator = rendererObject.AddComponent<OpenBonkExternalAnimator>();\n\t\t\texternalAnimator.Initialize(animator, external);\n\t\t\texternalHatAnchor = CreateExternalHatAnchor(external);",
            "if (!usingIosSkin && external != null)\n\t\t\t{\n\t\t\t\texternalAnimator = rendererObject.AddComponent<OpenBonkExternalAnimator>();\n\t\t\t\texternalAnimator.Initialize(animator, external);\n\t\t\t\texternalHatAnchor = CreateExternalHatAnchor(external);\n\t\t\t}\n\t\t\telse\n\t\t\t{\n\t\t\t\t// Model-only override, keep movement and combat bound to the original character.\n\t\t\t\thips = rendererObject.transform; torso = rendererObject.transform;\n\t\t\t\tDebug.Log(\"IOS_SKIN_APPLIED: \" + characterData.eCharacter);\n\t\t\t}")
    replace("if (characterData is OpenBonkExternalCharacterData) return;","if (usingIosSkin || characterData is OpenBonkExternalCharacterData) return;")
    replace("currentHat = hatData;\n\t\tif (characterData is OpenBonkExternalCharacterData external)",
            "currentHat = hatData;\n\t\tif (usingIosSkin)\n\t\t{\n\t\t\t// Never assign a vanilla hat mesh to a different custom rig.\n\t\t\thatTransform.SetParent(transform, false); hatTransform.gameObject.SetActive(false);\n\t\t\tif (shieldActive && !isDamageFlash) RefreshPlayerOutlines();\n\t\t\treturn;\n\t\t}\n\t\tif (characterData is OpenBonkExternalCharacterData external)")
    replace('if (externalAnimator != null) externalAnimator.SetMoving(true); else animator.Play("Walking");',
            'if (externalAnimator != null) externalAnimator.SetMoving(true); else if (usingIosSkin) SetSkinAnimatorBool("moving", true); else animator.Play("Walking");')
    # Replacement models can have a different set of controller parameters.
    # Leave vanilla animator calls exactly equivalent.
    for param,val in [('moving','b'),('moving','true'),('moving','false'),('grounded','playerMovement.IsTouchingGround() || playerMovement.IsWallClimbing()'),('jumping','playerMovement.RendererJumping'),('grinding','playerMovement.RendererGrindingPose'),('grounded','true'),('idle','true')]:
        old=f'animator.SetBool("{param}", {val});'
        new=f'SetSkinAnimatorBool("{param}", {val});'
        # moving true and false each occur multiple times in the original.
        if old not in source:
            raise ValueError("Missing animator call: "+old)
        source=source.replace(old,new)
    replace("private void ForceWalkAnimation()",'''private void SetSkinAnimatorBool(string name, bool value)
	{
		if (animator == null) return;
		if (usingIosSkin)
		{
			foreach (var p in animator.parameters)
				if (p.name == name && p.type == AnimatorControllerParameterType.Bool)
				{ animator.SetBool(name, value); return; }
			return;
		}
		animator.SetBool(name, value);
	}

	private void ForceWalkAnimation()''')
    return source

def patch_menu(source):
    old="\tprivate void Start()\n\t{"
    if source.count(old)!=1 or "private void OnEnable()" in source or "private void OnDisable()" in source or "IosSkinMods.ShowPickerButton" in source:
        raise ValueError("Unexpected MainMenu source")
    source=source.replace(old,"\tprivate void OnEnable() { IosSkinMods.ShowPickerButton(true); }\n\tprivate void OnDisable() { IosSkinMods.ShowPickerButton(false); }\n\n"+old+"\n\t\tIosSkinMods.ShowPickerButton(true);",1)
    old="\tprivate void OnDestroy()\n\t{"
    if source.count(old)!=1: raise ValueError("Unexpected MainMenu teardown")
    return source.replace(old,old+"\n\t\tIosSkinMods.ShowPickerButton(false);",1)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("scripts",type=Path,help="Assembly-CSharp source root containing PlayerRenderer.cs")
    p.add_argument("--assets",type=Path,help="Unity Assets directory; enables native Files picker")
    a=p.parse_args()
    path=a.scripts/"PlayerRenderer.cs"
    loader=a.scripts/"IosSkinMods.cs"
    if loader.exists(): raise ValueError("Loader already exists")
    old=path.read_text()
    new=patch(old) # validate all expected anchors before modifying
    native=None; menu=None
    if a.assets is not None:
        menu=a.scripts/"MainMenu.cs"
        menu_old=menu.read_text()
        menu_new=patch_menu(menu_old)
        native=a.assets/"Plugins/iOS/IosSkinPicker.mm"
        if native.exists(): raise ValueError("Native picker already exists")
    # Resolve and validate all input files before writing.
    loader_source=Path(__file__).with_name("IosSkinMods.cs").read_text()
    native_source=Path(__file__).with_name("IosSkinPicker.mm").read_text() if native is not None else None
    try:
        loader.write_text(loader_source)
        path.write_text(new)
        if menu is not None:
            menu.write_text(menu_new)
            native.parent.mkdir(parents=True,exist_ok=True)
            native.write_text(native_source)
    except Exception:
        path.write_text(old)
        if loader.exists(): loader.unlink()
        if menu is not None:
            menu.write_text(menu_old)
            if native.exists(): native.unlink()
        raise

if __name__=="__main__": main()
