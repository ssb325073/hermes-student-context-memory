# 학생용 설정 자료 받기

이 저장소는 강의용 Hermes **LCM-X 컨텍스트 관리·Hindsight 장기기억 설정 묶음**입니다. Hermes 전체 설치본이나 자동 설치 프로그램이 아닙니다.

## 다운로드

- [ZIP 다운로드](https://github.com/ssb325073/hermes-student-context-memory/archive/refs/heads/main.zip) 후 압축을 풉니다.
- 또는 Git이 있으면 다음을 실행합니다.

```sh
git clone https://github.com/ssb325073/hermes-student-context-memory.git
cd hermes-student-context-memory
```

Python이 설치된 환경에서 묶음의 무결성을 확인할 수 있습니다.

```sh
python3 verify_bundle.py
```

Windows에서 Python 실행 명령이 `py`이면 `py verify_bundle.py`를 사용합니다. 무결성 검사는 원본 자료의 해시만 확인하며 설치 성공을 뜻하지 않습니다.

## 에이전트에게 전달할 요청

Hermes가 설치된 컴퓨터에서 에이전트에 이 폴더를 열어 주고 다음을 전달합니다.

> APPLY_PROMPT.md를 읽고 이 컴퓨터의 Hermes에 LCM-X와 Hindsight를 설정해 줘. 기존 계정·대화·기억을 보존하고, 설치된 버전과 패치 호환성을 먼저 확인해 줘. 장기기억용 모델의 사용 가능 여부·인증·비용을 확인하고, 변경 전 백업과 실제 검증 결과·남은 작업·되돌리는 방법을 보고해 줘.

상세 절차는 [APPLY_PROMPT.md](APPLY_PROMPT.md), 원본 묶음 안내는 [README.md](README.md)를 따릅니다. [Hermes 공식 문서](https://hermes-agent.nousresearch.com/docs/)와 각 구성요소의 현재 배포 문서를 확인하세요.

## 주의사항

- 설정 JSON은 **부분 병합 자료**입니다. 기존 설정 전체를 덮어쓰지 마세요.
- 패치가 이미 반영되어 있거나 대상 버전과 다르면 중복·강제 적용하지 마세요.
- Hindsight의 예시 모델은 모든 학생 계정에서 사용 가능하다고 보장되지 않습니다. 장기기억 처리에 별도 인증이나 비용이 필요할 수 있습니다.
- 강사의 인증정보·기억 DB·브라우저·스킬·개인 이주 기록·전체 Runtime은 포함하지 않습니다.
- 이 저장소의 공개·다운로드 및 파일 무결성 확인은 각 학생 컴퓨터에서의 설치·압축·기억 저장/검색 검증과 별개입니다.

## 관련 실습

설정 자료와 별도로 [박막 보고서·다층막 색 시뮬레이션 과제](https://github.com/ssb325073/ai-agent-report-workshop)가 있습니다.

`MANIFEST.json`은 원본 학생용 묶음에 포함된 15개 파일을 검증합니다. 매니페스트 자체와 배포용 `START_HERE.md`, `.gitignore`는 그 검증 대상에 포함되지 않습니다. 원본 자료의 내용을 변경하지 않고 공개 배포 안내만 추가했습니다.
