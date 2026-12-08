# SDSL_GRBL

GRBL probe station 제어

- [한국어 사용설명서](docs/manual.md)
- [웹 매뉴얼 소스](docs/index.html)

웹 매뉴얼은 저장소를 내려받아 `docs/index.html`을 브라우저에서 열면 읽을 수 있습니다. GitHub Pages에 게시할 때는 `main` 브랜치의 `/docs`를 게시 폴더로 지정합니다.

설명서 대상은 Windows용 Probe Station Control과 `H2JMQ` 펌웨어입니다. 장비 연결과 운용에는 Windows 앱을 사용합니다.

## 장비 제어 웹 앱

Arduino와 NI-DAQ가 연결된 Windows PC에서 실행합니다. USB 및 NI-DAQmx 연결은 장비 PC에서 관리하고 브라우저는 사설 LAN으로 접속합니다. 웹 화면에서 상태와 XYZ 좌표, X/Y HOME, 수동 조그, I–V 스윕과 요약·원본 CSV를 사용할 수 있습니다.

### Windows에서 실행

PowerShell에서 이 저장소를 복제한 폴더로 이동합니다. Git, Python 3.11 이상과 NI-DAQmx Windows 드라이버를 준비합니다. 제어 엔진은 호환성이 검증된 별도 체크아웃을 사용합니다.

```powershell
git clone https://github.com/Hwk040319/CAU-SDSL-3-2.git ..\ProbeStationCore
git -C ..\ProbeStationCore checkout --detach 505ae56673da781d5a59e798ef454321548213f4
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r ..\ProbeStationCore\requirements.txt
ipconfig
.\.venv\Scripts\python.exe web\serve.py --core ..\ProbeStationCore --listen 192.168.0.225
```

예시 IP를 장비 PC의 실제 LAN IPv4 주소로 바꿉니다. 같은 네트워크의 브라우저에서 `http://192.168.0.225:8765`를 열고 서버 콘솔에 표시된 접속 키를 입력합니다. Windows 방화벽에서는 필요한 경우에만 TCP 8765 인바운드를 개인 네트워크의 로컬 서브넷으로 허용합니다. 이 서버는 평문 HTTP를 사용하므로 신뢰하는 실험실 네트워크에서만 사용하고 외부 포트 포워딩은 피합니다.

### 운용

- 장비 PC에서 기존 Windows GUI와 웹 서버를 동시에 실행하면 장치 연결이 충돌할 수 있습니다. GUI를 종료하고 웹에서 연결합니다.
- GRBL을 연결하고 `H2JMQ`를 확인합니다. [스위치 시험과 HOME 절차](docs/manual.md)를 따라 확인란과 설정 읽기 검증을 마친 뒤 X/Y HOME을 실행합니다.
- Z는 수동 조그만 지원합니다. Z+는 한 단계마다 접근 확인이 필요합니다. 실제 이동과 전기 출력을 시작하기 전에 현장 작업자가 경로와 보호회로를 확인합니다.
- 측정 탭에서 NI-DAQ를 연결하고 채널 및 조건을 선택합니다. 외부 전류 보호와 DUT 배선을 확인한 뒤 I–V 스윕을 시작합니다. 완료 또는 정지한 스윕의 CSV와 설정 JSON을 브라우저에서 받아볼 수 있습니다. 서버의 원본은 `ProbeStationCore/data/runs`에 저장됩니다.
- 접속 키를 공유한 브라우저들은 같은 장비 상태를 봅니다. 한 명의 작업자가 한 브라우저로 조작합니다. 인증 요청이 20초간 끊기면 서버가 이동 허용을 해제하고 이동 중지 및 스윕의 다음 포인트 취소를 요청합니다. 긴급 상황에는 현장의 물리 비상정지를 사용합니다.
- 서버 종료는 장비 PC 콘솔에서 Ctrl+C를 누릅니다. 측정 중이면 현재 포인트가 끝나고 기존 엔진의 안전 출력 복귀가 완료되어야 정상 종료됩니다.

실장비 없이 시험하려면 실행 명령에 `--mock`을 추가하고 `--listen`을 생략한 뒤 `http://127.0.0.1:8765`에 접속합니다. 이 모드는 실제 포트나 NI 장비에 연결하지 않습니다.
