using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// ブレンドシェイプ (既定: "EyeBlinking") を動かして、ランダムな間隔で瞬きさせる。
/// Kotoha のルート (Animator と同じオブジェクト) に付ければ、子の SkinnedMeshRenderer を自動で探す。
/// </summary>
public class Blinker : MonoBehaviour
{
    public enum EyeMode
    {
        Blink,   // ランダムに瞬きする
        Closed,  // 目を閉じたまま
        Off,     // 何もしない (目は開いたまま / アニメーション側の目の動きを優先)
    }

    [System.Serializable]
    public class StateRule
    {
        [Tooltip("Animator のステート名 (例: sleepV1)")]
        public string stateName;
        public EyeMode mode = EyeMode.Closed;
    }

    [Header("モーションごとの設定")]
    [SerializeField] private Animator animator;
    [Tooltip("ここに書いていないステートは defaultMode になる")]
    [SerializeField] private EyeMode defaultMode = EyeMode.Blink;
    [SerializeField] private List<StateRule> stateRules = new List<StateRule>();

    [Header("対象")]
    [SerializeField] private string blendShapeName = "EyeBlinking";
    [Tooltip("空なら子オブジェクトから blendShapeName を持つものを自動で探す")]
    [SerializeField] private SkinnedMeshRenderer targetRenderer;
    [SerializeField, Range(0f, 100f)] private float closedWeight = 100f;

    [Header("間隔 (秒)")]
    [SerializeField] private float minInterval = 2f;
    [SerializeField] private float maxInterval = 6f;
    [SerializeField, Range(0f, 1f)] private float doubleBlinkChance = 0.2f;

    [Header("1回の瞬きの速さ (秒)")]
    [SerializeField] private float closeSeconds = 0.06f;
    [SerializeField] private float holdSeconds = 0.04f;
    [SerializeField] private float openSeconds = 0.12f;

    [Header("眠るときに目をとじる・起きるときに開く速さ (秒)")]
    [SerializeField] private float eyeFadeSeconds = 0.5f;

    /// <summary>true の間は目を閉じたまま (寝ている動きなどで使う)</summary>
    public bool KeepClosed { get; set; }

    private readonly Dictionary<int, EyeMode> ruleByHash = new Dictionary<int, EyeMode>();
    private EyeMode lastMode = EyeMode.Blink;
    private int shapeIndex = -1;
    private float nextBlinkTime;
    private float blinkStartTime = -1f;
    private int blinksLeft;
    private float closedAmount; // 0 = 開いている、1 = とじている (眠るとき用)
    private float lastBlinkAmount; // 前のフレームのまばたきのとじ具合

    private float BlinkLength => closeSeconds + holdSeconds + openSeconds;

    private void Start()
    {
        if (targetRenderer == null)
        {
            foreach (var r in GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (r.sharedMesh != null && r.sharedMesh.GetBlendShapeIndex(blendShapeName) >= 0)
                {
                    targetRenderer = r;
                    break;
                }
            }
        }

        if (targetRenderer != null && targetRenderer.sharedMesh != null)
        {
            shapeIndex = targetRenderer.sharedMesh.GetBlendShapeIndex(blendShapeName);
        }

        if (shapeIndex < 0)
        {
            Debug.LogError($"[Blinker] ブレンドシェイプ '{blendShapeName}' が見つかりません。", this);
            enabled = false;
            return;
        }

        if (animator == null) animator = GetComponentInChildren<Animator>();
        foreach (var rule in stateRules)
        {
            if (!string.IsNullOrEmpty(rule.stateName))
                ruleByHash[Animator.StringToHash(rule.stateName)] = rule.mode;
        }

        ScheduleNext();
    }

    /// <summary>今の Animator のステート (遷移中なら遷移先) に対応するモード</summary>
    private EyeMode CurrentMode()
    {
        if (animator == null || animator.runtimeAnimatorController == null) return defaultMode;

        var info = animator.IsInTransition(0)
            ? animator.GetNextAnimatorStateInfo(0)
            : animator.GetCurrentAnimatorStateInfo(0);

        return ruleByHash.TryGetValue(info.shortNameHash, out var mode) ? mode : defaultMode;
    }

    /// <summary>今すぐ1回瞬きする (外部から呼べる)</summary>
    public void Blink()
    {
        blinksLeft = 1;
        blinkStartTime = Time.time;
    }

    // Animator が Update 後に値を書き換えることがあるので、その後の LateUpdate で上書きする
    private void LateUpdate()
    {
        EyeMode mode = KeepClosed ? EyeMode.Closed : CurrentMode();
        EyeMode prevMode = lastMode;
        lastMode = mode;

        if (mode == EyeMode.Off)
        {
            // 切り替わった瞬間だけ目を開けておき、あとはアニメーションに任せる
            if (prevMode != EyeMode.Off) targetRenderer.SetBlendShapeWeight(shapeIndex, 0f);
            blinkStartTime = -1f;
            closedAmount = 0f;
            return;
        }

        if (prevMode != EyeMode.Blink && mode == EyeMode.Blink) ScheduleNext();

        // まばたきの途中で眠り始めたら、そのとじ具合から続けてとじる (一瞬開くのを防ぐ)
        if (mode == EyeMode.Closed && blinkStartTime >= 0f)
            closedAmount = Mathf.Max(closedAmount, lastBlinkAmount);

        // 眠る・起きるときは、目を eyeFadeSeconds かけてゆっくりとじる・開く
        float target = mode == EyeMode.Closed ? 1f : 0f;
        float step = eyeFadeSeconds > 0f ? Time.deltaTime / eyeFadeSeconds : 1f;
        closedAmount = Mathf.MoveTowards(closedAmount, target, step);

        float blinkAmount = 0f;

        if (mode == EyeMode.Closed)
        {
            blinkStartTime = -1f;
        }
        else
        {
            // 目が開ききるまでは、まばたきを始めない
            if (blinkStartTime < 0f && closedAmount <= 0f && Time.time >= nextBlinkTime)
            {
                blinksLeft = Random.value < doubleBlinkChance ? 2 : 1;
                blinkStartTime = Time.time;
            }

            if (blinkStartTime >= 0f) blinkAmount = EvaluateBlink(Time.time - blinkStartTime);
        }
        lastBlinkAmount = blinkAmount;

        float eased = Mathf.SmoothStep(0f, 1f, closedAmount);
        targetRenderer.SetBlendShapeWeight(shapeIndex, closedWeight * Mathf.Max(eased, blinkAmount));
    }

    /// <summary>瞬き開始からの経過時間 t に対して 0 (開) 〜 1 (閉) を返す</summary>
    private float EvaluateBlink(float t)
    {
        if (t >= BlinkLength)
        {
            blinksLeft--;
            if (blinksLeft > 0)
            {
                blinkStartTime = Time.time; // 続けてもう1回
            }
            else
            {
                blinkStartTime = -1f;
                ScheduleNext();
            }
            return 0f;
        }

        if (t < closeSeconds) return Mathf.SmoothStep(0f, 1f, t / closeSeconds);
        t -= closeSeconds;
        if (t < holdSeconds) return 1f;
        t -= holdSeconds;
        return Mathf.SmoothStep(1f, 0f, t / openSeconds);
    }

    private void ScheduleNext()
    {
        nextBlinkTime = Time.time + Random.Range(minInterval, maxInterval);
    }
}
