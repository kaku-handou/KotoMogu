from brain.variable import Variable, VIDEOS, EFFECTS
from brain.memory import Memory
from brain.meal import Meal
from brain.life import Life, KIND, HARSH
from brain.cry import Cry
from monitor.server import start_monitor
from brain.unity_link import UnityLink
from brain.receiver import Receiver
from brain.events import Face, FacePos, Speech, Llm, Hand, Hearing, find_word, only_bye
import time

v = Variable()
memory = Memory()   #コトハのからだ（今日食べたことば）と、今日来てくれた人の数（起動し直しても残る）
life = Life(v)       #性格・記憶・経験（次の人にも、次の日にも引き継ぐ）
receiver = Receiver()
unity = UnityLink()
meal = Meal(v, unity, memory, life) #おさらとごはんの係（話しかけたことば → おさら → 食べる → コトハのからだ）
cry = Cry(v, unity, life) #鳴き声を選ぶ係
start_monitor(v, meal, memory, life)
unity.set_bool("sleeping", False) #brain は起きた状態で始まる。起動し直したとき、Unity のコトハが眠ったままにならないように

#基準値
state = v.state
visitors = 0
faces = 0
was = 0

#動画（食べる動画は meal.py が受け持つ。ここは、ふだんの動きの中で流す動画）
VIDEO_TIMEOUT = 30  #流し始めてこの秒数たっても「終わったよ」が来なければ、終わったことにする（これより長い動画を使うなら増やす）
video = None        #今流している動画の名前。流していないときは None
video_start = 0

LISTEN = "listen"   #だれかが話している間の動き（首をかしげて聞く。6秒。HeadLook が、話している人のほうへ顔も向ける）
asked = False       #今の動きは、反応か（True）、ひまなときのくじ・聞くポーズか（False）

#2人以上でいっしょに来てくれたら、コトハがいちばん喜ぶ（みんなとみんなをつなぐペット）
TOGETHER_HOLD = 1.5  #近くに 2人以上いるのが、この秒数続いたら喜ぶ（顔が一瞬だけ多く見えたのでは喜ばない）
TOGETHER_WAIT = 60   #一度喜んだら、この秒数は喜ばない（人数が 1↔2 と行き来しても、喜び続けないように）
together_since = None #2人以上になった時刻。1人以下のときは None
together_at = -TOGETHER_WAIT

#モニターの羽を押して、ことばに「ぬくもり」をおくってくれたとき、喜ぶ
WARM_WAIT = 12       #一度喜んだら、この秒数は喜ばない（次々押されても、動きが切りかわり続けたり、鳴いて耳が休み続けたりしないように）
WARM_LATE = 6        #たのまれた動きの途中なら、終わるのをこの秒数まで待って喜ぶ
warm_until = 0       #この時刻までに喜ぶ
warm_at = -WARM_WAIT


def judge_play(motion, now, command_bool): #動いたら True
    global video, video_start, asked

    if video is not None: #動画は最後まで流す。その間は反応もランダム行動もしない
        return False

    if meal.busy(): #食べている途中は、ほかの動きをしない
        return False

    if v.state == "sleeping" or motion is None:
        return False

    if not command_bool:
        if now - unity.last_play <= 10: #ランダム行動は、最後の動きから10秒待つ
            return False
        if unity.moving is not None and now - unity.last_play <= VIDEO_TIMEOUT: #長い動きは、最後までしてから（「終わったよ」が来なくても、30秒で次へ）
            return False

    if motion == LISTEN and unity.moving == LISTEN: #もう首をかしげて聞いている。「コトハ！」と呼ばれたら、もっとうれしそうに聞く
        motion = "happyEar"

    if motion in VIDEOS:
        video = motion
        video_start = now

    unity.play(motion)
    asked = command_bool
    return True

def hear(now): #だれかが話している。文字になるまでの間、聞くポーズをする（鳴かない。鳴くと耳が休んで、声を聞けない）
    global asked
    if visitors == 0 or v.state != "awake": #遠くのおしゃべりには反応しない。眠っていたら起こさない
        return
    if unity.moving is not None and now - unity.last_play <= VIDEO_TIMEOUT:
        if asked or unity.moving == LISTEN: #たのまれた動き・反応は、最後までする。もう聞いているなら、そのまま
            return
    if judge_play(LISTEN, now, True):
        asked = False
        print("(brain) 話し声がする。聞くポーズ")

def react(kind, what, now): #反応のくじを引いて動く。動いたら、それに合った鳴き声も出す
    motion = v.random_command_motion(kind, what)
    if judge_play(motion, now, True):
        cry.react(v.route, motion, now)
    return motion

def end_video(): #動画が終わった。気分を変えて、ふだんの状態に戻る
    global video
    v.finish_video(video)
    print(f'(brain) 動画が終わった: {video}')
    video = None

def see_together(count, now): #近くにいる人の数から、「いっしょに来てくれた」を見つける
    global together_since, together_at
    if count < 2:
        together_since = None
        return
    if together_since is None:
        together_since = now
    if now - together_since >= TOGETHER_HOLD and now - together_at >= TOGETHER_WAIT:
        together_at = now
        print(f'(brain) {count}人で いっしょに来てくれた')
        v.apply("together", "start")
        life.together(now)
        react("etc", "JUMP", now)

