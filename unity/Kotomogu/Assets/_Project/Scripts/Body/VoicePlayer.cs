using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Text;
using UnityEngine;
using UnityEngine.Networking;

// コトハの鳴き声を流して、音の大きさに合わせて口を動かす係。
// brain から {"type":"cry","kind":"happy"} が届くと、CommandReceiver がここに渡す。
//
// 鳴き声の足し方：Assets/StreamingAssets/voices に音のファイル（WAV・OGG・MP3）を入れるだけ。
//   ファイル名の最初の「_」までが、鳴き声の種類になる（happy_1.wav → happy）。同じ種類が何本かあれば、くじで 1本選ぶ。
//   exe では Kotomogu_Data/StreamingAssets/voices に入れれば、作り直さなくても足せる（起動し直すと読みこむ）。
//
// 口の形は、鳴き声の種類ごとに決まっている（下の mouths）。
//   毎コマ、Animator が顔を置いたあと（LateUpdate）に口の形を上書きする。鳴き終わったら、動きにまかせる。
//
// 鳴いている間、耳（perception/voice.py）が自分の声を聞かないように、いつまで鳴くかをポート 5009 に知らせる。
//
// この部品は、付いていなければ CommandReceiver が自動で付ける。口の形や開き方を変えたいときは、
// CommandReceiver と同じオブジェクトに自分で付ければ、Inspector で選び直せる。
// エディタで試すとき：Play 中に、この部品の右上の「⋮」→「うれしい声で鳴く（試し）」など。
public class VoicePlayer : MonoBehaviour
{
    [Serializable]
    public class Mouth
    {
        [Tooltip("鳴き声の種類（ファイル名の最初の「_」まで）")]
        public string kind;
        [Tooltip("口の形（シェイプキーの名前）")]
        public string shape;
        [Tooltip("いちばん大きい音のとき、どこまで開くか（0〜100）")]
        [Range(0f, 100f)] public float open = 100f;
    }

    [Header("鳴き声の種類と、口の形")]
    [SerializeField] private List<Mouth> mouths = new List<Mouth>
    {
        new Mouth { kind = "happy", shape = "口のDの形", open = 100f },     // うれしい・楽しい
        new Mouth { kind = "sad",   shape = "口のOの形", open = 100f },     // かなしい
        new Mouth { kind = "howl",  shape = "口のOの形", open = 100f },     // 遠吠え（音がなければ sad を使う）
        new Mouth { kind = "cold",  shape = "口の↓のVの形", open = 60f },  // そっけない（大きく動くと元気に見えるので小さめ）
    };

    [Header("音")]
    [Range(0f, 1f)] [SerializeField] private float volume = 1f;

    [Header("口の動き（秒）")]
    [Tooltip("口が開く速さ。小さいほど速い")]
    [SerializeField] private float openSeconds = 0.05f;
    [Tooltip("口が閉じる速さ")]
    [SerializeField] private float closeSeconds = 0.12f;

    [Header("耳（voice.py）に知らせる番号")]
    [SerializeField] private int earPort = 5009;

    // 読みこんだ鳴き声。levels は、0.01秒ごとの音の大きさ（いちばん大きい所が 1）
    private class Cry
    {
        public AudioClip clip;
        public float[] levels;
    }

    [Serializable]
    private class CryingMessage
    {
        public string type = "crying";
        public double until;   // 鳴き終わる時刻（Python の time.time() と同じ数え方）
    }

    private const float LevelSeconds = 0.01f;

    private readonly Dictionary<string, List<Cry>> cries = new Dictionary<string, List<Cry>>();
    private readonly List<(SkinnedMeshRenderer mesh, int index, string shape)> shapes =
        new List<(SkinnedMeshRenderer, int, string)>();
    private AudioSource source;
    private UdpClient sender;
    private Cry current;          // 今の（最後の）鳴き声
    private Mouth mouth;          // 今の口の形
    private float endTime;        // 音が進まなくても、この時刻には鳴き終わったことにする
    private bool sounding;        // 音が出ているか
    private float amount;         // 口の開き具合（0〜1）

    /// <summary>今の口の開き具合（0〜1）。確かめる用</summary>
    public float MouthAmount => amount;

