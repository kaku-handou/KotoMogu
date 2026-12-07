using UnityEngine;

public class ActionPlayer : MonoBehaviour
{
    [SerializeField] private Animator animator;
    [SerializeField] private float fadeSeconds = 0.25f;

    public Animator Rig => animator;
    public const string BaseLayer = "Base Layer.";

    public void Play(string actionName) => TryPlay(actionName);

    public bool TryPlay(string actionName)
    {
        if (animator == null || string.IsNullOrWhiteSpace(actionName))
            return false;
        int hash = Animator.StringToHash(BaseLayer + actionName);
        if (!animator.HasState(0, hash))
        {
            actionName = actionName switch
            {
                "jump" => "jumpV1",
                "sit" => "sitV1",
                "crawl" => "lieDownV1",
                _ => actionName,
            };
            hash = Animator.StringToHash(BaseLayer + actionName);
        }
        if (!animator.HasState(0, hash))
        {
            Debug.LogWarning($"[ActionPlayer] Animator state '{actionName}' was not found.", this);
            return false;
        }
        bool turningIdle = actionName == "idle";
        if (turningIdle && TryGetPlayback(out int current, out int next) &&
            ((current == hash && next == 0) || next == hash))
            return true;
        float blend = turningIdle ? Mathf.Max(fadeSeconds, 0.30f) : fadeSeconds;
        animator.CrossFadeInFixedTime(hash, blend, 0, 0f);
        return true;
    }
    public void SetBool(string parameterName, bool value)
    {
        if (animator == null || string.IsNullOrWhiteSpace(parameterName))
            return;

        foreach (AnimatorControllerParameter parameter in animator.parameters)
        {
            if (parameter.name == parameterName && parameter.type == AnimatorControllerParameterType.Bool)
            {
                animator.SetBool(parameterName, value);
                return;
            }
        }
        Debug.LogWarning($"[ActionPlayer] Animator bool '{parameterName}' was not found.", this);
    }

    public bool TryGetPlayback(out int current, out int next)
    {
        current = next = 0;
        if (animator == null || !animator.isActiveAndEnabled)
            return false;
        current = animator.GetCurrentAnimatorStateInfo(0).fullPathHash;
        if (animator.IsInTransition(0))
            next = animator.GetNextAnimatorStateInfo(0).fullPathHash;
        return current != 0;
    }
}
