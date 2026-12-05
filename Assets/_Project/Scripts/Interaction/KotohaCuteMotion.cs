using UnityEngine;

/// <summary>Small facial and skeletal poses layered over the imported idle clip.</summary>
internal sealed class KotohaCuteMotion
{
    public enum IdlePose
    {
        SlowBlink, DoubleBlink, HeadTilt, LookAround, EarFlick, TailWag,
        Sniff, Yawn, HappySquint, TinyNods, ChestStretch, BashfulPeek,
    }

    private readonly Bone head;
    private readonly Bone chest;
    private readonly Bone tail;
    private readonly Shape blink;
    private readonly Shape mouthRound;
    private readonly Shape mouthSmall;
    private readonly Shape earLeft;
    private readonly Shape earRight;
    private readonly float idlePhase = Random.Range(0f, 6f);
    private float nextBlinkAt = Time.time + Random.Range(2f, 4f);
    private KotoAction? action;
    private IdlePose? idlePose;
    private float poseSide;
    private float elapsed;
    private float duration;
    private bool soundSent;
    private float ambient = 0f;

    public KotohaCuteMotion(Animator animator)
    {
        if (animator == null)
            return;

        Transform rig = animator.transform;
        Transform headBone = FindBone(rig, "head");
        Transform chestBone = FindBone(rig, "chest");
        Vector3 up = Vector3.up;
        Vector3 forward = headBone != null && chestBone != null
            ? Vector3.ProjectOnPlane(headBone.position - chestBone.position, up)
            : Vector3.ProjectOnPlane(rig.forward, up);
        if (forward.sqrMagnitude < 0.00001f)
            forward = Vector3.forward;
        forward.Normalize();
        Vector3 right = Vector3.Cross(up, forward);

        head = new Bone(headBone, right, up, forward);
        chest = new Bone(chestBone, right, up, forward);
        Transform tailBone = FindBone(rig, "tailstart") ?? FindBone(rig, "tail");
        tail = new Bone(tailBone, right, up, forward);

        SkinnedMeshRenderer[] meshes = rig.GetComponentsInChildren<SkinnedMeshRenderer>(true);
        blink = FindShape(meshes, "EyeBlinking");
        mouthRound = FindShape(meshes, "口のOの形");
        mouthSmall = FindShape(meshes, "口のD3の形");
        earLeft = FindShape(meshes, "左の耳");
        earRight = FindShape(meshes, "右の耳");
    }

    public bool TryBegin(KotoAction next)
    {
        bool mouthAction = next == KotoAction.Bite || next == KotoAction.Roar || next == KotoAction.Eat;
        if (head == null || !head.Bound ||
            (mouthAction && (mouthRound == null || mouthSmall == null)) ||
            (!mouthAction && next != KotoAction.Shy))
            return false;

        idlePose = null;
        action = next;
        elapsed = 0f;
        soundSent = false;
        duration = next switch
        {
            KotoAction.Bite => 1.10f,
            KotoAction.Roar => 1.28f,
            KotoAction.Eat => 1.65f,
            _ => 1.55f,
        };
        return true;
    }

    public bool TryBeginIdle(IdlePose next)
    {
        if (head == null || !head.Bound)
            return false;
        action = null;
        idlePose = next;
        elapsed = 0f;
        soundSent = true;
        poseSide = Random.value < 0.5f ? -1f : 1f;
        duration = next switch
        {
            IdlePose.SlowBlink => 1.00f,
            IdlePose.DoubleBlink => 0.95f,
            IdlePose.HeadTilt => 1.55f,
            IdlePose.LookAround => 2.10f,
            IdlePose.EarFlick => 1.05f,
            IdlePose.TailWag => 1.55f,
            IdlePose.Sniff => 1.55f,
            IdlePose.Yawn => 1.95f,
            IdlePose.HappySquint => 1.45f,
            IdlePose.TinyNods => 1.35f,
            IdlePose.ChestStretch => 1.80f,
            IdlePose.BashfulPeek => 1.65f,
            _ => 1.45f,
        };
        return true;
    }

