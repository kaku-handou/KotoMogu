using System.Collections.Generic;
using KotoMogu.InputPreview;
using UnityEngine;
using UnityEngine.InputSystem;
using IdlePose = KotohaCuteMotion.IdlePose;

[DefaultExecutionOrder(60)]
public sealed class KotohaInteraction : MonoBehaviour
{
    private readonly PreviewPoseLogic.Gate left = new();
    private readonly PreviewPoseLogic.Gate right = new();
    private readonly Dictionary<string, AudioClip> chirps = new();
    private ActionPlayer player;
    private KotoMoguController controller;
    private KotoMoguVoiceInput voice;
    private PreviewLeapReceiver leap;
    private AudioSource speaker;
    private uint packetSerial;
    private float returnUntil;
    private float faceReadyAt;
    private bool greetingReturn;
    private KotoAction? trackedAction;
    private int trackedState;
    private bool enteredTrackedState;
    private bool reportingCompletion;
    private KotohaCuteMotion motion;
    private KotoAction? layeredAction;
    private static readonly int IdleState = Animator.StringToHash(ActionPlayer.BaseLayer + "idle");

    private static readonly string[] IdleClips =
    {
        "scratchV1", "sitV1", "lieDownStart", "oui",
        "non", "fly", "jumpV1", "sitV2",
    };
    private static readonly IdlePose[] IdlePoses = (IdlePose[])System.Enum.GetValues(typeof(IdlePose));
    private readonly int[] clipOrder = new int[IdleClips.Length];
    private readonly int[] poseOrder = new int[IdlePoses.Length];
    private int idleRoundIndex;
    private int idleClipIndex;
    private int idlePoseIndex;
    private int previousClip = -1;
    private int previousPose = -1;
    private int previewIndex;
    private bool previewRequested;

    private void Start()
    {
        player = GetComponent<ActionPlayer>();
        motion = new KotohaCuteMotion(player.Rig);
        controller = GetComponent<KotoMoguController>();
        voice = GetComponent<KotoMoguVoiceInput>();
        leap = GetComponent<PreviewLeapReceiver>();
        speaker = gameObject.AddComponent<AudioSource>();
        speaker.spatialBlend = 0f;
        controller.Brain.ActionStarted += PlayPetAction;
    }

    private void OnDisable() => motion?.Restore();

    private void OnDestroy()
    {
        if (controller != null && controller.Brain != null)
            controller.Brain.ActionStarted -= PlayPetAction;
        foreach (AudioClip clip in chirps.Values)
            Destroy(clip);
    }

    private void PlayPetAction(KotoAction action)
    {
        trackedAction = null;
        layeredAction = null;
        motion.Cancel();
        player.SetBool("sleeping", action == KotoAction.Sleep);
        if (action == KotoAction.Idle && reportingCompletion)
            return;

        if (action == KotoAction.IdlePlay)
        {
            PlayIdleVariation();
            return;
        }

        if (motion.TryBegin(action))
        {
            player.TryPlay("idle");
            layeredAction = action;
            controller.Brain.AwaitAnimation(action);
            return;
        }

        string clip = action switch
        {
            KotoAction.Greet => greetingReturn ? "bow" : "greet",
            KotoAction.Jump => "jumpV1",
            KotoAction.Eat => "oui",
            KotoAction.Happy => "oui",
            KotoAction.Sleep => "sleepV1",
            KotoAction.LookAround => "non",
            KotoAction.Hungry => "scratchV1",
            KotoAction.Weak => "lieDownV1",
            KotoAction.Bite => "jumpV2",
            KotoAction.PlayDead => "dieJump",
            KotoAction.Victory => "jumpV3",
            KotoAction.Roar => "non",
            KotoAction.Shy => "scratchV2",
            _ => "idle",
        };
        if (!PlayAnimatedAction(action, clip))
            return;
        if (action == KotoAction.Roar)
            PlayChirp("roar");
        else if (action == KotoAction.Bite)
            PlayChirp("curious");
    }

    private bool PlayAnimatedAction(KotoAction action, string clip)
    {
        if (!player.TryPlay(clip))
            return false;
        if (controller.Brain.IsBusy)
        {
            trackedAction = action;
            trackedState = Animator.StringToHash(ActionPlayer.BaseLayer + clip);
            enteredTrackedState = false;
            controller.Brain.AwaitAnimation(action);
        }
        return true;
    }

