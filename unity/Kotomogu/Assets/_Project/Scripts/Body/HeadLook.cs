using System.Collections.Generic;
using UnityEngine;

// コトハが、近くにいる人の顔のほうへ頭を向ける係。
// brain から {"type":"look","x":0.4,"y":0.5,"on":true} が 0.1秒ごとに届くと、CommandReceiver がここに渡す。
// x・y はカメラ（iPhone）の映像の中の顔の位置（0〜1、0.5 がまん中）。
//
// しくみ：動きに抗わず、動きの上に「向き」を足す。
//   毎コマ、Animator が動きのとおりに頭を置いたあと（LateUpdate）、その人のほうへ ○度 回して足す。
//   なので idle の小さなゆれは残ったまま、顔だけがその人のほうを向く。
//   首を大きく振る動き（non・oui・耳かき・眠る など）では、足す量をゆっくり 0 にして、動きにまかせる。
//   回す軸は「コトハの体の真上」（左右）と「体の横」（上下）。頭の骨は前に傾いているので、骨の向きでは回さない。
//
// エディタで試すとき：Play 中に、この部品の右上の「⋮」→「右を見る（試し）」など（5秒だけ見る）。
public class HeadLook : MonoBehaviour
{
    [Header("つなぐもの（空なら自動で探す）")]
    [SerializeField] private Animator animator;
    [Tooltip("頭の骨。空なら子の中から headBoneName の名前で探す")]
    [SerializeField] private Transform head;
    [SerializeField] private string headBoneName = "head";

    [Header("顔を見る動き（Animator のステート名。ここにない動きの間は見ない）")]
    [SerializeField] private List<string> lookStates = new List<string>
    {
        "idle", "sitV1", "sitV2", "sitV3", "sitting", "sitEnd", "greet", "bow", "jumpV1", "jumpV2",
    };

    [Header("向ける量（度）")]
    [Tooltip("左右にいちばん大きく向ける角度")]
    [SerializeField] private float maxYaw = 35f;
    [Tooltip("上下にいちばん大きく向ける角度")]
    [SerializeField] private float maxPitch = 15f;
    [Tooltip("カメラの映像の左はしから右はしまでが、何度に当たるか（iPhone の写る広さ）")]
    [SerializeField] private float yawPerScreen = 70f;
    [Tooltip("カメラの映像の上はしから下はしまでが、何度に当たるか")]
    [SerializeField] private float pitchPerScreen = 45f;

    [Header("向き（本番の置き場所で 1回確かめる）")]
    [Tooltip("右にいる人に、コトハが左を向いてしまうときにオンにする（ペッパーズゴーストの鏡・カメラの左右）")]
    [SerializeField] private bool flipX = false;
    [Tooltip("背の高い人に、コトハが下を向いてしまうときにオンにする")]
    [SerializeField] private bool flipY = false;

    [Header("速さ（秒）")]
    [Tooltip("顔を追う速さ。大きいほど、ゆっくりついてくる")]
    [SerializeField] private float followSeconds = 0.3f;
    [Tooltip("見る・見ないが切りかわるときに、何秒かけて向く・戻るか")]
    [SerializeField] private float fadeSeconds = 0.5f;
    [Tooltip("brain からこの秒数なにも届かなければ、見るのをやめる（brain やカメラが止まったとき）")]
    [SerializeField] private float timeoutSeconds = 1f;

    private readonly HashSet<int> lookHashes = new HashSet<int>();
    private bool on;               // brain が「見て」と言っているか
    private float lastMessageTime = -999f;
    private float targetYaw, targetPitch;   // 向きたい角度
    private float yaw, pitch;               // いまの角度（なめらかに追う）
    private float yawSpeed, pitchSpeed;     // SmoothDamp の作業用
    private float weight;          // どれだけ足すか（0 = 動きのまま、1 = その人を見る）

    // Animator が頭を書きかえなかったコマに、向きを重ねがけしないための記録
    private Quaternion lastWritten;
    private Quaternion lastAnimated;
    private bool hasWritten;

