using UnityEngine;

// Megabonk iOS pipeline proof screen.
// No game data: this only proves the unsigned IPA installs, boots,
// renders, and receives touch on a real iPhone.
// Based on OpenBonk by Martin; credit stays on screen on purpose.
public class ProofBootstrap : MonoBehaviour
{
    private int _touches;
    private GUIStyle _title;
    private GUIStyle _body;

    private void Awake()
    {
        Screen.orientation = ScreenOrientation.LandscapeLeft;
        Screen.sleepTimeout = SleepTimeout.NeverSleep;
    }

    private void Update()
    {
        foreach (Touch touch in Input.touches)
        {
            if (touch.phase == TouchPhase.Began)
            {
                _touches++;
            }
        }

        if (Input.GetMouseButtonDown(0))
        {
            _touches++;
        }
    }

    private void OnGUI()
    {
        if (_title == null)
        {
            _title = new GUIStyle(GUI.skin.label)
            {
                fontSize = 64,
                alignment = TextAnchor.MiddleCenter,
                fontStyle = FontStyle.Bold
            };
            _body = new GUIStyle(GUI.skin.label)
            {
                fontSize = 34,
                alignment = TextAnchor.MiddleCenter
            };
        }

        float w = Screen.width;
        float h = Screen.height;

        GUI.Label(new Rect(0, h * 0.12f, w, 90), "Megabonk iOS proof", _title);
        GUI.Label(new Rect(0, h * 0.30f, w, 60),
            "Pipeline test only - no game data in this build", _body);
        GUI.Label(new Rect(0, h * 0.40f, w, 60),
            "Based on OpenBonk by Martin - thank you", _body);
        GUI.Label(new Rect(0, h * 0.54f, w, 60),
            SystemInfo.deviceModel + "  |  " + SystemInfo.operatingSystem, _body);
        GUI.Label(new Rect(0, h * 0.63f, w, 60),
            Screen.width + " x " + Screen.height +
            "  |  Unity " + Application.unityVersion, _body);
        GUI.Label(new Rect(0, h * 0.76f, w, 70),
            "Tap anywhere - touches: " + _touches, _body);
    }
}
