using System.Net;
using System.Net.Sockets;
using System.Text;
using UnityEngine;

// Python（brain）から UDP で届く命令を受け取って、ActionPlayer に頼む係。
// Python の unity_link.py の「受け取る側」。命令の形は CLAUDE.md の表のとおり。
//
//   {"type": "play", "motion": "greet"}                   → 動きを再生する
//   {"type": "bool", "name": "sleeping", "value": true}     → スイッチを ON / OFF する
public class CommandReceiver : MonoBehaviour
{
    // 届く JSON の形。Python の dataclass と同じで、欄の名前を JSON のキーとそろえる。
    // 使わない欄は、届かなければ空（"" や false）のままになる。
    [System.Serializable]
    private class Command
    {
        public string type;    // 命令の種類（"play" / "bool"）
        public string motion;  // play のとき：動きの名前（Python の unity_link.py の "motion" とそろえる）
        public string name;    // bool のとき：スイッチの名前
        public bool value;     // bool のとき：ON(true) / OFF(false)
    }

    [SerializeField] private ActionPlayer player;
    [SerializeField] private int port = 5005;

    private UdpClient client;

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
        }
    }

    // Unity が毎フレーム呼ぶ。届いている命令を全部取り出して処理する（待たない）
    private void Update()
    {
        if (client == null) return;

        while (client.Available > 0)
        {
            IPEndPoint sender = null;
            byte[] data = client.Receive(ref sender);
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
            player.Play(cmd.motion);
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

    // オブジェクトが消えるとき（Play を止めたときなど）にポートを閉じる
    private void OnDestroy()
    {
        client?.Close();
    }
}