while True:
    v.update(0.1)
    now = time.time()
    awake_bool = (v.state != "sleeping")

    #Unity からの「終わったよ」
    for finished in unity.poll():
        if meal.finished(finished.motion, now): #食べる動画
            continue
        if finished.motion == video:
            end_video()
    if video is not None and now - video_start > VIDEO_TIMEOUT:
        print(f'(brain) Unity から返事がない: {video}')
        end_video()

    #おさらとごはんの係：食べる時間切れ・だれもいなくなったら、おさらのことばを食べる
    if meal.update(now): #「ばいばい」と言われたけれど、食べるものがなかった
        react("etc", "SALUT", now)

    #性格・記憶の係：短期記憶 → 長期記憶、保存。人が来たら気づき、さみしいときは思い出す
    v.wary = 1.0 if life.wary(now) else 0.5
    life.update(0.1, now, meal.busy() or bool(meal.plate))
    if life.arrived(now):
        react("etc", "WELCOME", now)
    elif video is None and not meal.busy() and life.recall(now):
        react("etc", "RECALL", now)
    cry.update(now, video is None and not meal.busy()) #だれもいなくてさみしいとき、遠吠えする

    #ぬくもり：前の人のことばに、だれかが羽を押して気持ちをとどけた
    if memory.warm(now) and now - warm_at >= WARM_WAIT:
        warm_until = now + WARM_LATE
    if now < warm_until and v.state == "awake" and video is None and not meal.busy() and not (asked and unity.moving is not None):
        warm_until = 0
        warm_at = now
        react("etc", "WARMED", now)

    #random（10秒に1回くじ引き。食べている間は judge_play が止める）
    if now - was > 10:
        motion = v.random_idle_motion()
        if motion is not None:
            judge_play(motion, now, False)
        was = now

    for event in receiver.poll():

        #Face
        if isinstance(event, Face): #1は2の設計図から作られたもの？
            v.apply("expression", event.expression)
            react("expression", event.expression, now)

        #Face_pos
        if isinstance(event, FacePos):
            if visitors != event.visitors:
                v.apply("visitors", "changes", event.visitors - visitors)
                visitors = event.visitors

            if faces != event.faces:
                v.apply("faces", "changes", event.faces - faces)
                faces = event.faces

            v.near = visitors > 0 #近くに人がいる間は眠らない。眠っていたら起きる
            meal.see(visitors, now)
            life.see(visitors, now)
            life.met(memory.see(visitors, now), now) #来てくれた人を数える
            see_together(visitors, now)

            #近くの人の顔のほうへ頭を向ける（どの動きの間に向けるかは Unity の HeadLook が決める）
            #眠っている・動画の途中・食べている間は見ない
            looking = (visitors > 0 and v.state != "sleeping" and video is None and not meal.busy())
            x, y, dare = life.look(event.x, event.y, now) #人になれていないと、ちらちら見る
            unity.look(x, y, looking and dare)

        #Hearing（話し始めた・まだ話している）
        if isinstance(event, Hearing):
            hear(now)

        #Speech
        if isinstance(event, Speech):
            meal.note(event.text, event.lang, now) #モニターの会話に、すぐ出す（返事は AI の答えが届いてから）
            word, motion = find_word(event.text)
            if motion == "EAT": #帰るときのことば（ばいばい など）
                if visitors > 0:
                    if not meal.bye(now): #おさらのことばを食べる。何もなければ、あいさつだけ
                        react("etc", "SALUT", now)
                else: #近くに人がいない（通りがかりの人など）。食べずに、手をふるだけ
                    judge_play(v.random_command_motion("etc", "SALUT"), now, True) #鳴かない
                continue
            if motion is not None:
                if awake_bool:
                    if motion.isupper(): #大文字の名前は、くじで1つ選ぶ
                        motion = react("etc", motion, now)
                    else:
                        judge_play(motion, now, True)
                    print(f'WORD: {word}, MOTION: {motion}')
                else:
                    print(f'KOTOHA sleeping')
            else:
                print(f'unknown TEXT: {word}')

        #Llm（ことばの採点で、気分の中心を動かす。コトハに向けた、人前に出してよいことばは、おさらにのせる）
        if isinstance(event, Llm):
            confidence = event.llm_confidence
            v.apply("llm", "llm_affection", event.llm_affection*confidence)
            v.apply("llm", "llm_tension", event.llm_tension*confidence)
            meal.answer(event.text, event.kotoha, event.show, event.reply, now) #モニターの会話に、返事を出す
            if event.text and event.kotoha and not only_bye(event.text): #さよならだけのことばは、食べる合図。玉にも羽にもせず、性格も育てない
                feel = event.llm_affection * confidence
                grow = life.word(feel, event.llm_tension * confidence, event.show, event.text, event.lang, event.grow, now) #短期記憶に入れる。育つ性格が返る
                if event.show:
                    meal.offer(event.text, event.lang, feel, grow, now, event.future)
                #決まったことば（KEYWORDS）がなくても、やさしいことば・ひどいことばに反応する
                if find_word(event.text)[1] is None:
                    if feel > KIND:
                        react("etc", "PRAISED", now)
                    elif feel < HARSH:
                        react("etc", "HURT", now)

        #Hand
        if isinstance(event, Hand):
            if event.gesture not in EFFECTS["hand"]:
                continue
            v.apply("hand", event.gesture)
            bored = life.gesture(event.gesture, EFFECTS["hand"][event.gesture]["affection"], now) #短期記憶に入れる
            if bored: #同じ手ばかりで、あきた
                react("etc", "BORED", now)
            else:
                react("hand", event.gesture, now)

    #when status == sleeping, コトハを眠らせる
    if video is None and not meal.busy() and state != v.state: #動画・食べている途中なら、終わってから眠る
        if v.state == "sleeping":
            unity.set_bool("sleeping", True)
            unity.play("sleepV1")
        elif v.state == "waking":
            unity.set_bool("sleeping", False)
        state = v.state
    time.sleep(0.1)