    public bool IsCrying => sounding;

    private void Awake()
    {
        source = gameObject.AddComponent<AudioSource>();
        source.playOnAwake = false;
        source.loop = false;
        source.spatialBlend = 0f;   // どこにいても同じ大きさで聞こえる
        sender = new UdpClient(AddressFamily.InterNetwork);
    }

    private IEnumerator Start()
    {
        FindShapes();
        yield return LoadAll();
    }

    // 口の形を持っている部品を、子の中から全部探す
    private void FindShapes()
    {
        var found = new HashSet<string>();
        var meshes = GetComponentsInChildren<SkinnedMeshRenderer>(true);
        foreach (var m in mouths)
        {
            if (string.IsNullOrEmpty(m.shape) || !found.Add(m.shape)) continue;
            int before = shapes.Count;
            foreach (var mesh in meshes)
            {
                int index = mesh.sharedMesh != null ? mesh.sharedMesh.GetBlendShapeIndex(m.shape) : -1;
                if (index >= 0) shapes.Add((mesh, index, m.shape));
            }
            if (shapes.Count == before)
                Debug.LogWarning($"[VoicePlayer] 口の形 '{m.shape}' が見つかりません。音だけ流します", this);
        }
    }

    // voices フォルダの音を、全部読みこんでおく（鳴くときに待たないように）
    private IEnumerator LoadAll()
    {
        string folder = Path.Combine(Application.streamingAssetsPath, "voices");
        if (!Directory.Exists(folder))
        {
            Debug.LogWarning($"[VoicePlayer] 鳴き声のフォルダがありません: {folder}");
            yield break;
        }

        string[] files = Directory.GetFiles(folder);
        Array.Sort(files, StringComparer.Ordinal);
        int count = 0;
        foreach (string file in files)
        {
            AudioType type = TypeOf(file);
            if (type == AudioType.UNKNOWN) continue;

            using (var request = UnityWebRequestMultimedia.GetAudioClip(new Uri(file).AbsoluteUri, type))
            {
                yield return request.SendWebRequest();
                AudioClip clip = null;
                float[] levels = null;
                try
                {
                    if (request.result == UnityWebRequest.Result.Success)
                    {
                        clip = DownloadHandlerAudioClip.GetContent(request);
                        levels = LevelsOf(clip);
                    }
                }
                catch (Exception e)
                {
                    Debug.LogWarning($"[VoicePlayer] {Path.GetFileName(file)}: {e.Message}");
                }
                if (levels == null)
                {
                    Debug.LogWarning($"[VoicePlayer] 鳴き声 '{Path.GetFileName(file)}' を読めません。飛ばします {request.error}");
                    continue;
                }

                string kind = Path.GetFileNameWithoutExtension(file).Split('_')[0].ToLowerInvariant();
                if (!cries.TryGetValue(kind, out var list)) cries[kind] = list = new List<Cry>();
                list.Add(new Cry { clip = clip, levels = levels });
                count++;
            }
        }
        Debug.Log($"[VoicePlayer] 鳴き声を {count} こ読みこみました（{string.Join("・", cries.Keys)}）");
    }

    private static AudioType TypeOf(string file)
    {
        switch (Path.GetExtension(file).ToLowerInvariant())
        {
            case ".wav": return AudioType.WAV;
            case ".ogg": return AudioType.OGGVORBIS;
            case ".mp3": return AudioType.MPEG;
            default: return AudioType.UNKNOWN;   // .meta など
        }
    }

    // 0.01秒ごとの音の大きさ。いちばん大きい所を 1 にそろえるので、小さく録れた音でも口は開く
    private static float[] LevelsOf(AudioClip clip)
    {
        if (clip == null || clip.samples == 0) return null;
        var data = new float[clip.samples * clip.channels];
        if (!clip.GetData(data, 0)) return null;

        int step = Mathf.Max(1, Mathf.RoundToInt(clip.frequency * LevelSeconds)) * clip.channels;
        var levels = new float[(data.Length + step - 1) / step];
        float max = 0f;
        for (int i = 0; i < levels.Length; i++)
        {
            int from = i * step, to = Mathf.Min(from + step, data.Length);
            float sum = 0f;
            for (int j = from; j < to; j++) sum += data[j] * data[j];
            levels[i] = Mathf.Sqrt(sum / (to - from));
            max = Mathf.Max(max, levels[i]);
        }
        if (max <= 0.0001f) return null;   // 音が入っていない
        for (int i = 0; i < levels.Length; i++) levels[i] /= max;
        return levels;
    }

