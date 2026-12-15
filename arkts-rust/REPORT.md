# ArkTS-Rust 변환 보고 (cangjie-forge, 변형 A)

- 날짜: 2026-12-15, 변환 계약: arkts-cangjie-echo v1 (창제ArkTS-Rust 패키지 0.1.0)
- 정본 결합: 공식 ohos.ark_interop + @Interop[ArkTS] 매크로 (양방향 호출, .d.ts 자동 생성)
- 경계 규칙: foreign ABI 경유 spawn+Future.get() 금지, 비동기는 브리지 소유
- ArkTS 실실행은 not-verified (로컬 DevEco/ArkTS 툴체인 부재)

## 수치 (분모 포함)

- .cj 파일: 66개, main 포함 66/66
- AST 변환 성공: 59/66
- 변환 Rust rustc 컴파일: 11/66
- 원본 cjc 1.2.1 컴파일: 43/66
- 실행 제외(네트워크/파일쓰기/대화형/프로세스): 11건
- 양쪽 실행 대조: 10건, 출력/종료코드 동등: 8/10
- 비밀값 스캔 히트: 0건, 심볼릭 링크 0개, 파이썬 파일 0개

## 구조

- track-rust/: .cj에서 변환한 .rs (AST 실패 파일은 폴백 표기 헤더 포함)
- track-arkts/: 공개 시그니처에서 생성한 ArkTS 인터페이스 선언 .d.ts 스텁
- contract/: 계약 정본과 파일별 변환 매니페스트
- manifest.json: 파일별 SHA256, events.jsonl: append-only 이벤트
