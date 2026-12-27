using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

// Builds the Megabonk iOS pipeline proof as an Xcode project.
// Called by GameCI unity-builder via buildMethod: IosProofBuild.Build
// GameCI passes the output folder as -customBuildPath <path>.
public static class IosProofBuild
{
    private const string ScenePath = "Assets/Scenes/Proof.unity";

    public static void Build()
    {
        try
        {
            EnsureScene();
            ConfigurePlayerSettings();

            string buildPath = GetArg("-customBuildPath");
            if (string.IsNullOrEmpty(buildPath))
            {
                buildPath = Path.Combine(
                    Directory.GetCurrentDirectory(), "build", "iOS");
            }

            Directory.CreateDirectory(buildPath);
            Debug.Log("[IosProofBuild] Xcode project output: " + buildPath);

            var options = new BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                locationPathName = buildPath,
                target = BuildTarget.iOS,
                options = BuildOptions.None
            };

            BuildReport report = BuildPipeline.BuildPlayer(options);
            BuildSummary summary = report.summary;

            Debug.Log("[IosProofBuild] Result: " + summary.result +
                      ", errors: " + summary.totalErrors +
                      ", warnings: " + summary.totalWarnings +
                      ", size: " + summary.totalSize + " bytes");

            if (summary.result != BuildResult.Succeeded)
            {
                Debug.LogError("[IosProofBuild] Build failed.");
                EditorApplication.Exit(1);
                return;
            }

            string xcodeProject = Path.Combine(
                buildPath, "Unity-iPhone.xcodeproj");
            if (!Directory.Exists(xcodeProject))
            {
                Debug.LogError("[IosProofBuild] Xcode project missing at " +
                               xcodeProject);
                EditorApplication.Exit(1);
                return;
            }

            Debug.Log("[IosProofBuild] Xcode project ready.");
            EditorApplication.Exit(0);
        }
        catch (Exception ex)
        {
            Debug.LogError("[IosProofBuild] Exception: " + ex);
            EditorApplication.Exit(1);
        }
    }

    private static void EnsureScene()
    {
        if (File.Exists(ScenePath))
        {
            return;
        }

        Directory.CreateDirectory("Assets/Scenes");

        Scene scene = EditorSceneManager.NewScene(
            NewSceneSetup.EmptyScene, NewSceneMode.Single);

        var cameraObject = new GameObject("Main Camera");
        Camera camera = cameraObject.AddComponent<Camera>();
        camera.tag = "MainCamera";
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(0.05f, 0.07f, 0.12f, 1f);
        cameraObject.transform.position = new Vector3(0f, 0f, -10f);

        var proof = new GameObject("ProofBootstrap");
        proof.AddComponent<ProofBootstrap>();

        if (!EditorSceneManager.SaveScene(scene, ScenePath))
        {
            throw new InvalidOperationException(
                "Could not save proof scene to " + ScenePath);
        }

        AssetDatabase.Refresh();
        Debug.Log("[IosProofBuild] Created " + ScenePath);
    }

    private static void ConfigurePlayerSettings()
    {
        PlayerSettings.companyName = "Alfaiz";
        PlayerSettings.productName = "Megabonk iOS Proof";
        PlayerSettings.bundleVersion = "0.1.0";
        PlayerSettings.defaultInterfaceOrientation =
            UIOrientation.LandscapeLeft;
        PlayerSettings.allowedAutorotateToPortrait = false;
        PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;
        PlayerSettings.allowedAutorotateToLandscapeLeft = true;
        PlayerSettings.allowedAutorotateToLandscapeRight = true;

        PlayerSettings.SetApplicationIdentifier(
            BuildTargetGroup.iOS, "com.alfaizusman.megabonkios.proof");
        PlayerSettings.SetScriptingBackend(
            BuildTargetGroup.iOS, ScriptingImplementation.IL2CPP);
        PlayerSettings.SetArchitecture(BuildTargetGroup.iOS, 1); // ARM64
        PlayerSettings.iOS.targetOSVersionString = "13.0";
        PlayerSettings.iOS.buildNumber = "1";
        // Unsigned proof: signing is handled later by the sideload tool.
        PlayerSettings.iOS.appleEnableAutomaticSigning = false;
        PlayerSettings.iOS.appleDeveloperTeamID = string.Empty;

        EditorBuildSettings.scenes = new[]
        {
            new EditorBuildSettingsScene(ScenePath, true)
        };

        AssetDatabase.SaveAssets();
    }

    private static string GetArg(string name)
    {
        string[] args = Environment.GetCommandLineArgs();
        for (int i = 0; i < args.Length - 1; i++)
        {
            if (args[i] == name)
            {
                return args[i + 1];
            }
        }

        return null;
    }
}