    private void Start()
    {
        if (animator == null) animator = GetComponentInChildren<Animator>();
        if (head == null)
        {
            foreach (var t in GetComponentsInChildren<Transform>(true))
            {
                if (t.name == headBoneName) { head = t; break; }
            }
        }
        if (head == null)
        {
            Debug.LogError($"[HeadLook] 頭の骨 '{headBoneName}' が見つかりません。顔は見ません", this);
            enabled = false;
            return;
        }
        foreach (var s in lookStates)
        {
            if (!string.IsNullOrEmpty(s)) lookHashes.Add(Animator.StringToHash(s));
        }
    }

    // brain からの知らせ。x・y は映像の中の顔の位置（0〜1）、on が false なら見るのをやめる
    public void SetTarget(float x, float y, bool look)
    {
        on = look;
        lastMessageTime = Time.time;
        if (!look) return;  // 見ないときは、最後の角度のまま戻っていく

        float dx = (Mathf.Clamp01(x) - 0.5f) * (flipX ? -1f : 1f);
        float dy = (0.5f - Mathf.Clamp01(y)) * (flipY ? -1f : 1f);  // 映像の y は下ほど大きい。上にいる人 → 上を向く
        targetYaw = Mathf.Clamp(dx * yawPerScreen, -maxYaw, maxYaw);
        targetPitch = Mathf.Clamp(dy * pitchPerScreen, -maxPitch, maxPitch);
    }

    // エディタでの試し（brain なしで 5秒だけ見る）
    [ContextMenu("右を見る（試し）")] private void TestRight() { TestLook(1f, 0.5f); }
    [ContextMenu("左を見る（試し）")] private void TestLeft() { TestLook(0f, 0.5f); }
    [ContextMenu("上を見る（試し）")] private void TestUp() { TestLook(0.5f, 0f); }
    [ContextMenu("下を見る（試し）")] private void TestDown() { TestLook(0.5f, 1f); }
    [ContextMenu("まっすぐ見る（試し）")] private void TestCenter() { TestLook(0.5f, 0.5f); }

    private void TestLook(float x, float y)
    {
        SetTarget(x, y, true);
        lastMessageTime = Time.time + 5f - timeoutSeconds;  // 5秒たつと、ふつうに戻る
    }

    // 今の動き（つなぎの途中なら、つなぎ先）が、顔を見る動きか
    private bool StateAllowsLook()
    {
        if (animator == null || animator.runtimeAnimatorController == null) return true;
        var info = animator.IsInTransition(0)
            ? animator.GetNextAnimatorStateInfo(0)
            : animator.GetCurrentAnimatorStateInfo(0);
        return lookHashes.Contains(info.shortNameHash);
    }

    // Animator が頭を置いたあとに、向きを足す
    private void LateUpdate()
    {
        bool fresh = Time.time - lastMessageTime <= timeoutSeconds;
        bool looking = on && fresh && StateAllowsLook();

        float step = fadeSeconds > 0f ? Time.deltaTime / fadeSeconds : 1f;
        weight = Mathf.MoveTowards(weight, looking ? 1f : 0f, step);

        if (looking)
        {
            yaw = Mathf.SmoothDamp(yaw, targetYaw, ref yawSpeed, followSeconds);
            pitch = Mathf.SmoothDamp(pitch, targetPitch, ref pitchSpeed, followSeconds);
        }

        // Animator がこのコマに頭を置き直さなかったとき（見えない間など）は、前の動きの向きから足す（重ねがけしない）
        Quaternion animated = head.localRotation;
        // （== はほぼ同じでも等しいとみなし、ゆっくりした動きを止めてしまうので、数をそのまま比べる）
        if (hasWritten && SameExactly(animated, lastWritten)) animated = lastAnimated;
        lastAnimated = animated;

        if (weight <= 0f)
        {
            head.localRotation = animated;
        }
        else
        {
            float w = Mathf.SmoothStep(0f, 1f, weight);
            Transform body = transform;
            Quaternion turn = Quaternion.AngleAxis(yaw * w, body.up) * Quaternion.AngleAxis(-pitch * w, body.right);
            Quaternion parent = head.parent != null ? head.parent.rotation : Quaternion.identity;
            Quaternion world = turn * (parent * animated);
            head.localRotation = Quaternion.Inverse(parent) * world;
        }

        lastWritten = head.localRotation;
        hasWritten = true;
    }

    private static bool SameExactly(Quaternion a, Quaternion b)
    {
        return a.x == b.x && a.y == b.y && a.z == b.z && a.w == b.w;
    }
}
