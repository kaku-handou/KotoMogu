from brain.variable import Variable, VIDEOS
from brain.memory import Memory
from brain.journey import Journey
from monitor.server import start_monitor, take_commands
from brain.unity_link import UnityLink
from brain.receiver import Receiver
from brain.events import Face, FacePos, Speech, Llm, Hand, KEYWORDS
import time

v = Variable()
memory = Memory()   #今日送られたことば（起動し直しても残る）
receiver = Receiver()
unity = UnityLink()
journey = Journey(v, unity, memory) #旅立ちの係（聞く → 確かめる → 食べる → 未来へ → 戻る）
start_monitor(v, journey, memory)
unity.set_bool("sleeping", False) #brain は起きた状態で始まる。起動し直したとき、Unity のコトハが眠ったままにならないように
unity.set_bool("away", False)     #旅立ちの途中で起動し直したとき、Unity のコトハが消えたままにならないように

#基準値
state = v.state
visitors = 0
faces = 0
was = 0

#動画（旅立ちの食べる動画は journey.py が受け持つ。ここは、ふだんの動きの中で流す動画）
VIDEO_TIMEOUT = 30  #流し始めてこの秒数たっても「終わったよ」が来なければ、終わったことにする（これより長い動画を使うなら増やす）
video = None        #今流している動画の名前。流していないときは None
video_start = 0

#顔のほうを見ない旅立ちの場面（食べる動画の間・飛び立って舞台にいない間）
LOOK_OFF_SCENES = ("eat", "future")


def find_word(text):
    text = text.lower()
    for action, words in KEYWORDS.items():
        for word in words:
            if word in text:
                return word, action
    return text, None

def judge_play(motion, now, command_bool):
    global video, video_start

    if video is not None: #動画は最後まで流す。その間は反応もランダム行動もしない
        return

    if journey.busy(): #旅立ちの途中（食べる・未来へ・戻る）は、ほかの動きをしない
        return

    if v.state == "sleeping" or motion is None:
        return

    if not command_bool and now - unity.last_play <= 10: #ランダム行動は、最後の動きから10秒待つ
        return

    if motion in VIDEOS:
        video = motion
        video_start = now

    unity.play(motion)

def end_video(): #動画が終わった。気分を変えて、ふだんの状態に戻る
    global video
    v.finish_video(video)
    print(f'(brain) 動画が終わった: {video}')
    video = None

while True:
    v.update(0.1)
    now = time.time()
    awake_bool = (v.state != "sleeping")

    #Unity からの「終わったよ」
    for finished in unity.poll():
        if journey.finished(finished.motion, now): #旅立ちの動画（食べる・飛んでくる）
            continue
        if finished.motion == video:
            end_video()
    if video is not None and now - video_start > VIDEO_TIMEOUT:
        print(f'(brain) Unity から返事がない: {video}')
        end_video()

    #旅立ちの係：時間で場面を進める・近くに長くいる人を誘う
    journey.update(now)

    #random（ふだんの場面だけ。聞く・確かめるの間は、じっと聞く）
    if now - was > 10:
        if journey.scene == "normal":
            motion = v.random_idle_motion() #10秒に1回くじ引き
            if motion is not None:
                judge_play(motion, now, False)
        was = now

    #サブモニターのボタン（マウス・タッチ・Leap の押しこみ）
    for action in take_commands():
        if action == "start":
            journey.start(now, "モニターのボタン")
        elif action == "send":
            journey.send(now)
        elif action == "cancel":
            journey.cancel(now, "モニターの「やめる」")

    for event in receiver.poll():

        #Face
        if isinstance(event, Face): #1は2の設計図から作られたもの？
            v.apply("expression", event.expression)
            motion = v.random_command_motion("expression", event.expression)
            judge_play(motion, now, True)

        #Face_pos
        if isinstance(event, FacePos):
            if visitors != event.visitors:
                v.apply("visitors", "changes", event.visitors - visitors)
                visitors = event.visitors

            if faces != event.faces:
                v.apply("faces", "changes", event.faces - faces)
                faces = event.faces

            v.near = visitors > 0 #近くに人がいる間は眠らない。眠っていたら起きる
            journey.see(visitors, now)

            #近くの人の顔のほうへ頭を向ける（どの動きの間に向けるかは Unity の HeadLook が決める）
            #眠っている・動画の途中・食べる・未来へ の間は見ない
            looking = (visitors > 0 and v.state != "sleeping" and video is None
                       and journey.scene not in LOOK_OFF_SCENES)
            unity.look(event.x, event.y, looking)

        #Speech
        if isinstance(event, Speech):
            journey.note(event.text, event.lang, now) #モニターの「聞こえたよ」
            if journey.hear(event.text, event.lang, now): #聞く・確かめるの間は、ことばはメッセージの下書きになる
                continue
            word, motion = find_word(event.text)
            if motion == "EAT": #帰るときのことば（ばいばい など）
                if visitors > 0:
                    journey.start(now, f"「{word}」")
                else: #近くに人がいない（通りがかりの人など）。旅立たず、手をふるだけ
                    judge_play(v.random_command_motion("etc", "SALUT"), now, True)
                continue
            if motion is not None and motion.isupper(): #大文字の名前は、くじで1つ選ぶ
                motion = v.random_command_motion("etc", motion)
            if motion is not None:
                if awake_bool:
                    judge_play(motion, now, True)
                    print(f'WORD: {word}, MOTION: {motion}')
                else:
                    print(f'KOTOHA sleeping')
            else:
                print(f'unknown TEXT: {word}')

        #Llm（ことばの採点で、気分の中心を動かす。返事 reply は使わない）
        if isinstance(event, Llm):
            confidence = event.llm_confidence
            v.apply("llm", "llm_affection", event.llm_affection*confidence)
            v.apply("llm", "llm_tension", event.llm_tension*confidence)

        #Hand
        if isinstance(event, Hand):
            gesture = event.gesture
            if gesture == "Open_Palm" and journey.send(now): #確かめる場面の手のひらは「送る」
                continue
            v.apply("hand", gesture)
            motion = v.random_command_motion("hand", event.gesture)
            judge_play(motion, now, True)

    #when status == sleeping, コトハを眠らせる
    if video is None and not journey.busy() and state != v.state: #動画・旅立ちの途中なら、終わってから眠る
        if v.state == "sleeping":
            unity.set_bool("sleeping", True)
            unity.play("sleepV1")
        elif v.state == "waking":
            unity.set_bool("sleeping", False)
        state = v.state
    time.sleep(0.1)