    public void Cancel()
    {
        action = null;
        idlePose = null;
    }

    public bool Advance(float seconds, out string sound)
    {
        sound = null;
        elapsed += seconds;
        if (!soundSent &&
            ((action == KotoAction.Bite && elapsed >= 0.31f) ||
             (action == KotoAction.Roar && elapsed >= 0.33f)))
        {
            soundSent = true;
            sound = action == KotoAction.Roar ? "roar" : "curious";
        }
        return elapsed >= duration;
    }

    public void Render(bool idle)
    {
        Restore();
        // Keep the idle pose continuous between breaths and authored animations.
        ambient = Mathf.MoveTowards(ambient, idle && !action.HasValue && !idlePose.HasValue ? 1f : 0f, Time.deltaTime * 4f);
        if (action.HasValue)
        {
            RenderAction();
            return;
        }
        if (idlePose.HasValue)
        {
            RenderIdlePose(idlePose.Value, Mathf.Clamp01(elapsed / duration));
            return;
        }
        if (ambient <= 0f)
            return;

        float t = Time.time + idlePhase;
        float breath = Mathf.Sin(t * 2.1f) * ambient;
        chest?.Apply(1.5f * breath, 0f, Mathf.Sin(t * 1.4f) * ambient);
        head?.Apply(-1.2f * breath, 0f, 0f);
        tail?.Apply(0f, Mathf.Sin(t * 2f) * 4.5f * ambient, 0f);
        if (Time.time >= nextBlinkAt)
        {
            float blinkTime = Time.time - nextBlinkAt;
            if (blinkTime < 0.17f)
                blink?.Apply(Pulse(blinkTime, 0f, 0.065f, 0.17f) * 92f * ambient);
            else
                nextBlinkAt = Time.time + Random.Range(2.6f, 5.2f);
        }
    }

    private void RenderAction()
    {
        float t = Mathf.Clamp(elapsed, 0f, duration);
        switch (action)
        {
            case KotoAction.Bite:
            {
                float windup = Pulse(t, 0f, 0.19f, 0.39f);
                float nip = Pulse(t, 0.23f, 0.38f, 0.85f);
                head.Apply(-7f * windup + 16f * nip, 4f * nip, -3f * windup);
                chest?.Apply(5f * nip, 0f, 0f);
                tail?.Apply(0f, -11f * nip, 0f);
                mouthSmall.Apply(85f * Pulse(t, 0.13f, 0.31f, 0.43f));
                blink?.Apply(55f * Pulse(t, 0.31f, 0.43f, 0.60f));
                break;
            }
            case KotoAction.Roar:
            {
                float inhale = Pulse(t, 0f, 0.20f, 0.39f);
                float call = Ramp(t, 0.22f, 0.39f) * (1f - Ramp(t, 0.68f, 1.10f));
                float sway = Mathf.Sin((t - 0.28f) * 21f) * call;
                head.Apply(5f * inhale - 13f * call, 3f * sway, 3.5f * sway);
                chest?.Apply(-5f * call, 0f, 0f);
                tail?.Apply(0f, 9f * sway, 0f);
                mouthRound.Apply(94f * call);
                blink?.Apply(48f * call);
                break;
            }
            case KotoAction.Eat:
            {
                float lean = Ramp(t, 0f, 0.28f) * (1f - Ramp(t, 1.20f, 1.65f));
                float chew = Pulse(t, 0.25f, 0.41f, 0.54f) +
                    Pulse(t, 0.58f, 0.73f, 0.85f) +
                    Pulse(t, 0.89f, 1.01f, 1.14f);
                head.Apply(7f * lean + 3f * chew, 2f * lean, 0f);
                chest?.Apply(2f * lean, 0f, 0f);
                tail?.Apply(0f, 7f * Mathf.Sin(t * 9f) * lean, 0f);
                mouthSmall.Apply(65f * chew);
                blink?.Apply(50f * Pulse(t, 1.01f, 1.18f, 1.40f));
                break;
            }
            case KotoAction.Shy:
            {
                float peek = Ramp(t, 0f, 0.38f) * (1f - Ramp(t, 0.92f, 1.55f));
                head.Apply(14f * peek, -12f * peek, 10f * peek);
                chest?.Apply(3f * peek, 0f, 3f * peek);
                tail?.Apply(5f * peek, 13f * peek, 0f);
                earLeft?.Apply(58f * peek);
                earRight?.Apply(42f * peek);
                blink?.Apply(82f * Pulse(t, 0.26f, 0.52f, 0.92f));
                break;
            }
        }
    }

