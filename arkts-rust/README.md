# arkts-rust (cangjie-forge)

창제(.cj) 파일을 ArkTS-Rust로 변환한 산출물이다. 변형 A.

- 정본 결합 지점은 공식 ohos.ark_interop + @Interop[ArkTS]이며, track-arkts의 .d.ts 스텁은 그 선언 표면을 로컬에서 미러링한다. ArkTS 실실행은 not-verified다.
- track-rust의 .rs는 cangjie-rust AST 변환기 산출물이며 파일별 상태는 contract/files 매니페스트에 있다.
- 수치는 REPORT.md 참조. 변환 59/66, rustc 11/66, 동등 8/10.
