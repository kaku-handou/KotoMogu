using System.Net;
using System.Net.Sockets;
using System.Text;
using UnityEngine;

// Python（brain）から UDP で届く命令を受け取って、ActionPlayer に頼む係。
// Python の unity_link.py の「受け取る側」。命令の形は CLAUDE.md の表のとおり。
//
//   {"type": "play", "motion": "greet"}                   → 動きを再生する
//   {"type": "bool", "name": "sleeping", "value": true}     → スイッチを ON / OFF する
//   {"type": "look", "x": 0.4, "y": 0.5, "on": true}        → 近くの人の顔のほうへ頭を向ける（0.1秒ごと。HeadLook）
//   {"type": "cry", "kind": "happy"}                       → 鳴く。口も動く（VoicePlayer）
//
// "motion" と同じ名前の動画があれば、3D の動きのかわりに動画を流す（VideoActionPlayer）。
//
// 動きや動画が終わったら、Python に知らせる（ポート 5006）。
//   {"type": "finished", "motion": "greet"}
public class CommandReceiver : MonoBehaviour
{
    // 届く JSON の形。Python の dataclass と同じで、欄の名前を JSON のキーとそろえる。
    // 使わない欄は、届かなければ空（"" や false）のままになる。
    [System.Serializable]
    private class Command
    {
        public string type;    // 命令の種類（"play" / "bool" / "look" / "cry"）
        public string motion;  // play のとき：動きの名前（Python の unity_link.py の "motion" とそろえる）
        public string name;    // bool のとき：スイッチの名前
        public bool value;     // bool のとき：ON(true) / OFF(false)
        public float x = 0.5f; // look のとき：カメラの映像の中の顔の位置（0〜1）
        public float y = 0.5f;
        public bool on;        // look のとき：見る(true) / 見ない(false)
        public string kind;    // cry のとき：鳴き声の種類（"happy" など。音のファイル名の最初の「_」まで）
    }

    // Python に送る「終わったよ」の形
    [System.Serializable]
    private class FinishedMessage
    {
        public string type = "finished";
        public string motion;  // 終わった動きの名前
    }

    [SerializeField] private ActionPlayer player;
    [SerializeField] private VideoActionPlayer video;
    [SerializeField] private HeadLook look;         // 顔のほうへ頭を向ける係（空なら同じオブジェクトから探す）
    [SerializeField] private VoicePlayer voice;     // 鳴く係（空なら同じオブジェクトから探し、なければ付ける）
    [SerializeField] private int port = 5005;
    [SerializeField] private int finishedPort = 5006;

    private UdpClient client;

    // 送る用は、受け取る用と分ける。
    // Windows では、相手（brain）がいないときに送ると、同じ口の受け取りがエラーになるため
    private UdpClient sender;

    // Unity が最初に1回だけ呼ぶ。ポートを開いて待ち始める
    private void Start()
    {
        try
        {
            client = new UdpClient(new IPEndPoint(IPAddress.Loopback, port));
            Debug.Log($"[CommandReceiver] ポート {port} で待機中 ({gameObject.name})", this);
        }
        catch (SocketException e)
        {
            Debug.LogError(
                $"[CommandReceiver] ポート {port} を開けません ({gameObject.name}): {e.Message}\n" +
                "CommandReceiver がシーンに複数あるか、別の Unity / アプリが同じポートを使っています。",
                this);
            enabled = false;
            return;
        }

        sender = new UdpClient(AddressFamily.InterNetwork);
        if (look == null) look = GetComponent<HeadLook>();
        if (voice == null) voice = GetComponent<VoicePlayer>();
        if (voice == null) voice = gameObject.AddComponent<VoicePlayer>();
        player.Finished += OnBodyFinished;
        if (video != null) video.Finished += SendFinished;
    }

    // 3D の動きが終わった。動画のうしろで idle に戻っただけなら、知らせない
    private void OnBodyFinished(string motion)
    {
        if (video != null && video.IsPlaying) return;
        SendFinished(motion);
    }

    // 動きが終わったことを Python に知らせる
    private void SendFinished(string motion)
    {
        string json = JsonUtility.ToJson(new FinishedMessage { motion = motion });
        byte[] data = Encoding.UTF8.GetBytes(json);
        try
        {
            sender.Send(data, data.Length, new IPEndPoint(IPAddress.Loopback, finishedPort));
        }
        catch (SocketException e)
        {
            // brain が動いていなくても、コトハは止まらない
            Debug.LogWarning($"[CommandReceiver] finished を送れません: {e.Message}");
        }
    }

    // Unity が毎フレーム呼ぶ。届いている命令を全部取り出して処理する（待たない）
    private void Update()
    {
        if (client == null) return;

        while (client.Available > 0)
        {
            IPEndPoint from = null;
            byte[] data = client.Receive(ref from);
            string json = Encoding.UTF8.GetString(data);
            Handle(json);
        }
    }

    // 1つの命令を読んで、種類ごとに ActionPlayer に頼む
    private void Handle(string json)
    {
        Command cmd;
        try
        {
            cmd = JsonUtility.FromJson<Command>(json);
        }
        catch (System.Exception e)
        {
            Debug.LogWarning($"[CommandReceiver] JSON として読めません: {json} ({e.Message})");
            return;
        }

        if (cmd == null)
        {
            Debug.LogWarning($"[CommandReceiver] 空の命令: {json}");
        }
        else if (cmd.type == "play")
        {
            Play(cmd.motion);
        }
        else if (cmd.type == "look")
        {
            if (look != null) look.SetTarget(cmd.x, cmd.y, cmd.on);  // 0.1秒ごとに来るので、つながっていなくても何も言わない
        }
        else if (cmd.type == "cry")
        {
            voice.Play(cmd.kind);
        }
        else if (cmd.type == "bool")
        {
            player.SetBool(cmd.name, cmd.value);
        }
        else
        {
            // 知らない命令が来ても止まらない（protocol.md の約束）
            Debug.LogWarning($"[CommandReceiver] 知らない type: {cmd.type}");
        }
    }

    // 名前が動画にあれば動画、なければ 3D の動きを出す
    private void Play(string motion)
    {
        if (video != null && video.IsPlaying)
        {
            // 動画は最後まで流す
            Debug.Log($"[CommandReceiver] 動画の途中なので '{motion}' は出しません");
        }
        else if (video != null && video.Has(motion))
        {
            video.Play(motion);
            player.Play("idle");  // 動画が終わったときに自然につながるように、うしろで立っておく
        }
        else if (!player.Play(motion))
        {
            SendFinished(motion);  // 動画も動きもない。brain を待たせないように、すぐ「終わった」と返す
        }
    }

    // オブジェクトが消えるとき（Play を止めたときなど）にポートを閉じる
    private void OnDestroy()
    {
        if (player != null) player.Finished -= OnBodyFinished;
        if (video != null) video.Finished -= SendFinished;
        client?.Close();
        sender?.Close();
    }
}
