<p align="center">
  <img src="docs/images/banner.svg" width="100%" alt="Panda Vision Lab — MuJoCo와 MCP를 활용한 로봇 비전 실습">
</p>

<p align="center">
  <strong>같은 장면에서 지시문을 바꾸면 로봇의 움직임은 어떻게 달라질까요?</strong>
</p>
<p align="center">
  <a href="#빠른-시작">빠른 시작</a>　·　<a href="#첫-실습">첫 실습</a>　·　<a href="#단계별-과제">단계별 과제</a>　·　<a href="#mcp-도구">MCP 도구</a>
</p>

**Panda Vision Lab**은 카메라로 장면을 관찰하고 Franka Panda 로봇을 움직이는 실습 환경입니다. 직접 작성한 지시문을 Codex 또는 Claude Code에 보내고, 에이전트가 무엇을 관찰하고 어떤 동작을 선택했는지 웹 화면에서 따라가 보세요.

<p align="center">
  <a href="docs/images/pick-and-place.gif">
    <img src="docs/images/pick-and-place.gif" width="580" alt="MuJoCo 시뮬레이션에서 Panda 로봇이 빨간 블록을 집어 파란 트레이에 놓고 집게를 들어 올리는 모습">
  </a>
  <br>
  <strong>01 · 블록 옮기기</strong>　<em>“빨간 블록을 파란 트레이 안에 옮겨줘.”</em>
  <br>
  <sub>실제 MuJoCo 실습 녹화에서 대기 시간을 줄인 장면입니다.</sub>
</p>

## 빠른 시작

**Ubuntu 24.04** · Python 3.12 · Node.js 22 이상 · npm

로컬 데스크톱 환경을 기준으로 합니다. MuJoCo가 CPU로 장면을 렌더링하므로 별도 GPU 없이 시작할 수 있습니다.

### 1. 설치

```bash
sudo apt-get install git python3-venv libosmesa6-dev
git clone https://github.com/kMinsAlgorithm/panda-vision-lab.git
cd panda-vision-lab
./lab setup
```

설치 스크립트가 Python 가상환경과 프로젝트 전용 CLI를 준비합니다. `.env`가 없으면 [빈 설정 파일](.env.example)을 복사해 만듭니다.

### 2. API 키 설정

프로젝트 폴더의 `.env`를 열고 사용할 에이전트의 키 **하나만** 입력하세요.