    private void RenderIdlePose(IdlePose pose, float t)
    {
        // Every beat starts and ends at zero, so it joins the regular idle clip cleanly.
        float ease = Ramp(t, 0f, 0.25f) * (1f - Ramp(t, 0.70f, 1f));
        switch (pose)
        {
            case IdlePose.SlowBlink:
                blink?.Apply(94f * Pulse(t, 0.12f, 0.46f, 0.89f));
                head.Apply(5f * ease, 0f, 0f);
                break;
            case IdlePose.DoubleBlink:
                blink?.Apply(94f * (Pulse(t, 0.13f, 0.25f, 0.36f) + Pulse(t, 0.47f, 0.56f, 0.70f)));
                head.Apply(-3f * ease, 2f * poseSide * ease, 0f);
                break;
            case IdlePose.HeadTilt:
                head.Apply(3f * ease, 7f * poseSide * ease, 15f * poseSide * ease);
                tail?.Apply(0f, -6f * poseSide * ease, 0f);
                break;
            case IdlePose.LookAround:
                float glance = Pulse(t, 0.02f, 0.25f, 0.53f) - Pulse(t, 0.47f, 0.71f, 0.99f);
                head.Apply(-3f * ease, 20f * poseSide * glance, 3f * glance);
                chest?.Apply(0f, 3f * poseSide * glance, 0f);
                break;
            case IdlePose.EarFlick:
                float leftFlick = Pulse(t, 0.11f, 0.24f, 0.43f);
                float rightFlick = Pulse(t, 0.48f, 0.61f, 0.85f);
                earLeft?.Apply(64f * leftFlick);
                earRight?.Apply(64f * rightFlick);
                head.Apply(0f, 3f * (leftFlick - rightFlick), 7f * (leftFlick - rightFlick));
                break;
            case IdlePose.TailWag:
                float wag = Mathf.Sin(t * 6f * Mathf.PI) * ease;
                tail?.Apply(5f * ease, 20f * wag, 0f);
                head.Apply(-4f * ease, 0f, 3f * wag);
                break;
            case IdlePose.Sniff:
                float sniff = Pulse(t, 0.10f, 0.24f, 0.36f) + Pulse(t, 0.39f, 0.49f, 0.64f);
                head.Apply(-5f * ease - 7f * sniff, 6f * poseSide * ease, 0f);
                chest?.Apply(-3f * sniff, 0f, 0f);
                mouthSmall?.Apply(28f * sniff);
                break;
            case IdlePose.Yawn:
                float yawn = Ramp(t, 0.14f, 0.43f) * (1f - Ramp(t, 0.68f, 0.94f));
                head.Apply(-15f * yawn, 0f, 4f * poseSide * ease);
                chest?.Apply(-5f * yawn, 0f, 0f);
                mouthRound?.Apply(76f * yawn);
                blink?.Apply(72f * yawn);
                break;
            case IdlePose.HappySquint:
                head.Apply(-4f * ease, 0f, 7f * poseSide * ease);
                blink?.Apply(58f * ease);
                mouthSmall?.Apply(25f * Pulse(t, 0.16f, 0.45f, 0.82f));
                tail?.Apply(0f, 12f * Mathf.Sin(t * 4f * Mathf.PI) * ease, 0f);
                break;
            case IdlePose.TinyNods:
                float nod = Pulse(t, 0.09f, 0.28f, 0.45f) + Pulse(t, 0.48f, 0.67f, 0.89f);
                head.Apply(12f * nod, 0f, 1.5f * poseSide * ease);
                break;
            case IdlePose.ChestStretch:
                chest?.Apply(-8f * ease, 0f, 0f);
                head.Apply(-11f * ease, 0f, 2f * poseSide * ease);
                tail?.Apply(8f * ease, -5f * poseSide * ease, 0f);
                earLeft?.Apply(25f * ease);
                earRight?.Apply(25f * ease);
                break;
            case IdlePose.BashfulPeek:
                float peek = Pulse(t, 0.26f, 0.57f, 0.81f);
                head.Apply(10f * ease - 6f * peek, 13f * poseSide * ease, 9f * poseSide * ease);
                blink?.Apply(78f * Pulse(t, 0.06f, 0.29f, 0.52f));
                earLeft?.Apply(35f * ease);
                earRight?.Apply(35f * ease);
                break;
        }
    }

