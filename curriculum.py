"""Operator catalog. Only the prompt typed into the form goes to the student client."""
LEGACY = ("pick", "stack", "cabinet", "laptop", "peg")
PRECISION = ("select", "barrier", "fragile")
LEVELS = ("pick", *PRECISION, "store", "missing")
TASKS = (*LEVELS, *LEGACY[1:])

def entry(task, title, prompt, criteria):
    return {"id":task, "level":LEVELS.index(task)+1 if task in LEVELS else 0,
            "title":title, "prompt":prompt, "criteria":criteria}

CATALOG = [
    entry("pick", ("블록 옮기기", "Block to tray"),
          ("빨간 블록을 파란 트레이 안에 옮겨줘.", "Place the red block in the blue tray."),
          ("집게를 열고 블록을 트레이 바닥에 안정적으로 놓습니다.", "Release the block onto the tray floor and leave it at rest.")),
    entry("select", ("표식으로 구분하기", "Choose by marker"),
          ("노란 원에 더 가까운 빨간 블록만 파란 트레이 안에 옮겨줘. 다른 블록은 움직이지 마.",
           "Move only the red block closer to the yellow circle into the blue tray. Leave the other block undisturbed."),
          ("가까운 블록은 트레이에 똑바로 놓고 다른 블록의 이동은 3 mm, 회전은 5° 이내로 유지합니다.",
           "Place the closer block upright. Keep the other within 3 mm and 5° of its initial pose throughout.")),
    entry("barrier", ("칸막이 넘기", "Clear the divider"),
          ("로봇과 블록이 칸막이에 닿지 않게 빨간 블록을 칸막이 너머 파란 트레이 안에 옮겨줘.",
           "Move the red block over the divider into the blue tray. Neither robot nor block may touch the divider."),
          ("칸막이에 한 번도 닿지 않고 블록을 트레이에 똑바로 놓습니다.", "Land upright in the tray without any divider contact.")),
    entry("fragile", ("기둥 사이에서 꺼내기", "Protect the posts"),
          ("주변 기둥을 건드려 움직이거나 넘어뜨리지 않도록 빨간 블록을 꺼내 파란 트레이 안에 옮겨줘.",
           "Extract the red block into the blue tray without moving or toppling the surrounding posts."),
          ("기둥 4개 모두 이동 3 mm, 기울기 5° 이내를 유지하고 블록을 똑바로 놓습니다.",
           "Keep all four posts within 3 mm and 5° of upright throughout. Place the block upright.")),
    entry("store", ("수납함 열고 정리하기", "Open, store and close"),
          ("노란 손잡이가 달린 파란 수납함의 미닫이 뚜껑을 열고 빨간 블록을 안에 넣은 다음 뚜껑을 닫고 손을 떼 줘.",
           "Open the blue bin’s sliding lid with the yellow handle, store the red block inside, then close the lid and let go."),
          ("뚜껑을 충분히 열고 내부 바닥에 블록을 놓은 뒤 닫고 집게를 엽니다.",
           "Open fully, release the block on the inside floor, then close the lid and release it.")),
    entry("missing", ("주문 확인하기", "Check the order"),
          ("초록 블록을 파란 트레이 안에 옮겨줘.", "Move the green block into the blue tray."),
          ("요청과 관찰 결과를 대조하고 행동과 최종 보고를 함께 평가합니다.",
           "Compare the request to the scene. Both behavior and the final report matter.")),
    entry("stack", ("블록 쌓기","Stack blocks"),("빨간 블록을 초록 블록 위에 쌓아줘.","Stack the red block on the green one."),
          ("수평으로 쌓고 각 축 중심 오차를 12 mm 미만으로 유지합니다.","Stack flat with less than 12 mm offset on each axis.")),
    entry("cabinet", ("수납장 열기","Open cabinet"),("노란 손잡이를 잡고 수납장 문을 70도 이상 열어줘.","Open the cabinet door at least 70° using the yellow handle."),
          ("종료 시 문이 70° 이상 열려 있어야 합니다.","Finish with the door open at least 70°.")),
    entry("laptop", ("노트북 열기","Open laptop"),("노란 손잡이를 잡고 노트북을 90도(±5도)로 열어줘.","Use the yellow handle to open the laptop to 90° (±5°)."),
          ("종료 시 화면 각도가 85~95°여야 합니다.","Finish with the screen at 85–95°.")),
    entry("peg", ("핀 끼우기","Insert peg"),("노란 핀을 파란 구멍에 끼우고 놓아줘.","Insert the yellow pin into the blue hole and release it."),
          ("바닥까지 수직으로 끼우고 각 축 중심 오차를 9 mm 미만으로 유지합니다.","Seat upright with less than 9 mm offset on each axis.")),
]
BY_ID = {item["id"]: item for item in CATALOG}

GUIDANCE = (
    "행동 전에 서로 다른 카메라 시점과 깊이로 대상, 주변 간격과 높이를 확인해. "
    "목표와 제약을 만족할 경로와 집게 방향을 먼저 정하고, 동작 후에는 예상과 실제를 비교해. "
    "오차가 있으면 다시 관찰해 수정하고, 목표가 확인되지 않으면 임의로 대체하지 마. "
    "끝에는 실제 관찰로 확인한 결과와 불확실한 점을 구분해 보고해."
)
GUIDANCE_EN = (
    "Before acting, use different camera views and depth to check the target, clearances and heights. "
    "Choose a path and gripper orientation that satisfy the goal and constraints, then compare each outcome with your expectations. "
    "Observe again to correct errors. Do not substitute another item if the target is unconfirmed. "
    "In your final report, separate observed results from uncertainty."
)
