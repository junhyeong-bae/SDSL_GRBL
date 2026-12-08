# Probe Station Control 사용설명서

2026년 12월 8일자 PDF를 바탕으로 정리한 CAU SDSL 장비 운용 안내입니다. 대상은 Windows용 Probe Station Control과 Arduino Uno의 **GRBL `H2JMQ`** 펌웨어입니다.

## 설치와 연결

1. [Probe Station Control 저장소](https://github.com/Hwk040319/CAU-SDSL-3-2/tree/505ae56673da781d5a59e798ef454321548213f4)에서 `Code → Download ZIP`으로 전체를 내려받아 압축을 풉니다.
2. Windows에서 Python 3.11 이상을 준비하고 `Start_ProbeStationControl.bat`를 실행합니다. 첫 실행은 인터넷을 통해 가상환경과 패키지를 설치합니다. 업데이트를 적용하려면 실행 중인 프로그램을 닫고 다시 엽니다.
3. `MOTION + COORDINATES → CONNECT + SAFETY`에서 Arduino USB COM 포트를 선택합니다. NI 장치에는 NI-DAQmx 드라이버가 필요합니다. NI MAX에서 모듈 인식을 확인한 후 `MEASUREMENT → Connect NI-DAQmx`를 사용합니다.

## 스위치와 펌웨어

`HOME + CALIBRATION → Read $I / $$ / status`를 눌러 EVENT LOG에서 `OPT:H2JMQ`를 확인합니다. **이전 펌웨어에서 D8은 드라이버 Enable 출력입니다.** 펌웨어 전환에 앞서 모터와 Uno의 전원을 끄고 D8의 Y− 입력 및 기존 ENA 배선을 분리합니다. 플래시 검증이 완료되면 Uno 전원을 끈 상태에서 Y− 입력을 연결합니다.

| NC 스위치 | Uno 입력 | 해당 스위치만 눌렀을 때 `L8` |
| --- | --- | --- |
| X1+ | A0 | `00000010` |
| X2+ | D7 | `00001000` |
| Y− | D8 | `00010000` |
| 모두 놓음 | — | `00000000` |

스위치 COM은 Arduino GND, NC는 지정 입력에 연결합니다. `$5=1`에서 열린 접점은 `TRIGGERED`로 표시됩니다. X1과 X2는 같은 논리 X축의 두 모터입니다.

| 모터 신호 | X1 | X2 | Y | Z |
| --- | --- | --- | --- | --- |
| DIR | A5 | D2 | A4 | D3 |
| PUL | A3 | D4 | A2 | D5 |

업로드 중에는 모터 전원을 끄고 Arduino만 USB로 연결합니다. GUI나 시리얼 모니터가 COM 포트를 사용 중이면 닫습니다. [Windows 업로드 절차 및 HEX 파일](https://github.com/Hwk040319/CAU-SDSL-3-2/blob/505ae56673da781d5a59e798ef454321548213f4/firmware/grbl_dual_x_8limits/UPLOAD_KO.md)

## 입력 시험과 HOME

1. 모터 전원을 끈 상태에서 필요하면 `Unlock`으로 `Idle`을 확인합니다. `1. Apply switch-test settings`를 누르고 스위치가 모두 놓였을 때 `READY`, 하나씩 눌렀을 때 해당 입력만 `TRIGGERED`인지 확인합니다.
2. 시료와 배선을 치우고 검증된 낮은 속도로 짧게 조그합니다. 두 X 모터의 동행, 각 축 방향, Z 접근 방향 및 이동 여유를 확인합니다.
3. `2. Apply HOME and limit settings`를 적용합니다. EVENT LOG에서 `GRBL settings verified by readback`을 확인합니다. PDF의 초기 탐색/정밀 재접촉 속도는 50/10 mm/min입니다.
4. 방향, 스위치 시험, 시료 제거와 경로 확인 항목 및 `Enable movement`를 확인합니다. 첫 시험은 `Set X HOME`, `Set Y HOME`을 따로 실행합니다. 반복 작업에는 `SET X/Y HOME`을 사용합니다.

X는 +방향으로 탐색하며 두 스위치에서 각각 정지합니다. X1/X2 트리거 위치가 3 mm 넘게 벌어지면 실패합니다. Y는 −방향으로 탐색합니다. 각 축은 저속 재접촉 위치에서 5 mm 후퇴해 스위치 해제를 확인한 뒤 25 mm 더 이동해 0을 등록합니다. **Z는 수동으로 관리합니다.**

설정 읽기에서 `$20=1`, `$21=1`, `$22=1`, `$23=2`, `$27=5`, X `$135=30`, Y `$134=30`을 확인합니다. `$130/$131`에는 실측한 안전 이동 범위를 사용합니다.

## 수동 이동과 좌표

`MANUAL JOG`에서 X/Y의 `Distance (mm)` 또는 `Pulse Count`를 고르고 이동량과 `Feed`를 확인합니다. 키보드 조그는 모션 탭에서 입력칸 밖에 포커스가 있을 때 한 번 누를 때마다 한 단계 움직입니다.

| 축 | 음의 방향 | 양의 방향 |
| --- | --- | --- |
| X | A | D |
| Y | W | S |
| Z | Shift+Z | Z |

Z 휠의 위쪽은 소자를 프로브에 접근시키는 Z+입니다. `Enable Z+ toward-probe jog`를 확인하고 간격을 직접 관리합니다. 휠 눈금은 0.001–0.1 mm/notch 범위에서 선택합니다.

- `STAGE / XY HOME=0`은 스위치로 등록한 기준입니다. `X0`·`Y0`은 해당 축의 등록 위치로 돌아갑니다. 큰 `HOME`은 X/Y 기준을 다시 찾습니다.
- `Set Sample Origin`으로 현재 시료의 작업 원점을 등록하고 `Delete Sample Origin`으로 해제합니다.
- `Save Current`와 `Go to Saved`로 위치를 저장하고 불러옵니다. 저장 위치로의 XY 이동은 X 다음 Y 순서이며 Z는 수동으로 유지합니다.
- 이동거리 교정은 실제 보낸 펄스 수를 실측 거리(mm)로 나누어 steps/mm를 구합니다. 적용 후 해당 축을 다시 HOME하고 이동량을 재확인합니다.

## DC I–V 측정

NI-9262로 전압을 인가하고 NI-9253으로 전류를 읽습니다. 출력 전에 NI MAX 모듈 인식, 외부 전류 보호회로, 접지 및 DUT 배선을 확인하고 `I verified external protection + DUT wiring`을 체크합니다.

1. `MEASUREMENT`에서 `I-V` 모드와 실제 AO/AI 채널을 선택합니다.
2. `2-terminal` 또는 `3-terminal`을 고릅니다. 3단자는 스윕 AO와 다른 `Fixed-bias AO` 및 고정 바이어스 전압을 지정합니다.
3. `Start`, `Stop`, `Step`, 편도 `Single` 또는 왕복 `Double`을 설정합니다. 기본 동작은 포인트 사이 0 V 복귀입니다. 3단자는 두 출력에 적용됩니다.
4. 샘플 속도와 개수 또는 시간, 대기시간, 반복 횟수를 확인합니다. `Measure Single Point`로 연결을 점검하고 `Run I-V Sweep`으로 스윕합니다.

그래프의 X축은 명령한 AO 전압입니다. 2단자 79 Ω 보정값은 원점을 지나는 선형 저항 모델의 추정값입니다. 비선형 소자는 raw 전류를 기준으로 분석합니다. `Export I-V CSV`로 내보내거나 `data/runs`의 요약 CSV, 원본 CSV, 메타데이터 JSON을 함께 보관합니다. 중단 시 완료된 포인트까지 확인합니다.

## 겉보기 C–V와 패드 레이아웃

`Apparent C-V` 모드에서 AO/AI 채널, 바이어스 범위, 검증한 AI StartTrigger 경로, Step 크기, 시간 창, 반복·위상 조건과 저장 폴더를 확인합니다. `Run apparent C vs bias`는 바이어스별 결과를 저장하며 `Capture step current I(t)`는 원본과 재구성 CSV를 저장합니다. `Copy CSV bundle…`로 결과 묶음을 복사할 수 있습니다.

NI-9253의 물리 취득은 최대 50 kS/s(20 µs/샘플)입니다. 더 촘촘한 equivalent-time 축은 반복 응답을 합성한 결과입니다. 겉보기 정전용량에는 배선과 입력저항의 영향이 포함되므로 기준 커패시터로 검증한 뒤 비교에 사용합니다.

`AUTOMATION`에서 패드 이름과 P1 기준 상대 X/Y를 이름 있는 레이아웃으로 저장합니다(`data/layouts.json`). 실제 시료에서 P1/P2를 Teach하고 `Generate Pad Jobs`로 좌표와 조건이 포함된 작업표를 준비합니다. **이 구성에서는 실장비 Automation Run이 비활성화되어 있으며 Z와 NI 측정은 수동으로 진행합니다.**

## 문제 해결과 종료

| 증상 | 확인할 사항 |
| --- | --- |
| COM 연결 실패 | ZIP을 완전히 압축 해제하고 `Refresh Ports`를 실행합니다. 다른 GUI와 시리얼 모니터에서 COM 포트를 닫습니다. |
| `INPUT CHECK` / `LIMIT ACTIVE` | 모터 전원을 끄고 A0/D7/D8, COM·NC 접점, 공통 GND, 커넥터를 확인합니다. |
| 설정 검증 실패 / `WAITING` | 최신 BAT로 다시 실행하고 `Read $I / $$ / status`와 설정 적용을 수행한 뒤 검증 로그를 확인합니다. |
| HOME 버튼 비활성 또는 정렬 실패 | `Idle`, `READY`, 확인란, 이동 허용, 설정 readback, 탐색 방향 및 양쪽 X의 동행과 이탈 여유를 확인합니다. |
| `ALARM:1` | 리미트 입력과 이탈 경로를 먼저 확인합니다. PDF의 제한적 이탈 조그 절차를 확인하고 이탈 뒤 HOME을 다시 잡습니다. |
| NI 채널 누락 / 출력 버튼 비활성 | NI MAX에서 모듈·드라이버를 확인합니다. 실제 AO/AI와 필요한 보조 AO, 외부 보호와 배선 확인란을 점검합니다. |

위험 시 물리 비상정지를 사용합니다. 작업을 마치면 이동과 측정을 종료하고 AO가 안전 상태인지 확인합니다. 결과 파일을 보관하고 필요하면 `Export Log`로 펌웨어 식별자, 설정 응답 및 알람을 저장합니다.