    private void PlayIdleVariation()
    {
        int clip = -1;
        int pose = -1;
        if (previewRequested)
        {
            // F8 walks through all poses and clips even if automatic idle moves are off.
            int choice = previewIndex;
            previewIndex = (previewIndex + 1) % (IdlePoses.Length + IdleClips.Length);
            if (choice < IdlePoses.Length)
                pose = choice;
            else
                clip = choice - IdlePoses.Length;
            Debug.Log($"[Kotoha Idle] {choice + 1}/{IdlePoses.Length + IdleClips.Length}: " +
                (pose >= 0 ? IdlePoses[pose].ToString() : IdleClips[clip]), this);
        }
        else
        {
            if (idleRoundIndex == 0)
            {
                Shuffle(clipOrder, previousClip);
                Shuffle(poseOrder, previousPose);
                idleClipIndex = idlePoseIndex = 0;
            }
            // Twelve small motions and eight full animations, never two full animations in a row.
            int beat = idleRoundIndex % 5;
            idleRoundIndex = (idleRoundIndex + 1) % (IdlePoses.Length + IdleClips.Length);
            if (beat == 1 || beat == 3)
            {
                clip = clipOrder[idleClipIndex++];
                previousClip = clip;
            }
            else
            {
                pose = poseOrder[idlePoseIndex++];
                previousPose = pose;
            }
        }

        if (pose >= 0 && motion.TryBeginIdle(IdlePoses[pose]))
        {
            player.TryPlay("idle");
            layeredAction = KotoAction.IdlePlay;
            controller.Brain.AwaitAnimation(KotoAction.IdlePlay);
            return;
        }

        PlayAnimatedAction(KotoAction.IdlePlay, clip >= 0 ? IdleClips[clip] : "oui");
    }

    private static void Shuffle(int[] order, int previous)
    {
        for (int i = 0; i < order.Length; i++)
            order[i] = i;
        for (int i = order.Length - 1; i > 0; i--)
        {
            int j = Random.Range(0, i + 1);
            (order[i], order[j]) = (order[j], order[i]);
        }
        if (order.Length > 1 && order[0] == previous)
            (order[0], order[1]) = (order[1], order[0]);
    }

    private void CheckActionPlayback()
    {
        if (!trackedAction.HasValue || !player.TryGetPlayback(out int current, out int next))
            return;
        if (current == trackedState || next == trackedState)
            enteredTrackedState = true;
        if (!enteredTrackedState || current != IdleState || next != 0)
            return;

        FinishPresentation(trackedAction.Value);
    }

    private void FinishPresentation(KotoAction action)
    {
        reportingCompletion = true;
        try { controller.Brain.CompleteAnimation(action); }
        finally { reportingCompletion = false; }
    }

    private void LateUpdate()
    {
        if (motion == null)
            return;
        if (layeredAction.HasValue)
        {
            bool complete = motion.Advance(Time.deltaTime, out string sound);
            if (sound != null)
                PlayChirp(sound);
            if (complete)
                FinishPresentation(layeredAction.Value);
        }

        bool idle = controller.Brain.Action == KotoAction.Idle &&
            player.TryGetPlayback(out int current, out int next) &&
            current == IdleState && next == 0;
        motion.Render(idle);
    }

    private void Update()
    {
        motion.Restore();
        CheckActionPlayback();
        if (!leap.ReceivingPackets || !leap.HasGestureData || leap.SecondsSinceLastPacket > 0.4f)
        {
            left.Reset();
            right.Reset();
        }
        else if (packetSerial != leap.PacketSerial)
        {
            packetSerial = leap.PacketSerial;
            string first = Observe(left, leap.LeftPose);
            string second = Observe(right, leap.RightPose);
            string gesture = first ?? second;
            if (gesture != null)
                controller.ReceiveGesture(gesture);
        }

        if (Keyboard.current?.f8Key.wasPressedThisFrame == true && !voice.IsInteracting)
        {
            previewRequested = true;
            try { controller.Brain.PreviewIdleAction(); }
            finally { previewRequested = false; }
        }

        if (returnUntil == 0f)
            return;
        if (Time.unscaledTime > returnUntil)
        {
            returnUntil = 0f;
            return;
        }
        if (voice.IsInteracting || (controller.Brain.Action != KotoAction.Idle &&
            !controller.Brain.IsAutonomousAction))
            return;

        greetingReturn = true;
        try
        {
            if (controller.Brain.Request(KotoAction.Greet, "returning visitor"))
                PlayChirp("happy");
        }
        finally
        {
            greetingReturn = false;
            returnUntil = 0f;
        }
    }

