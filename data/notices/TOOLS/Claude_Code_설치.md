# Claude Code 설치법

<aside>
🎯 목표: Claude Desktop 안의 Claude Code를 사용 준비합니다. Claude Code는 **Claude Desktop에 내장**되어 있어 별도 설치가 필요 없습니다. Claude Desktop 설치가 끝났다면 아래 순서만 따라가세요.

</aside>

터미널에서 Claude code 를 설치합니다.

[**https://code.claude.com/docs/ko/overview**](https://code.claude.com/docs/ko/overview)

macOS / Linux

```jsx
curl -fsSL https://claude.ai/install.sh | bash
```

Windows Powershell

```jsx
irm https://claude.ai/install.ps1 | iex
```

## 사용 순서 (별도 설치 불필요)

1. Claude Desktop을 켜고, 그 안의 **Claude Code 탭**으로 이동합니다
2. 처음이라면 안내에 따라 기본 설정을 마칩니다
3. 확인: Claude Code 탭에 아무 지시문이나 보내 응답이 오면 성공

## 개발 환경은 Claude Code에게 맡기기

Node.js, Git 같은 개발 환경은 직접 설치하지 말고 Claude Code에게 맡깁니다 — 아래 지시문을 그대로 보내면 확인·설치·버전 확인까지 해줍니다. ("버전을 보여줘"를 덧붙이는 건 AI의 주장을 내가 검증하는 가장 단순한 방법입니다.)

```
이 컴퓨터에서 웹 개발을 시작하려고 해.
내가 macOS/Windows 환경이야. (본인 OS로 바꿔 말합니다)

확인해 줄 것:
1. Node.js와 npm이 깔려 있는지, 깔려 있지 않다면 공식 방법으로 설치해 줘.
2. Git이 깔려 있는지, 없다면 설치해 줘.
3. 설치가 끝나면 버전 명령(node --version, npm --version, git --version) 결과를 보여줘.
```

- 설치 중 에러가 나면 → 에러 메시지를 Claude Code에 그대로 공유하세요. 어느 부분에서 난 에러인지 진단하고 직접 해결해 주기도 합니다. 해결된 것처럼 보여도 확인 절차는 거치세요.

---

## 터미널에서 직접 설치하고 싶다면 (참고)

과정 실습은 Claude Desktop의 Claude Code 탭 기준으로 진행하므로 아래 방법은 선택입니다. CLI 단독 버전이 필요할 때만 사용하세요 (Node.js 18 이상 필요).

```bash
npm install -g @anthropic-ai/claude-code   # 설치
claude --version                           # 설치 확인
```
