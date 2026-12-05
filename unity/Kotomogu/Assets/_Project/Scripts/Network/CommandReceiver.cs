using System;
using System.Net;
using System.Net.Sockets;
using System.Text;
using UnityEngine;

public class CommandReceiver : MonoBehaviour
{
    [Serializable]
    private class Command
    {
        public string type;
        public string action;
        public string name;
        public bool value;
    }

    [SerializeField] private ActionPlayer player;
    [SerializeField] private int port = 5005;
    private UdpClient client;
    private KotohaInteraction interaction;

    private void OnEnable()
    {
        interaction = GetComponent<KotohaInteraction>();
        try { client = new UdpClient(new IPEndPoint(IPAddress.Loopback, port)); }
        catch (SocketException error)
        {
            Debug.LogError($"[Kotoha] Cannot open UDP {port}: {error.Message}", this);
        }
    }

    private void Update()
    {
        if (client == null)
            return;
        for (int i = 0; i < 24 && client.Available > 0; i++)
        {
            IPEndPoint sender = null;
            byte[] data = client.Receive(ref sender);
            if (data.Length > 1024)
                continue;
            Command command;
            try { command = JsonUtility.FromJson<Command>(Encoding.UTF8.GetString(data)); }
            catch (ArgumentException) { continue; }
            if (command == null)
                continue;
            switch (command.type)
            {
                case "play":
                    if (command.action == "sleepV1" && interaction != null)
                        interaction.OnExternalSleep();
                    else
                        player?.Play(command.action);
                    break;
                case "bool":
                    player?.SetBool(command.name, command.value);
                    if (command.name == "sleeping" && !command.value)
                        interaction?.OnExternalWake();
                    break;
                case "face": interaction?.OnFaceEvent(command.action); break;
                case "chirp": interaction?.PlayChirp(command.action); break;
            }
        }
    }

    private void OnDisable()
    {
        client?.Dispose();
        client = null;
    }
}
