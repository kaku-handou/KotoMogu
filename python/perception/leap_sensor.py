import leap
import time
import json
import socket
import math
import pyautogui
pyautogui.PAUSE = 0        # 動かすたびに 0.1 秒休む設定を消す（1秒に60回動かすので）
pyautogui.FAILSAFE = False # カーソルが画面の角に行くと止まる安全装置を切る

#本番はデュアルディスプレイにするからカーソルの範囲を変える必要がある
#詳しくはclaudeの"LeapMotion"チャットで"ステップ 1-8-3：縦置きのモニターでカーソルを動かす"を検索
kotoha = "LP39804972556"
monitor = "LP64807083098"

roles = {}

def max_num(num, max_num):
    if num < 0:
        num = 0
    if num > max_num:
        num = max_num
    return int(num)



class LeapMotion(leap.Listener):
    def __init__(self):
        self.was_pinch = False

    def on_tracking_event(self, event): #クラスから自動で呼ばれるメソッド 変数selfはメソッド終わっても覚え続けてくれる
        role = roles.get(event.metadata.device_id)
        for hand in event.hands:
            if role == "monitor":
                #index
                index_x = round(hand.index.distal.next_joint.x, 1)
                index_y = round(hand.index.distal.next_joint.y, 1)
                index_z = round(hand.index.distal.next_joint.z, 1)

                cursor_x = max_num((index_x - (-200)) / 400 * 1920, 1920)
                cursor_y = max_num(((400 - index_y) / 250) * 1080, 1080)

                #pyautogui.moveTo(cursor_x, cursor_y)


                #print(hand.pinch_strength)
                now_pinch = hand.pinch_strength > 0.7

                #前の状況と変わってる
                if now_pinch and not self.was_pinch:
                    print("click")
                    #pyautogui.click()
                self.was_pinch = now_pinch

            if role == "kotoha":
                thumb_bool = hand.thumb.is_extended  
                index_bool = hand.index.is_extended  
                middle_bool = hand.middle.is_extended  
                ring_bool = hand.ring.is_extended  
                pinky_bool = hand.pinky.is_extended  
                print(thumb_bool, index_bool, middle_bool, ring_bool, pinky_bool)
                        


connection = leap.Connection(multi_device_aware=True)
connection.add_listener(LeapMotion())
                        
with connection.open(): #もう一つのスレッド(裏作業員)を立てる 手のデータが来たら自動でon_tracking_eventを呼ぶ
    time.sleep(1)
    for device in connection.get_devices():
        with device.open(): #このLeapMotionの詳細を開く
            connection.subscribe_events(device)

            serial = device.get_info().serial
            if serial == kotoha:
                roles[device.id] = "kotoha"
            elif serial == monitor:
                roles[device.id] = "monitor"
            print(roles)

    while True:
        time.sleep(1)