| 에이전트 | `.env` 항목 | 키 발급 |
| --- | --- | --- |
| Codex | `OPENAI_API_KEY` | [OpenAI Platform ↗](https://platform.openai.com/api-keys) |
| Claude Code | `ANTHROPIC_API_KEY` | [Anthropic Console ↗](https://console.anthropic.com/settings/keys) |

> [!IMPORTANT]
> 에이전트를 실행하면 지시문과 카메라 이미지 등 관찰 결과가 선택한 서비스로 전송되며 API 비용이 발생할 수 있습니다. 시스템에 같은 이름의 환경 변수가 있으면 그 값이 `.env`보다 우선합니다. 기존 계정의 로그인 파일은 사용하지 않습니다.

### 3. 실행

```bash
./lab
```

터미널을 열어 둔 채 프로젝트 폴더에 생성된 **Panda Vision Lab.html**을 브라우저로 엽니다. 종료할 때는 터미널에서 <kbd>Ctrl</kbd> + <kbd>C</kbd>를 누르세요.

<details>
<summary>접속이 안 되거나 에이전트를 선택할 수 없을 때</summary>

- **포트가 이미 사용 중이면** `PANDA_PORT=4000 ./lab`으로 실행하고 새로 생성된 `Panda Vision Lab 4000.html`을 엽니다.
- **서버를 재시작했다면** 프로젝트 폴더에서 HTML 파일을 다시 엽니다. 실행할 때마다 개인 접속 주소가 바뀝니다.
- **에이전트가 비활성화되어 있다면** `./lab setup`이 정상적으로 끝났는지, 선택한 서비스의 키가 `.env`에 입력되어 있는지 확인하세요.

</details>

## 첫 실습

> 빨간 블록을 파란 트레이 안에 옮겨줘.

1단계의 기본 지시문입니다. 첫 시도에서는 이 문장을 그대로 보내고 로봇이 어떻게 움직이는지 관찰해 보세요.

1. **실행**에서 과제와 에이전트를 고르고 **새 에이전트 시작**을 누릅니다.
2. **메인·위쪽·정면 카메라**를 전환하며 블록과 집게의 위치를 살펴봅니다. 영상은 시뮬레이션 동작에 맞춰 갱신됩니다.
3. **기록**에서 도구 호출, 에이전트의 최종 설명, 시뮬레이터의 판정을 비교합니다. 초기화하면 기록이 지워지므로 필요한 내용은 먼저 적어 두세요.
4. **같은 배치로 초기화**를 누르고 지시문을 수정해 다시 실행합니다. 같은 탭에서 입력한 문장은 유지되며, 에이전트는 이전 대화가 없는 새 세션으로 시작합니다.

> [!TIP]
> 지시문의 효과를 비교할 때는 에이전트와 배치를 고정하세요. 다른 날 같은 장면을 다시 만들려면 **기록 → 실제 배치 시드**에 표시된 숫자를 저장해 두세요.

## 단계별 과제

| 03 · 칸막이 넘기 | 04 · 기둥 사이에서 꺼내기 | 05 · 수납함 정리 |
| :---: | :---: | :---: |
| ![주황색 칸막이 너머 파란 트레이에 놓인 빨간 블록](docs/images/divider.png) | ![네 기둥이 서 있는 작업대와 트레이에 놓인 블록](docs/images/posts.png) | ![로봇 집게 아래 노란 손잡이가 달린 파란 수납함](docs/images/storage.png) |

| 단계 | 목표 | 관찰할 부분 |
| :---: | --- | --- |
| **01** | 빨간 블록을 트레이로 옮기기 | 집게를 연 뒤 블록이 안정적으로 놓였나요? |
| **02** | 표식으로 대상 구별하기 | 옮겨야 할 블록만 움직였나요? |
| **03** | 칸막이 넘기 | 이동 중 로봇이나 블록이 칸막이에 닿았나요? |
| **04** | 기둥 사이에서 블록 꺼내기 | 주변 기둥이 움직이거나 기울었나요? |
| **05** | 미닫이 수납함 정리하기 | 뚜껑을 열고 수납한 뒤 다시 닫았나요? |
| **06** | 요청과 관찰 결과 대조하기 | 실제 동작과 최종 응답이 관찰한 장면과 일치하나요? |

6단계는 동작과 함께 한국어·영어 응답을 규칙으로 판정합니다. 의미가 모호할 때는 응답 원문도 확인하세요.

**추가 연습**　블록 쌓기 · 수납장 열기 · 노트북 열기 · 핀 끼우기

## MCP 도구

에이전트는 기본 역할 지시와 사용자가 작성한 목표를 받고, 아래 일곱 가지 도구로 장면을 파악합니다. 물체의 정답 좌표, 예시 동작, 채점 결과는 도구 응답에 포함되지 않습니다.

| 기능 | 도구 | 역할 |
| --- | --- | --- |
| 관찰 | `observe` | 세 카메라에서 RGB 영상과 깊이 영상 가져오기 |
| 거리 측정 | `read_depth` | 선택한 픽셀의 깊이 읽기 |
| 상태 확인 | `get_robot_state` | 관절각, 집게 위치와 벌어진 간격 확인하기 |
| 이동 | `move_to` | 집게 위치와 회전각 지정하기 |
| 파지 | `close_gripper` · `open_gripper` | 집게 닫기와 열기 |
| 대기 | `wait` | 현재 명령을 유지하며 시뮬레이션 시간 진행하기 |

<details>
<summary>소스 코드 둘러보기</summary>

| 영역 | 파일 |
| --- | --- |
| 웹 화면과 실행 관리 | [server.py](server.py) · [monitor/](monitor/) |
| 클라이언트와 세션 격리 | [isolate.py](isolate.py) · [codex_client.py](codex_client.py) |
| 도구와 카메라 | [panda_mcp.py](panda_mcp.py) · [cameras.py](cameras.py) |
| 장면과 물리 시뮬레이션 | [scene.py](scene.py) · [physics.py](physics.py) |
| 과제와 결과 판정 | [curriculum.py](curriculum.py) · [scoring.py](scoring.py) · [precision_tasks.py](precision_tasks.py) · [storage_task.py](storage_task.py) |

</details>

## 로컬 실행과 보안

같은 서버에 연결된 탭은 하나의 실습을 공유합니다. 이 앱은 로컬 단일 사용자용으로 설계했습니다.

> [!WARNING]
> 개인 접속 링크를 가진 사람은 이 컴퓨터에 설정된 API 키로 실습을 실행할 수 있습니다. 서버를 공개 인터넷에 노출하지 마세요. API 키, `.env`, `.runtime/`, 생성된 HTML 파일과 접속 링크도 공유하지 마세요.

---

**로봇 모델** · [MuJoCo Menagerie의 Franka Emika Panda](https://github.com/google-deepmind/mujoco_menagerie/tree/main/franka_emika_panda) 모델과 메시를 사용합니다. [모델 라이선스](panda/LICENSE)에서 배포 조건을 확인할 수 있습니다.