    /// <summary>鳴く。前の鳴き声の途中なら何もしない</summary>
    public void Play(string kind)
    {
        if (sounding || string.IsNullOrEmpty(kind)) return;
        if (!cries.TryGetValue(kind, out var list) && !(kind == "howl" && cries.TryGetValue("sad", out list)))
        {
            Debug.LogWarning($"[VoicePlayer] '{kind}' の鳴き声がありません（voices に {kind}_1.wav などを入れる）");
            return;
        }

        // 何本かあれば、前と同じものは続けて出さない
        int pick = UnityEngine.Random.Range(0, list.Count);
        if (list.Count > 1 && list[pick] == current)
            pick = (pick + UnityEngine.Random.Range(1, list.Count)) % list.Count;

        CloseMouth();   // 前の鳴き声の口が閉じきっていなければ、ここで閉じる（形が混ざらないように）
        current = list[pick];
        mouth = mouths.Find(m => m.kind == kind);
        TellEar(current.clip.length);   // 音が出る前に、耳に知らせる
        source.clip = current.clip;
        source.volume = volume;
        source.Play();
        sounding = true;
        endTime = Time.unscaledTime + current.clip.length + 0.5f;
        Debug.Log($"[VoicePlayer] 鳴く: {kind}（{current.clip.length:0.0}秒）");
    }

    private void TellEar(float seconds)
    {
        double now = (DateTime.UtcNow - new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalSeconds;
        byte[] data = Encoding.UTF8.GetBytes(JsonUtility.ToJson(new CryingMessage { until = now + seconds }));
        try
        {
            sender.Send(data, data.Length, new IPEndPoint(IPAddress.Loopback, earPort));
        }
        catch (SocketException e)
        {
            // 耳が動いていなくても、コトハは鳴ける
            Debug.LogWarning($"[VoicePlayer] 耳に知らせられません: {e.Message}");
        }
    }

    // Animator が顔を置いたあとに、口の形を上書きする
    private void LateUpdate()
    {
        if (sounding && (!source.isPlaying || Time.unscaledTime > endTime))
        {
            source.Stop();
            sounding = false;
        }
        if (!sounding && amount <= 0f) return;   // 鳴いていない。口は動きにまかせる

        float target = 0f;
        if (sounding)
        {
            int i = Mathf.Clamp((int)(source.time / LevelSeconds), 0, current.levels.Length - 1);
            target = Mathf.Sqrt(current.levels[i]);   // 小さめの音でも、口が動いて見えるように
        }

        float seconds = target > amount ? openSeconds : closeSeconds;
        amount = seconds > 0f ? Mathf.MoveTowards(amount, target, Time.deltaTime / seconds) : target;
        SetMouth();
    }

    private void SetMouth()
    {
        foreach (var (mesh, index, shape) in shapes)
        {
            bool mine = mouth != null && shape == mouth.shape;
            mesh.SetBlendShapeWeight(index, mine ? mouth.open * amount : 0f);   // ほかの口の形は 0 にして、混ざらないようにする
        }
    }

    private void CloseMouth()
    {
        if (amount <= 0f) return;
        amount = 0f;
        SetMouth();
    }

    private void OnDestroy()
    {
        sender?.Close();
    }

    // エディタでの試し（brain なしで鳴く）
    [ContextMenu("うれしい声で鳴く（試し）")] private void TestHappy() { Play("happy"); }
    [ContextMenu("かなしい声で鳴く（試し）")] private void TestSad() { Play("sad"); }
    [ContextMenu("遠吠えする（試し）")] private void TestHowl() { Play("howl"); }
    [ContextMenu("そっけなく鳴く（試し）")] private void TestCold() { Play("cold"); }
}
