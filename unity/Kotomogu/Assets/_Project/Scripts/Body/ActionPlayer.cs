using UnityEngine;

// コトハの体を動かす係。
// Animator に触る仕事は、全部ここに集める（CommandReceiver などは、ここに頼むだけ）。
public class ActionPlayer : MonoBehaviour
{
    // Inspector で、コトハの Animator をドラッグして入れる
    [SerializeField] private Animator animator;

    // 動きを切り替えるときに、何秒かけてなめらかにつなぐか
    [SerializeField] private float fadeSeconds = 0.25f;

    // 何もしていないときの動き。ここに戻ってきたら「終わった」とみなす
    private static readonly int IdleHash = Animator.StringToHash("idle");

    // 動きが終わって idle に戻ったときに知らせる。渡すのは、最後に頼まれた動きの名前
    public event System.Action<string> Finished;

    private string playing;    // 今やっている動きの名前。ひまなときは null
    private bool hasStarted;   // 頼まれた動きが、もう始まったか

    // 動きを再生する。actionName は Animator のステート名（"greet" など）
    // その名前の動きがなければ false を返す
    public bool Play(string actionName)
    {
        // Animator は名前を番号（ハッシュ）に変えて扱う
        int hash = Animator.StringToHash(actionName);

        // 0 は一番上のレイヤー。その名前の動きがなければ、警告だけ出して何もしない
        if (!animator.HasState(0, hash))
        {
            Debug.LogWarning($"[ActionPlayer] 動き '{actionName}' が見つかりません");
            return false;
        }

        animator.CrossFadeInFixedTime(hash, fadeSeconds);

        // 途中で別の動きを頼まれたら、新しいほうで上書きする（前の動きの「終わった」は知らせない）
        playing = actionName;
        hasStarted = hash == IdleHash;
        return true;
    }

    // Animator が動いたあとに毎フレーム呼ばれる。idle に戻ったかを見張る
    // sitV1 → sitting → sitEnd → idle のように続く動きも、最後に idle に戻ったときに1回だけ知らせる
    private void LateUpdate()
    {
        if (playing == null) return;

        // つなぎの途中（フェード中）は、まだ終わっていない
        if (animator.IsInTransition(0))
        {
            hasStarted = true;
            return;
        }

        if (animator.GetCurrentAnimatorStateInfo(0).shortNameHash != IdleHash)
        {
            hasStarted = true;
            return;
        }

        // idle にいても、まだ始まっていないだけなら待つ
        if (!hasStarted) return;

        string finished = playing;
        playing = null;
        Finished?.Invoke(finished);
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
