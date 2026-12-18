from brain.variable import Variable, VIDEOS
from monitor.server import start_monitor
from brain.unity_link import UnityLink
from brain.receiver import Receiver
from brain.events import Face, FacePos, Speech, Llm, Hand, ACTIONS, KEYWORDS
import time
import socket

v = Variable()
receiver = Receiver()
start_monitor(v)
unity = UnityLink()
unity.set_bool("sleeping", False) #brain は起きた状態で始まる。起動し直したとき、Unity のコトハが眠ったままにならないように

#基準値
state = v.state
visitors = 0
faces = 0
was = 0

#動画
VIDEO_TIMEOUT = 30  #流し始めてこの秒数たっても「終わったよ」が来なければ、終わったことにする（これより長い動画を使うなら増やす）
video = None        #今流している動画の名前。流していないときは None
video_start = 0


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
        if finished.motion == video:
            end_video()
    if video is not None and now - video_start > VIDEO_TIMEOUT:
        print(f'(brain) Unity から返事がない: {video}')
        end_video()

    #random
    if now - was > 10:
        motion = v.random_idle_motion() #10秒に1回くじ引き
        if motion is not None:
            judge_play(motion, now, False)
        was = now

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

        #Speech
        if isinstance(event, Speech):
            word, motion = find_word(event.text)
            if motion is not None and motion.isupper(): #EAT など。くじで1つ選ぶ
                motion = v.random_command_motion("etc", motion)
            if motion is not None:
                if awake_bool:
                    judge_play(motion, now, True)
                    print(f'WORD: {word}, MOTION: {motion}')
                else:
                    print(f'KOTOHA sleeping')
            else:
                print(f'unknown TEXT: {word}')

        #Llm
        if isinstance(event, Llm):
            confidence = event.llm_confidence
            v.apply("llm", "llm_affection", event.llm_affection*confidence)
            v.apply("llm", "llm_tension", event.llm_tension*confidence)
            if event.llm_reply and confidence > 0.1: #返事を日記に書く。コトハに向けた言葉でないもの（confidence 0.1 以下）は書かない
                v.write_diary(event.llm_reply)

        #Hand
        if isinstance(event, Hand):
            gesture = event.gesture
            v.apply("hand", gesture)
            motion = v.random_command_motion("hand", event.gesture)
            judge_play(motion, now, True)

    #when status == sleeping, コトハを眠らせる
    if video is None and state != v.state: #動画の途中なら、終わってから眠る
        if v.state == "sleeping":
            unity.set_bool("sleeping", True)
            unity.play("sleepV1")
        elif v.state == "waking":
            unity.set_bool("sleeping", False)
        state = v.state
    time.sleep(0.1)