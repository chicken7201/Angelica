# upstream 통합 및 회귀 검증 — 2026-12-01

기존 `02b2212c`(2.2.47 통합 이후)에 upstream `master`의 `963b815eaa976567953f25c9429e6eb78ed1dde5`를 병합했다. 이 커밋은 `2.2.49` 태그에서 1개 커밋 뒤이며, 총 8개 커밋을 포함한다. 시작 시 충돌 8개가 모두 해결되어 스테이징된 상태였고, 남은 검증만 수행했다.

## 반영한 변경

- 메뉴 배경 흐림(Blur, #2378): `MenuBlur`, `GuiScreen`/`EntityRenderer` 믹스인, 설정 항목과 번역, 라이선스 표기를 추가했다.
- Darkmode Transformer 타깃 확장(#2380): NEI, ServerUtilities 관련 문자열 재색상 대상을 추가했다.
- 유체·기체 컬링(#2383): `HiddenFluidTops`와 `RenderBlocks`/`RenderBlockFluid` 믹스인으로 가려진 유체 면을 건너뛴다.
- 블록 별칭 API(#2381): 셰이더팩용으로 블록을 다른 블록으로 별칭 지정하는 API를 `ShaderPacks`에 추가했다.
- SDL GPU 버퍼 쓰기 순서 수정, LWJGL 3.4.3/lwjgl3ify 3.1.1, Vertex Pulling(#2387): `StorageLimitProbe`, quad-relative 정점 타입/인코더, celeritas 2.6.2를 반영했다.
- GregTech 광석 깜빡임 수정(#2382), Windows AMD vertex pulling 수정(#2388).
- 일부 CI의 GL 테스트 실패 수정(#2389): `:glsm:logHostCpu`와 `GALLIUM_OVERRIDE_CPU_CAPS`, supersampling 검사 격리를 적용했다.

## 충돌 해결과 로컬 수정 보존

upstream이 건드린 파일은 148개이고, 스테이징된 변경도 같은 148개다. 그 외 파일은 변경되지 않았다.

- 102개는 upstream 내용과 바이트 단위로 같다.
- 39개는 주석·공백을 제외하면 upstream과 같다.
- 2개는 upstream의 삭제를 그대로 반영했다(`CeleritasQuadView`, `MixinChunkMeshBufferBuilder`).
- 5개는 upstream과 로컬 내용이 섞여 있다. `Lwjgl2GLRenderBackend`의 OpenGL 4.0 미지원 환경 ARB blend 경로, `Mixins`/`TargetedMod`의 로컬 믹스인 등록(충돌 보고서, 글꼴 진단, 청크 라이트맵, GregTech 조명·인벤토리 조명, GregTech 타깃), `AngelicaRenderPassConfiguration`의 terrain depth 상태 복원, `AttributeTransformer`의 캐시된 인벤토리 라이트맵 유니폼이 남아 있다.

글꼴(glyphfix) 코드는 `RetainedTextStore`와 `DarkModeFontTransform`만 변경됐고 두 파일 모두 주석을 제외하면 upstream 내용이다. 각각 SDL GPU 매핑 쓰기와 Darkmode 대상을 추가하는 upstream 변경이며, 나머지 글꼴 글리프·첨자·텍스처 수명·리소스 재로드 보호 코드는 기존 HEAD와 같다.

`.github/workflows/`와 `gradle/mod-version.gradle.kts`는 기존 HEAD와 같다. upstream은 `release-tags.yml`을 수정하고 네이티브 빌드 워크플로 2개를 추가했지만, 로컬 릴리스 자동화를 유지하기 위해 적용하지 않았다. Discord 알림이나 CurseForge/Modrinth 배포는 추가하지 않았다. 변경 파일의 UTF-8 디코딩, `git diff --check`, 충돌 마커 부재를 확인했다.

## 검증 및 산출물

```powershell
$env:VERSION = '2.2.49fork-glyphfix1'
.\gradlew.bat check assemble -x :lwjgl3-backend:glesTest -x :sdl-gpu:glsmSdlTest --continue --no-daemon --console=plain
.\gradlew.bat :sdl-gpu:glsmSdlTest --no-daemon --console=plain
```

이 Windows 환경에서는 GLES 초기화가 실패하므로 GLES 전용 작업만 명령행에서 제외했다. SDL GPU 장치 검사는 전체 `check`에서 D3D12 장치 초기화가 간헐적으로 실패해(아래 참고) 단독 실행으로 검증했다.

전체 검사는 4,365개 중 4,338개 통과, 27개 건너뜀, 실패·오류 0개였다. root `test` 1,397, root `glCoreTest` 646, `glsm` 모듈 1,184, `sdl-gpu` 모듈 1,113, `tracy-client` 25개다. glyphfix, 글꼴 GL 상태, Unicode 텍스처 수명, 인벤토리 조명, terrain depth, 새 흐림·유체 컬링·vertex pulling 회귀 검사를 포함한다. 실제 모드팩 플레이와 화면·FPS 비교는 수행하지 않았다.

배포용 JAR은 `build/libs/angelica-2.2.49fork-glyphfix1.jar`이며 2026-12-01 00:33에 생성됐다(이후 소스 변경 없음). 버전은 로컬 검증용이며 원격 push, tag 또는 release 생성은 하지 않았다.

검증 로그와 집계는 `build/verification/upstream-20261201-2.2.49/`에 있다. `check-without-sdl-device.log`가 최종 통과 실행, `check-serial.log`가 장치 검사를 포함한 실행(1건 실패), `sdl-device-test-alone.log`가 장치 검사 단독 통과 실행이다. `merge-analysis.json`, `preservation.json`, `test-summary.json`에 병합 범위와 보존·테스트 집계를 기록했다.

## 남은 이슈

장치 검사를 포함한 전체 `check` 실행에서는 `DepthStencilReadbackTest`의 `initializationError`가 `No SDL GPU device: Could not create D3D12Device`(DXGI 0x887A0007)로 실패했다. 같은 작업을 단독 실행하면 263개가 모두 통과하고, 검사 클래스가 앞쪽 순서로 실행될 때도 통과한다. 즉 병합 결과물이 아니라 이 머신의 D3D12 장치 상태와 검사 실행 순서에 따른 간헐 실패다. 통합 이전 2.2.47 검사에서는 이 작업이 통과했으므로, upstream이 이번에 추가한 실제 장치 검사 수가 늘어난 영향으로 보인다. 재현 시에는 `:sdl-gpu:glsmSdlTest`를 단독 실행해 결과를 확인한다.
