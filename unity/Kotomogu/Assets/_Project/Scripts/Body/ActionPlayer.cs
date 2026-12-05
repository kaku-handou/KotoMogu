using UnityEngine;

// コトハの体を動かす係。
// Animator に触る仕事は、全部ここに集める（CommandReceiver などは、ここに頼むだけ）。
public class ActionPlayer : MonoBehaviour
{
    // Inspector で、コトハの Animator をドラッグして入れる
    [SerializeField] private Animator animator;

    // 動きを切り替えるときに、何秒かけてなめらかにつなぐか
    [SerializeField] private float fadeSeconds = 0.25f;

    // 動きを再生する。actionName は Animator のステート名（"greet" など）
    public void Play(string actionName)
    {
        // Animator は名前を番号（ハッシュ）に変えて扱う
        int hash = Animator.StringToHash(actionName);

        // 0 は一番上のレイヤー。その名前の動きがなければ、警告だけ出して何もしない
        if (!animator.HasState(0, hash))
        {
            Debug.LogWarning($"[ActionPlayer] 動き '{actionName}' が見つかりません");
            return;
        }

        animator.CrossFadeInFixedTime(hash, fadeSeconds);
    }

    // Animator の Bool パラメーター（スイッチ）を ON / OFF する
    // 例：SetBool("sleeping", true) で、寝続ける
    public void SetBool(string parameterName, bool value)
    {
        if (!HasBoolParameter(parameterName))
        {
            Debug.LogWarning($"[ActionPlayer] Bool パラメーター '{parameterName}' が Animator にありません");
            return;
        }

        animator.SetBool(parameterName, value);
    }

    // Animator に、その名前の Bool パラメーターがあるか調べる
    private bool HasBoolParameter(string parameterName)
    {
        foreach (AnimatorControllerParameter p in animator.parameters)
        {
            if (p.name == parameterName && p.type == AnimatorControllerParameterType.Bool)
            {
                return true;
            }
        }
        return false;
    }
}
