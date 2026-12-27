# Enterprise Agent Harness Playbook

[English](README.md)

**모델은 빌리고, Harness는 소유한다.**

AI 에이전트에서 회사가 직접 만들어야 하는 부분을 모은 저장소입니다. 신원과 권한, 업무 맥락, 도구 연결, 승인, 평가, 감사, 비용을 다루는 참고 설계와 실행해 볼 수 있는 예제, 업무에 쓰는 양식이 있습니다.

> **상태:** 초안입니다. 구조 설명은 참고 설계이고, 예제는 실행과 시험을 마쳤지만 학습용이며 운영용이 아닙니다.

## 어떤 문제를 푸나

뛰어난 모델은 웬만한 질문에 모두 답합니다. 정작 회사가 매일 묻는 질문에는 답하지 못합니다.

> P-101을 다음 달에 정비해도 되는가?

모델은 시스템 세 곳이 이 펌프를 서로 다른 이름으로 부른다는 것을 모릅니다. 묻는 사람이 생산 계획을 봐도 되는지, 그 계획이 최신인지, 담당자라면 여유를 며칠 두는지, 작업 지시를 만들기 전에 누가 동의해야 하는지도 모릅니다. 더 좋은 모델로 바꿔도 해결되지 않습니다. 빠진 것은 모델 바깥의 모든 것, 바로 Harness입니다.

모델은 몇 달마다 바뀝니다. 이름, 규칙, 권한, 평가 문항은 회사에 남아 쌓입니다. 그래서 직접 소유하고, 특정 모델이나 SDK, 업체에 묶이지 않게 둘 가치가 있습니다.

## 구조

![Harness 구조: 모델은 제안하고 Harness가 결정한다](docs/images/architecture.ko.svg)

**모델은 제안하고, Harness가 결정합니다.** 1~5층은 모든 요청이 지나가고, 6~8층은 에이전트를 관리합니다. [기준 구조](docs/architecture.ko.md)에서 여덟 층의 책임, 입력과 출력, 고려할 점, 실패했을 때의 동작을 설명합니다. 게이트웨이와 개별 서버, 인증과 권한, 맥락과 기억처럼 [자주 섞이는 경계](docs/architecture.ko.md#자주-섞이는-경계)도 나누어 적었습니다.

## 바로 실행해 보기

Python 3.11 이상이면 됩니다. 설치할 패키지도, API 키도, 네트워크도 필요 없습니다. 예제의 화면과 데이터는 영어입니다.

```bash
git clone https://github.com/EdgarBae/enterprise-agent-harness-playbook.git
cd enterprise-agent-harness-playbook/examples/p101

python run.py ask --user planner "Can we take P-101 down for maintenance next month?"
```

```text
Verdict: CONDITIONAL

Reasons
  - latest inspection 2031-03-12: caution, vibration 5.8
  - spare part shaft seal assembly: stock 2, required 1
  - spare part bearing: stock 4, required 2
  - stoppable 2 days, needed 5 days (maintenance plus margin), standby P-102 vibration 2.1 (limit 4.5 or lower)

Next actions
  - Confirm a changeover run of standby P-102 before the job.

Evidence
  - maintenance history (maintenance) {"equipment_id": "P-101"}: ok, rows 2/2, as of 2031-03-14
  - spare part stock (spare_parts) {"equipment_id": "P-101"}: ok, rows 2/2, as of 2031-03-13
  - production plan (production_plan) {"process_id": "U11", "month": "2031-04"}: ok, rows 1/1, as of 2031-03-01
  - maintenance history (maintenance) {"equipment_id": "P-102"}: ok, rows 1/1, as of 2031-03-14
```

규칙의 이유와 거친 단계는 줄였습니다.

2031년 4월에는 공정을 2일만 멈출 수 있는데 정비에는 여유를 포함해 5일이 필요합니다. 예비 펌프 P-102가 정상이라 "조건부 가능"이라고 답합니다.

생산 계획을 볼 수 없는 사람으로 물으면 추측하지 않고 "판단할 수 없음"과 그 이유를 답합니다.

```bash
python run.py ask --user maintainer "Can we take P-101 down for maintenance next month?"
```

작업 지시를 만드는 일은 요청만 할 수 있고, 다른 사람이 내용을 보고 승인해야 실행됩니다.

```bash
python run.py request --user planner "Can we take P-101 down for maintenance next month?"
python run.py review  --user manager <요청 번호>
python run.py approve --user manager <요청 번호>
python run.py audit   --user auditor
```

평가와 시험은 이렇게 돌립니다.

```bash
python evaluate.py
python -m unittest discover -s tests
```

**예제에는 언어 모델이 없습니다.** 모델 자리에 간단한 규칙을 넣어 Harness가 하는 일만 따로 보고 시험할 수 있게 했습니다. 시험에서는 쓰기 도구를 바로 부르거나, 확인할 자료를 건너뛰거나, 끝없이 되풀이하는 잘못된 모델 역할을 넣어 막히는지 확인합니다. [예제 설명](examples/p101/README.md)

## 무엇이 있나

| 하려는 일 | 시작할 곳 |
|---|---|
| **우리 회사에 무엇이 빠졌는지 본다** | [진단 점검표](assessment/checklist.ko.md): 질문 27개와 결과 읽는 법 |
| **설계한다** | [기준 구조](docs/architecture.ko.md) |
| **돌려 본다** | [P-101 예제](examples/p101/README.md) (영문) |
| **운영한다** | [양식 15종](templates/README.ko.md): 에이전트와 도구 등록부, 권한표, 승인 기준, 공개 전 점검표, 토큰 예산 등 |

**우리 회사에 적용하려면** 현업, IT, AX 담당자가 한 명씩 모여 진단 점검표에 답해 보세요. 다음 업무를 막고 있는 것 세 가지를 고르고, 실제 질문 하나를 1~6층에 얇게 이어 봅니다. 순서는 [만드는 순서](docs/architecture.ko.md#만드는-순서)에 있습니다.

## 범위와 한계

- **프레임워크가 아닙니다.** 제품에 가져다 넣으려고 만든 코드가 아닙니다.
- **실제 MCP 서버나 클라이언트가 아닙니다.** 게이트웨이는 어떤 검사가 어디에 있어야 하는지 보여 줍니다. 에이전트 SDK, 워크플로 프레임워크, MCP를 연결할 자리는 인터페이스로 나눠 두었지만 연결 코드는 없습니다.
- **운영 수준의 보안이 아닙니다.** 로그인은 흉내만 냈고 저장소는 잠금이 없는 로컬 파일입니다.
- **표준이 아닙니다.** 설계할 때 고른 방법과 그 이유를 적었습니다. 회사에 따라 다른 선택이 맞을 수 있습니다.
- **회사 자료가 없습니다.** 데이터, 이름, 숫자는 모두 지어낸 것입니다.

## 배경

저는 Enterprise AI Architect [배봉환(Edgar Bae)](https://edgarbae.dev/ko/about/)입니다. 무엇을 해 보고 무엇을 실패했고 무엇을 바꿨는지는 [Enterprise AX 실전기](https://edgarbae.dev/ko/writing/)에 썼습니다. 이 저장소에는 가져다 쓸 수 있는 것만 모았습니다.

## 함께 고치기

바로잡을 것이나 "해 봤는데 안 됐다"는 경험을 환영합니다. [CONTRIBUTING.md](CONTRIBUTING.md)를 참고하세요. 기준 문서는 영문판입니다.

## 라이선스

[MIT](LICENSE)
