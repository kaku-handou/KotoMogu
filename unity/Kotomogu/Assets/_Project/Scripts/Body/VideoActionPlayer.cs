using System.Collections;
using System.IO;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Video;

// 動画を流す係。3D のコトハの上に動画を重ねて、終わったら消す。
//
// 動画の足し方：Assets/StreamingAssets/videos に MP4 を入れるだけ。
// 拡張子を取ったファイル名が、そのまま命令の名前になる（eat1.mp4 → "eat1"）。
// exe では Kotomogu_Data/StreamingAssets/videos に入れれば、作り直さなくても足せる。
public class VideoActionPlayer : MonoBehaviour
{
    [SerializeField] private VideoPlayer player;   // 動画を再生する部品
    [SerializeField] private RawImage screen;      // 動画を映す画面（View_Video）
    [SerializeField] private float fadeSeconds = 0.3f;

    // 準備や再生がこの秒数だけ進まなかったら、あきらめて 3D に戻る
    private const float StuckSeconds = 5f;

    // 動画が終わって 3D に戻ったときに知らせる。渡すのは動画の名前
    public event System.Action<string> Finished;

    public bool IsPlaying { get; private set; }

    // 動画が 3D のコトハをすっかりおおっているか（Departure が、この間にコトハを消す）
    public bool Covering => screen.enabled && screen.color.a >= 0.99f;

    private bool reachedEnd;
    private bool failed;

    private void Awake()
    {
        player.playOnAwake = false;
        player.isLooping = false;
        player.loopPointReached += _ => reachedEnd = true;
        player.errorReceived += (_, message) =>
        {
            Debug.LogWarning($"[VideoActionPlayer] 動画のエラー: {message}");
            failed = true;
        };
        screen.enabled = false;
    }

    // その名前の動画がフォルダにあるか
    public bool Has(string videoName)
    {
        return !string.IsNullOrEmpty(videoName) && File.Exists(PathOf(videoName));
    }

    // 動画を流す。前の動画の途中なら何もしない
    public void Play(string videoName)
    {
        if (IsPlaying) return;
        IsPlaying = true;
        StartCoroutine(Run(videoName));
    }

    private IEnumerator Run(string videoName)
    {
        reachedEnd = false;
        failed = false;

        // 1. 読み込む。この間はまだ 3D が見えている
        player.source = VideoSource.Url;
        player.url = PathOf(videoName);
        player.Prepare();
        float waited = 0f;
        while (!player.isPrepared && !failed && waited < StuckSeconds)
        {
            waited += Time.unscaledDeltaTime;
            yield return null;
        }

        if (player.isPrepared && !failed)
        {
            // 2. 前の動画の絵が見えないように黒くしてから流し、ふわっと出す
            ClearTexture();
            player.Play();
            yield return WaitWhilePlaying(untilFrame: 1);
            SetAlpha(0f);
            screen.enabled = true;
            yield return Fade(0f, 1f);

            // 3. 最後まで待って、ふわっと消す
            yield return WaitWhilePlaying(untilFrame: long.MaxValue);
            yield return Fade(1f, 0f);
        }
        else
        {
            Debug.LogWarning($"[VideoActionPlayer] 動画 '{videoName}' を流せません");
        }

        screen.enabled = false;
        player.Stop();
        IsPlaying = false;
        Finished?.Invoke(videoName);
    }

    // 指定のコマか、動画の終わりまで待つ。同じコマのまま止まってしまったら、待つのをやめる
    private IEnumerator WaitWhilePlaying(long untilFrame)
    {
        long lastFrame = -1;
        float stuck = 0f;
        while (!reachedEnd && !failed && player.frame < untilFrame)
        {
            if (player.frame != lastFrame)
            {
                lastFrame = player.frame;
                stuck = 0f;
            }
            else
            {
                stuck += Time.unscaledDeltaTime;
                if (stuck > StuckSeconds)
                {
                    Debug.LogWarning("[VideoActionPlayer] 動画が進まないので、3D に戻します");
                    yield break;
                }
            }
            yield return null;
        }
    }

    private IEnumerator Fade(float from, float to)
    {
        for (float t = 0f; t < fadeSeconds; t += Time.unscaledDeltaTime)
        {
            SetAlpha(Mathf.Lerp(from, to, t / fadeSeconds));
            yield return null;
        }
        SetAlpha(to);
    }

    private void SetAlpha(float alpha)
    {
        Color color = screen.color;
        color.a = alpha;
        screen.color = color;
    }

    private void ClearTexture()
    {
        RenderTexture before = RenderTexture.active;
        RenderTexture.active = player.targetTexture;
        GL.Clear(true, true, Color.black);
        RenderTexture.active = before;
    }

    private static string PathOf(string videoName)
    {
        return Path.Combine(Application.streamingAssetsPath, "videos", videoName + ".mp4");
    }
}
