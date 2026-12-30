using UnityEngine;
using Assets.Scripts.Utility;

// Presentation only; existing player movement remains authoritative.
public sealed class OpenBonkExternalAnimator : MonoBehaviour
{
    private Animator animator;
    private AnimationClip idle, walk, run, jump, fall, surf, current;
    private GameObject surfboard;
    private bool moving, grounded = true, jumping, surfing;
    private float speed, inputMagnitude = 1f, time, groundedTime;
    private bool airborne, fallPhase;

    public void Initialize(Animator target, OpenBonkExternalCharacterData data)
    {
        animator = target; idle = data.idleAnimation; walk = data.walkAnimation;
        run = data.runAnimation; jump = data.jumpAnimation; fall = data.fallAnimation; surf = data.surfAnimation;
        if (!string.IsNullOrEmpty(data.surfboard))
            foreach (Transform part in GetComponentsInChildren<Transform>(true))
                if (part.name == data.surfboard) { surfboard = part.gameObject; break; }
        if (surfboard != null) surfboard.SetActive(false);
        time = 0f; moving = false; current = null;
        airborne = fallPhase = false; groundedTime = 0f;
#if UNITY_IOS && !UNITY_EDITOR
        // The device-proven fix: direct sampling owns the external Animator.
        if (animator != null) animator.runtimeAnimatorController = null;
#endif
        if (animator != null && walk != null) walk.SampleAnimation(gameObject, 0f);
    }

    public void SetMoving(bool value) { moving = value; }

    public void SetMovementState(bool isGrounded, bool isJumping, bool isSurfing, float velocity, float movementInput = 1f)
    {
        grounded = isGrounded; jumping = isJumping; surfing = isSurfing;
        speed = velocity; inputMagnitude = movementInput;
    }

    private void Update()
    {
        if (animator == null || animator.speed <= 0f || MyTime.paused) return;
        float dt = Mathf.Max(0f, Time.deltaTime * MyTime.timeScale * animator.speed);
        bool showSurf = surfing && surf != null;
        if (surfboard != null && surfboard.activeSelf != showSurf) surfboard.SetActive(showSurf);
        // Debounce brief ground-contact flicker. The jump starts once per air
        // phase, then holds its end frame or advances to the authored fall clip.
        if (showSurf) { airborne = false; fallPhase = false; groundedTime = 0f; }
        else if (!grounded || jumping)
        {
            groundedTime = 0f;
            if (!airborne) { airborne = true; fallPhase = jump == null; current = null; }
        }
        else if (airborne)
        {
            groundedTime += dt;
            if (groundedTime >= .06f) { airborne = false; fallPhase = false; current = null; }
        }
        if (airborne && !fallPhase && current == jump && jump != null && time >= jump.length - .0001f)
            fallPhase = true;
        AnimationClip next = showSurf ? surf :
            (airborne && (jump != null || fall != null) ? (fallPhase && fall != null ? fall : jump) :
            (moving ? (run != null && speed > 8f && inputMagnitude >= .5f ? run : walk) : (idle != null ? idle : walk)));
        if (next == null || next.length <= 0f) return;
        if (next != current) { current = next; time = 0f; next.SampleAnimation(gameObject, 0f); }
        if (!moving && !airborne && next == walk) return;
        if (airborne && next == jump)
        {
            time = Mathf.Min(time + dt, next.length);
            next.SampleAnimation(gameObject, Mathf.Min(time, Mathf.Max(0f,next.length-.0001f)));
        }
        else
        {
            time = airborne && !next.isLooping ? Mathf.Min(time + dt, Mathf.Max(0f,next.length-.0001f)) : (time + dt) % next.length;
            next.SampleAnimation(gameObject,time);
        }
    }
}
