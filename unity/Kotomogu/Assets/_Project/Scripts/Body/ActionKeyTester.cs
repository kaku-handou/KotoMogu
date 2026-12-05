using UnityEngine;
using UnityEngine.InputSystem;

public class ActionKeyTester : MonoBehaviour
{
    [SerializeField] private ActionPlayer player;
    private KotoMoguController controller;

    private void Start() => controller = GetComponent<KotoMoguController>();

    private void Update()
    {
        Keyboard keyboard = Keyboard.current;
        if (keyboard == null || player == null) return;

        if (keyboard.iKey.wasPressedThisFrame)
        {
            if (controller != null) controller.Brain.Request(KotoAction.Idle, "keyboard");
            else player.Play("idle");
            return;
        }

        if (controller != null)
        {
            KotoAction? fun = null;
            if (keyboard.digit1Key.wasPressedThisFrame) fun = KotoAction.Bite;
            else if (keyboard.digit2Key.wasPressedThisFrame) fun = KotoAction.PlayDead;
            else if (keyboard.digit3Key.wasPressedThisFrame) fun = KotoAction.Victory;
            else if (keyboard.digit4Key.wasPressedThisFrame) fun = KotoAction.Roar;
            else if (keyboard.digit5Key.wasPressedThisFrame) fun = KotoAction.Shy;
            if (fun.HasValue)
            {
                controller.Brain.Request(fun.Value, "keyboard");
                return;
            }
        }

        if (keyboard.fKey.wasPressedThisFrame) player.Play("fly");
        if (keyboard.gKey.wasPressedThisFrame) Request(KotoAction.Greet, "greet");
        if (keyboard.jKey.wasPressedThisFrame) Request(KotoAction.Jump, "jump");
        if (keyboard.sKey.wasPressedThisFrame) player.Play("sit");
        if (keyboard.cKey.wasPressedThisFrame) player.Play("crawl");
    }
    private void Request(KotoAction action, string fallback)
    {
        if (controller != null) controller.Brain.Request(action, "keyboard");
        else player.Play(fallback);
    }
}
