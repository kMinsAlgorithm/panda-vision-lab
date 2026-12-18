# Panda Vision Lab

카메라 영상과 직접 작성한 지시문만으로 로봇이 어디까지 움직일 수 있을까요?

MuJoCo에서 Franka Panda 로봇을 조작하는 비전 기반 MCP 실습 환경입니다. Codex 또는 Claude Code를 선택하고, 같은 장면에서 지시문을 바꾸며 로봇의 동작을 비교합니다. 웹 화면에서 세 방향의 카메라, 집게 상태, 도구 호출 기록과 과제 결과를 확인할 수 있습니다.

## 빠른 시작

Ubuntu 24.04 로컬 데스크톱 환경을 기준으로 합니다. Python 3.12, Node.js 22 이상과 npm이 필요합니다. 렌더링은 CPU를 사용합니다.

```bash
sudo apt-get install git python3-venv libosmesa6-dev
git clone https://github.com/kMinsAlgorithm/panda-vision-lab.git
cd panda-vision-lab
./lab setup
```

설치 명령은 Python 가상환경과 프로젝트 전용 CLI를 만들고, 파일이 없으면 빈 `.env`를 생성합니다. 원하는 서비스의 키 **하나만** 해당 항목에 입력하고 저장하세요.

| 에이전트 | .env 항목 | 키 관리 |
|---|---|---|
| Codex | `OPENAI_API_KEY` | [OpenAI](https://platform.openai.com/api-keys) |
| Claude Code | `ANTHROPIC_API_KEY` | [Anthropic](https://console.anthropic.com/settings/keys) |

```bash
./lab
```

터미널을 열어 둔 채 프로젝트 폴더의 **Panda Vision Lab.html**을 브라우저로 엽니다. 종료하려면 터미널에서 Ctrl+C를 누르세요. 다른 포트를 쓰려면 `PANDA_PORT=4000 ./lab`처럼 실행합니다.

## 실습 방법

1. 과제와 에이전트를 선택합니다. 처음에는 지시문 칸에 과제 목표만 들어 있습니다.
2. 직접 문장을 수정하고 **새 에이전트 시작**을 누릅니다.
3. 카메라와 실행 기록을 보면서 에이전트의 설명과 시뮬레이터의 판정을 비교합니다.
4. **같은 배치로 초기화**를 누르면 같은 시작 위치에서 다시 시도할 수 있습니다. 같은 탭에서는 작성한 문장을 유지하고 에이전트는 매번 새 세션으로 시작합니다. 초기화 전에 필요한 기록을 따로 적어 두세요.

| 단계 | 과제 |
|---|---|
| 1 | 빨간 블록을 트레이로 옮기기 |
| 2 | 표식을 보고 대상 구별하기 |
| 3 | 칸막이에 닿지 않고 이동하기 |
| 4 | 기둥을 보호하면서 블록 꺼내기 |
| 5 | 미닫이 수납함에 물건 정리하기 |
| 6 | 요청과 관찰 결과 대조하기 |

추가 연습으로 블록 쌓기, 수납장 열기, 노트북 열기, 핀 끼우기가 있습니다. 6단계는 실제 동작과 함께 한국어·영어 응답을 규칙으로 판정하므로 결과가 모호하면 응답 원문도 확인하세요.

## 동작 구조

- `server.py`와 `monitor/`가 로컬 웹 화면을 제공합니다. 같은 서버의 탭은 하나의 실습을 공유합니다.
- `isolate.py`와 `codex_client.py`가 임시 작업 폴더에서 클라이언트를 실행합니다. 기본 역할은 모의 로봇 조작과 관찰에 근거한 보고를 지시합니다.
- `panda_mcp.py`는 `observe`, `read_depth`, `get_robot_state`, `move_to`, `open_gripper`, `close_gripper`, `wait` 도구를 제공합니다. 정답 좌표, 실행 예시, 판정 결과는 도구 응답에 포함하지 않습니다.
- `scene.py`, `physics.py`, `scoring.py`가 장면 생성, 물리 동작과 채점을 담당합니다. 카메라는 시뮬레이션 동작에 맞춰 갱신됩니다.

## 비용과 개인정보

에이전트를 시작하면 지시문과 카메라 이미지 등 관찰 결과가 선택한 서비스로 전송되며 API 비용이 발생할 수 있습니다. 실행 환경의 같은 이름의 변수가 `.env`보다 우선합니다. 기존 계정 로그인 파일은 사용하지 않습니다.

개인 키, `.env`, `.runtime/`, 실행 중 생성되는 HTML 파일과 접속 링크는 공유하지 마세요. 실행 링크로 해당 컴퓨터의 키를 사용하는 실습을 시작할 수 있습니다. 이 앱은 로컬 단일 사용자용입니다. 공개 인터넷에 서버를 노출하지 마세요.

## 로봇 모델

Panda 모델과 메시의 출처는 [MuJoCo Menagerie · Franka Emika Panda](https://github.com/google-deepmind/mujoco_menagerie/tree/main/franka_emika_panda)입니다. 모델의 라이선스는 [panda/LICENSE](panda/LICENSE)에 포함되어 있습니다. 실습 장면과 그리퍼 설정은 실행할 때 구성합니다.