    // Undo our previous frame before the Animator samples the next one.
    public void Restore()
    {
        head?.Restore();
        chest?.Restore();
        tail?.Restore();
        blink?.Restore();
        mouthRound?.Restore();
        mouthSmall?.Restore();
        earLeft?.Restore();
        earRight?.Restore();
    }

    private static float Ramp(float t, float start, float end) =>
        Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(start, end, t));

    private static float Pulse(float t, float start, float peak, float end) =>
        Ramp(t, start, peak) * (1f - Ramp(t, peak, end));

    private static Transform FindBone(Transform root, string name)
    {
        foreach (Transform item in root.GetComponentsInChildren<Transform>(true))
            if (item.name == name) return item;
        return null;
    }

    private static Shape FindShape(SkinnedMeshRenderer[] meshes, string name)
    {
        foreach (SkinnedMeshRenderer renderer in meshes)
        {
            if (renderer.sharedMesh == null)
                continue;
            for (int i = 0; i < renderer.sharedMesh.blendShapeCount; i++)
            {
                string imported = renderer.sharedMesh.GetBlendShapeName(i);
                if (imported == name || imported.EndsWith("." + name, System.StringComparison.Ordinal))
                    return new Shape(renderer, i);
            }
        }
        return null;
    }

    private sealed class Bone
    {
        private readonly Transform joint;
        private readonly Vector3 right;
        private readonly Vector3 up;
        private readonly Vector3 forward;
        private Quaternion basis;
        private Quaternion applied;
        private bool hasOffset;
        public bool Bound => joint != null;

        public Bone(Transform joint, Vector3 right, Vector3 up, Vector3 forward)
        {
            this.joint = joint;
            Quaternion inverse = joint == null ? Quaternion.identity : Quaternion.Inverse(joint.rotation);
            this.right = inverse * right;
            this.up = inverse * up;
            this.forward = inverse * forward;
        }

        public void Apply(float pitch, float yaw, float roll)
        {
            if (joint == null)
                return;
            basis = joint.localRotation;
            applied = basis * Quaternion.AngleAxis(yaw, up) *
                Quaternion.AngleAxis(pitch, right) * Quaternion.AngleAxis(roll, forward);
            joint.localRotation = applied;
            hasOffset = true;
        }

        public void Restore()
        {
            if (hasOffset && joint != null && Quaternion.Angle(joint.localRotation, applied) < 0.1f)
                joint.localRotation = basis;
            hasOffset = false;
        }
    }

    private sealed class Shape
    {
        private readonly SkinnedMeshRenderer renderer;
        private readonly int index;
        private float basis;
        private float applied;
        private bool hasOffset;

        public Shape(SkinnedMeshRenderer renderer, int index)
        {
            this.renderer = renderer;
            this.index = index;
        }

        public void Apply(float amount)
        {
            if (renderer == null || amount <= 0.01f)
                return;
            basis = renderer.GetBlendShapeWeight(index);
            applied = Mathf.Lerp(basis, 100f, Mathf.Clamp01(amount * 0.01f));
            renderer.SetBlendShapeWeight(index, applied);
            hasOffset = true;
        }

        public void Restore()
        {
            if (hasOffset && renderer != null &&
                Mathf.Abs(renderer.GetBlendShapeWeight(index) - applied) < 0.01f)
                renderer.SetBlendShapeWeight(index, basis);
            hasOffset = false;
        }
    }
}
