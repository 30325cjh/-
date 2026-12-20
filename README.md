# PocketDisplay

Windows 보조/가상 디스플레이 화면을 iPhone Safari에 같은 Wi-Fi로 전송하는 개인용 도구입니다.

## 기능
- iPhone Safari 실시간 화면 표시
- PIN 기반의 기본 접속 확인
- 세로/가로 화면 자동 레이아웃
- 마우스 이동·클릭·휠 기능 없음
- iPhone 키보드 입력(한글 포함)과 기본 키 전달
- Windows 디스플레이 선택 및 목록 새로고침
- IDD 장치 생성/종료 도우미 연동

## Windows 앱 빌드
GitHub Actions의 **Build PocketDisplay** 실행에서 \`PocketDisplay-Windows\` 아티팩트를 받을 수 있습니다.

## IDD 드라이버 빌드
\`driver/\`에는 Microsoft Windows Driver Samples의 Indirect Display Driver 예제를 바탕으로 한 소스와 PocketDisplay용 소프트웨어 장치 도우미가 있습니다. GitHub Actions의 \`build-idd\` 작업은 WDK 환경에서 x64 드라이버 DLL 및 장치 도우미 EXE를 빌드합니다.

Microsoft 원본 예제는 단순한 가상 모니터 열거 샘플이며, 이 프로젝트도 아직 정식 배포용 드라이버로 서명된 제품이 아닙니다. 빌드가 성공했다고 해서 Windows에서 드라이버 설치/로드까지 보장되는 것은 아닙니다.

## 드라이버 서명 관련 중요 안내
Windows 디스플레이 드라이버는 시스템의 드라이버 서명 정책을 통과해야 합니다. 이 저장소의 CI는 드라이버 소스를 빌드하지만 Microsoft 정식 서명을 발급하지 않습니다. 서명 정책을 낮추거나 Secure Boot/Windows 보안 기능을 끄는 절차는 포함하지 않았습니다. 신뢰할 수 있는 적절한 서명이 없는 드라이버는 설치하지 마세요.

드라이버가 Windows에 정상적으로 설치되고 장치가 등록된 뒤에만 PocketDisplay 앱의 **가상 디스플레이 시작** 버튼이 실제 모니터를 만들 수 있습니다.

## 실행
1. Windows 앱과 드라이버 구성 요소를 같은 폴더에 둡니다.
2. Windows에서 가상 디스플레이 드라이버가 정상 설치되어 있는지 확인합니다.
3. PocketDisplay.exe 실행 후 **가상 디스플레이 시작**을 누릅니다.
4. **목록 새로고침** 후 전송할 디스플레이를 선택합니다.
5. iPhone과 노트북을 같은 Wi-Fi에 연결하고 앱에 표시된 주소를 iPhone Safari에서 엽니다.
6. 앱 창에 표시된 6자리 PIN을 입력합니다.

## 제한 및 보안
- 인터넷에 포트 8765를 공개하지 말고 로컬 Wi-Fi에서만 사용하세요.
- PIN은 기본적인 접속 확인용이며 HTTPS 암호화가 아닙니다.
- 화면은 보기 전용입니다. 마우스 입력은 제공하지 않습니다.
- 키보드 입력은 Windows의 현재 활성 입력 대상에 전달됩니다. 선택한 디스플레이의 창으로 자동 포커스를 옮기지는 않습니다.
- iOS Safari는 페이지가 기기 방향을 강제로 고정할 수 없습니다. 기기를 가로로 돌리면 가로 UI로 전환됩니다.
