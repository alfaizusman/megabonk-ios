using System;
using System.Collections.Generic;
using UnityEngine;

// Explicit visual-only secondary motion: paths refer to bones relative to the
// imported prefab. No external MonoBehaviour or arbitrary DLL is loaded.
public sealed class IosJiggleRig : MonoBehaviour
{
    [Serializable, UnityEngine.Scripting.Preserve] public sealed class Bone
    {
        public string path;
        public float stiffness = 14f, damping = 6f, maxAngle = 18f;
    }
    private sealed class State
    {
        public Transform target;
        public float stiffness, damping, maxAngle;
        public Vector3 angle, velocity;
        public Quaternion lastApplied;
        public bool applied;
    }
    private readonly List<State> states = new List<State>();
    private Vector3 previousPosition, previousVelocity;
    private bool initialized;

    public static void Attach(GameObject instance, Bone[] bones)
    {
        if (instance == null || bones == null || bones.Length == 0 || bones.Length > 24) return;
        var rig = instance.AddComponent<IosJiggleRig>();
        var seen = new HashSet<Transform>();
        foreach (var spec in bones)
        {
            if (spec == null || string.IsNullOrEmpty(spec.path) || spec.path.Length > 240 || spec.path.StartsWith("/") || spec.path.Contains("..")) continue;
            if (!Finite(spec.stiffness, 1f, 40f) || !Finite(spec.damping, 1f, 25f) || !Finite(spec.maxAngle, 1f, 30f)) continue;
            var bone = instance.transform.Find(spec.path);
            if (bone == null || bone == instance.transform || !seen.Add(bone)) continue;
            rig.states.Add(new State {target=bone, stiffness=spec.stiffness, damping=spec.damping,maxAngle=spec.maxAngle});
        }
        if (rig.states.Count == 0) Destroy(rig);
    }
    private static bool Finite(float f, float lo, float hi) => !float.IsNaN(f) && !float.IsInfinity(f) && f >= lo && f <= hi;
    private void LateUpdate()
    {
        float dt = Mathf.Min(Time.deltaTime, .033f);
        var p = transform.position;
        if (!initialized || dt <= 0f || (p-previousPosition).sqrMagnitude > 25f)
        {
            previousPosition=p; previousVelocity=Vector3.zero; initialized=true;
            return;
        }
        var v=(p-previousPosition)/dt;
        var acceleration=transform.InverseTransformDirection(Vector3.ClampMagnitude((v-previousVelocity)/dt, 30f));
        previousPosition=p; previousVelocity=v;
        foreach (var state in states)
        {
            if (!state.target) continue;
            Quaternion animated = state.target.localRotation;
            // For nonanimated bones, remove last frame's own offset.
            if (state.applied && Quaternion.Angle(animated,state.lastApplied) < .01f)
                animated = animated * Quaternion.Inverse(Quaternion.Euler(state.angle));
            var force = new Vector3(acceleration.z,0,-acceleration.x)*.3f;
            state.velocity += (force-state.angle*state.stiffness-state.velocity*state.damping)*dt;
            state.angle = Vector3.ClampMagnitude(state.angle+state.velocity*dt,state.maxAngle);
            state.lastApplied=animated*Quaternion.Euler(state.angle);
            state.target.localRotation=state.lastApplied;
            state.applied=true;
        }
    }
}
