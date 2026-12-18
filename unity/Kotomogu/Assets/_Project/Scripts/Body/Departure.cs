using System.Collections;
using UnityEngine;

// コトハが 2127年へ飛び立って舞台からいなくなり、また戻ってくる係（順4）。
// brain から {"type":"bool","name":"away","value":true/false} が届くと、CommandReceiver がここに渡す。
//
//   away = true  … 舞台の 3D のコトハを見えなくする。
//                  brain は同時に羽ばたく動画（fly1）を頼むので、動画がコトハをおおったところで消す
//                  （動画が終わってふわっと消えると、舞台はからっぽ＝コトハは 2127年にいる）。
//                  動画がないときは、コトハが小さくなって消える。
//   away = false … コトハが戻る。brain は同時に飛んでくる動画（fly1_back。fly1 の逆再生）を頼むので、
//                  動画がコトハをおおっている間に 3D のコトハを戻す（動画がふわっと消えると、そこにコトハがいる）。
//                  動画がないときは、コトハがぽんと現れる。
//
// エディタで試すとき：Play 中に、この部品の右上の「⋮」→「飛び立つ（試し）」「戻る（試し）」。
public class Departure : MonoBehaviour
{
    [SerializeField] private Transform kotoha;              // コトハ（Hierarchy の Kotoha をドラッグ）
    [SerializeField] private VideoActionPlayer video;       // 動画を流す係（CommandReceiver の Video 欄と同じもの）

    [Header("秒数（会場で変えてよい）")]
    [SerializeField] private float waitVideoSeconds = 0.3f; // 飛び立つ・戻る：羽ばたく動画が始まるかを待つ秒数
    [SerializeField] private float shrinkSeconds = 0.6f;    // 飛び立つ：動画がないとき、小さくなって消える秒数
    [SerializeField] private float growSeconds = 0.8f;      // 戻る：ぽんと現れる秒数
    [SerializeField] private float maxAwaySeconds = 90f;    // brain から「戻れ」が来なくても、この秒数で自分で戻る

    public bool IsAway { get; private set; }

    private Renderer[] bodies;     // コトハの体（いない間は見えなくする）
    private Vector3 baseScale;     // もとの大きさ
    private float scale = 1f;      // いまの大きさ（もとの何倍か）
    private bool holdScale;        // 大きさを毎フレームかけ直すか（Animator が大きさを書きかえても負けないように）
    private Coroutine running;
    private float awaySince;

    private void Start()
    {
        if (kotoha == null)
        {
            Debug.LogWarning("[Departure] Kotoha がつながっていません。飛び立つ・戻るはしません");
            enabled = false;
            return;
        }
        bodies = kotoha.GetComponentsInChildren<Renderer>(true);
        baseScale = kotoha.localScale;
    }

    // brain からの合図。true で飛び立つ、false で戻る
    public void SetAway(bool away)
    {
        if (!enabled || away == IsAway) return;
        IsAway = away;
        if (running != null) StopCoroutine(running);
        running = StartCoroutine(away ? Leave() : Return());
    }

    [ContextMenu("飛び立つ（試し）")] private void TestLeave() { SetAway(true); }
    [ContextMenu("戻る（試し）")] private void TestReturn() { SetAway(false); }

    private IEnumerator Leave()
    {
        awaySince = Time.unscaledTime;

        // 1. 羽ばたく動画が始まるかを少し待つ（brain は動画と away を続けて送る）
        for (float t = 0f; t < waitVideoSeconds && !VideoRunning(); t += Time.unscaledDeltaTime) yield return null;

        // 2. 動画があれば、動画がコトハをおおいきるまで待って、そっと消す（見ている人には分からない）
        while (VideoRunning() && !video.Covering) yield return null;
        if (video != null && video.Covering)
        {
            ShowBody(false);
            running = null;
            yield break;
        }

        // 3. 動画がない（まだ作っていない・読めない）ときは、小さくなって消える
        holdScale = true;
        float from = scale;
        for (float t = 0f; t < shrinkSeconds; t += Time.unscaledDeltaTime)
        {
            float p = t / shrinkSeconds;
            scale = Mathf.Lerp(from, 0f, p * p);   // だんだん速く
            yield return null;
        }
        scale = 0f;
        ShowBody(false);
        running = null;
    }

    private IEnumerator Return()
    {
        // 1. 飛んでくる動画が始まるかを少し待つ（brain は動画と away を続けて送る）
        for (float t = 0f; t < waitVideoSeconds && !VideoRunning(); t += Time.unscaledDeltaTime) yield return null;

        // 2. 動画があれば、動画がコトハをおおいきったところで、もとの大きさのコトハをそっと戻す
        while (VideoRunning() && !video.Covering) yield return null;
        if (video != null && video.Covering)
        {
            scale = 1f;
            holdScale = false;
            kotoha.localScale = baseScale;
            ShowBody(true);
            running = null;
            yield break;
        }

        // 3. 動画がないときは、どちらの消え方のあとでも、0 からふくらませる
        scale = 0f;
        holdScale = true;
        ShowBody(true);
        for (float t = 0f; t < growSeconds; t += Time.unscaledDeltaTime)
        {
            float p = t / growSeconds;
            scale = 1f + 2.2f * Mathf.Pow(p - 1f, 3) + 1.2f * Mathf.Pow(p - 1f, 2);   // 少し大きくなって、もとに戻る
            yield return null;
        }
        scale = 1f;
        kotoha.localScale = baseScale;
        holdScale = false;
        running = null;
    }

    private bool VideoRunning()
    {
        return video != null && video.IsPlaying;
    }

    private void LateUpdate()
    {
        // Animator のあとに大きさをかけ直す（動きが大きさを書きかえても、こちらが勝つ）
        if (holdScale) kotoha.localScale = baseScale * Mathf.Max(0f, scale);

        // brain から「戻れ」が来なくても、長く消えたままにしない
        if (IsAway && running == null && Time.unscaledTime - awaySince > maxAwaySeconds)
        {
            Debug.LogWarning("[Departure] brain から「戻る」が来ないので、自分で戻ります");
            SetAway(false);
        }
    }

    private void ShowBody(bool show)
    {
        foreach (Renderer r in bodies)
        {
            if (r != null) r.enabled = show;
        }
    }
}