    private static string Observe(PreviewPoseLogic.Gate gate, PreviewLeapReceiver.LeapHand hand)
    {
        if (hand == null)
        {
            gate.Reset();
            return null;
        }

        string label = PreviewPoseLogic.Classify(hand.thumb, hand.index, hand.middle,
            hand.ring, hand.pinky, hand.grab, hand.tx, hand.ty, hand.tz);
        bool standard = label == "open_palm" || label == "fist" || label == "thumb_up";
        float hold = standard ? 0.22f : 0.40f;
        return gate.Observe(hand.id, label, Time.unscaledTime, hold, 0.18f) ? label : null;
    }

    public void OnExternalSleep()
    {
        if (controller != null && controller.Brain.Action != KotoAction.Sleep)
            controller.Brain.Request(KotoAction.Sleep, "external command");
    }

    public void OnExternalWake()
    {
        if (controller != null && controller.Brain.Action == KotoAction.Sleep)
            controller.Brain.Request(KotoAction.Idle, "external command");
    }

    public void OnFaceEvent(string label)
    {
        if (controller == null)
            return;
        if (label == "returning")
        {
            returnUntil = Time.unscaledTime + 6f;
            return;
        }
        if (voice.IsInteracting || Time.unscaledTime < faceReadyAt ||
            (controller.Brain.Action != KotoAction.Idle && !controller.Brain.IsAutonomousAction))
            return;
        KotoAction? action = label switch
        {
            "smile" => KotoAction.Happy,
            "mouth_open" or "surprised" => KotoAction.Jump,
            "wink" => KotoAction.Shy,
            "kiss" => KotoAction.Happy,
            "frown" => KotoAction.LookAround,
            _ => null,
        };
        if (action.HasValue && controller.Brain.Request(action.Value, "camera " + label))
            faceReadyAt = Time.unscaledTime + 2f;
    }

    public void PlayChirp(string mood)
    {
        if (speaker == null || voice == null ||
            (mood != "happy" && mood != "curious" && mood != "gentle" && mood != "roar"))
            return;
        if (!chirps.TryGetValue(mood, out AudioClip clip))
        {
            clip = MakeChirp(mood);
            chirps.Add(mood, clip);
        }
        voice.SuppressMicrophone(clip.length + 0.35f);
        speaker.Stop();
        speaker.PlayOneShot(clip, 0.65f);
    }

    private static AudioClip MakeChirp(string mood)
    {
        const int rate = 24000;
        int notes = mood == "happy" ? 3 : 2;
        const int hop = rate / 7;
        const int length = rate / 9;
        var samples = new float[notes * hop];
        for (int note = 0; note < notes; note++)
        {
            float phase = 0f;
            for (int i = 0; i < length; i++)
            {
                float t = (float)i / length;
                float pitch = mood switch
                {
                    "roar" => 400f - 45f * note - 85f * t,
                    "gentle" => 590f - 90f * note - 100f * t,
                    _ => 750f + 170f * note + (mood == "curious" ? 320f : 170f) * t,
                };
                phase += 2f * Mathf.PI * pitch / rate;
                float envelope = Mathf.Sin(Mathf.PI * t);
                float overtone = mood == "roar" ? 0.36f : 0.20f;
                samples[note * hop + i] = 0.32f * envelope * envelope *
                    (Mathf.Sin(phase) + overtone * Mathf.Sin(2f * phase));
            }
        }
        AudioClip clip = AudioClip.Create("Kotoha " + mood, samples.Length, 1, rate, false);
        clip.SetData(samples, 0);
        return clip;
    }
}
