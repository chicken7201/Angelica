# glyphfix / Intel 월드 렌더링 조사

조사일: 2026-12-09 (KST). 소스, 런타임 계측, 실제 GTNH 복사 월드의 관찰을 구분해 기록한다.

## Upstream 통합

- 시작: `master`, `6a2be5d5`, 깨끗한 working tree.
- origin: `chicken7201/Angelica`, upstream: `GTNewHorizons/Angelica`.
- 공식 `2.2.51` = `3372b338`. 기존 HEAD 이후 `d1bf18de` (macOS SDL-GPU freeze), `3372b338` (Celeritas 2.6.3)를 merge했다.
- 통합 커밋: `ebfb37bb` (`Merge upstream 2.2.51 while preserving glyphfix and release automation`). 기록 재작성 없음.
- 유일한 충돌은 `SodiumGameOptions.read` 앞 로컬 메서드 주석과 upstream `applyDriverDefaults` 추가 사이의 충돌이었다. 새 초기화 로직과 주석을 모두 유지했다.
- `client/font`의 glyphfix 구현은 통합 전과 동일하다. 별도의 glyphfix 호환성 코드 변경이 필요하지 않아 빈 커밋을 만들지 않았다.
- `.github/workflows/release-tags.yml` 및 `gradle/mod-version.gradle.kts`는 통합 전과 동일하다. 버전 지정, 태그 생성, 릴리스 실행, 원격 push는 하지 않았다. 로컬 JAR 이름은 기존 Git 메타데이터 기반 버전 생성기가 산출한다.

## 테스트 보호와 증거

- 대상: `%APPDATA%/PrismLauncher/instances/GT_New_Horizons_2.9.2_Java_17-26/.minecraft`.
- 설정, 기존 공식 JAR, 옵션, 인스턴스 설정, GPU 레지스트리 값, 기존 로그를 `build/verification/intel-rendering/backup/`에 보관했다.
- `NRP_GPU_TEST_20261209`를 `ANGELICA_RENDER_TEST_20261209`로 복사했다. 원본 월드와 멀티플레이 서버는 테스트에 사용하지 않았다.
- JAR은 교체 전 비활성 파일로 보관하며, 최종 환경 복원 결과는 아래에 기록한다.
- Computer Use의 `@oai/sky`로 Prism과 Minecraft를 조작했다. 로딩 중에는 로그를 확인했으며 강제 종료하지 않았다.

## 실제 재현 조건 및 관찰

Windows 11, Core Ultra 5 125H, GTNH 2.9.2, Minecraft 1.7.10, Eclipse Temurin 25.0.0+36, LWJGL 3.4.3, OpenGL (LWJGL3) backend. 로그에서 `Intel(R) Arc(TM) Graphics`, `4.6.0 - Build 32.0.101.5768`을 확인했다. Java/NEI 버전 비교 결과는 사용자가 제공한 관찰이며 이번 직접 테스트와 구분한다.

공통 설정: multi-draw `INDIRECT`, streaming upload `MAP_BUFFER_RANGE`, compact vertices 사용, vertex pulling 사용, translucency `FAST`, compute culling `CPU_ONLY`. 리소스 팩과 기타 모드는 인스턴스의 기존 설정을 유지했다.

| 빌드 / GPU | 변경한 조건 | 실제 월드 결과 |
|---|---|---|
| 공식 2.2.51 / Intel | 기존 설정 | 지형 누락 재현. HUD, 손, 비 등은 보임 |
| 공식 2.2.51 / Intel | vertex pulling만 OFF | 지형 누락 유지 |
| 공식 2.2.51 / Intel | pulling OFF 유지, multi-draw만 DIRECT | 같은 위치에서 지형 표시 복구 |
| upstream 통합 직후 glyphfix / Intel | 백업한 기존 설정 복구 | 지형 누락 재현 |
| 수정 빌드 / Intel | INDIRECT, pulling ON 유지 | 지형·유리·물·나뭇잎·상자 정상, 720도 회전·512블록 이동·복귀 및 재접속 정상 |
| 통합 기준 / NVIDIA | INDIRECT, pulling ON 유지 | 정상, 720도 회전 완료 |
| 수정 후보 / NVIDIA | INDIRECT, pulling ON 유지 | 정상, 720도 회전·512블록 이동·월드 재접속 완료 |

위 결과는 indirect draw 경로를 좁히는 근거이며, Direct 옵션을 영구 우회 설정으로 적용하거나 직접 원인을 확정하는 근거로 취급하지 않는다.

증거: `official-intel.log`, `official-intel-indirect-no-pulling.png`, `official-intel-direct-no-pulling.png`, `merged-intel.log`, `merged-intel-indirect.png` (`build/verification/intel-rendering/` 아래).

## 소스 조사 범위

- 청크 메시: `AngelicaChunkBuilderMeshingTask.execute`, `TerrainVertexFormats`, Celeritas의 batch assembly / region upload / VAO-EBO 구성.
- 패스: `AngelicaRenderPassConfiguration.AngelicaPipelineState.setup/clear`, `AngelicaChunkRenderer.begin/end/render/executeBatch`, `TranslucencyLayers.beginTerrainSplit/endTerrainSplit/composite`.
- 상태: `GLSMBuffers`, `GLSMVertexInput`, `GLSMDepthStencilAlpha`, `GLSMGlStateService`, `RenderSystem` 및 `Lwjgl3GLRenderBackend`.
- TESR/immediate 전환: `DrawState.apply`, `ImmediateDrawOrder.flush`, `DepthPeel`, `DepthEcho`, `InstanceRing`.
- GPU 기능: `MultiDrawModeResolver`, `GpuCulling.availability`, `VertexFetchMode` 및 `DeviceFunctions`의 기능 감지. 실제 모드가 CPU_ONLY이므로 compute culler가 명령을 생성한 상황은 아니다.
- Intel/Windows에서는 기존 upstream `RenderSystem.initRenderer`가 DSA를 비활성화한다. 이 정책을 추가하거나 변경하지 않았다. NVIDIA와 다른 경로라는 사실만으로 원인으로 단정하지 않는다.
- Celeritas 의존 JAR은 `javap`로 읽기만 했으며 수정하지 않았다.

## 원인, 수정, 실제 게임 검증

실제 재현 경로는 CPU에서 생성한 `IndirectMultiDrawBatch`의 명령 버퍼 업로드와 indirect 소비 사이로 좁혔다. 같은 버퍼의 명령을 direct-instanced로 실행하면 지형이 나타났고, CPU 명령을 SSBO 타깃으로 업로드한 수정 빌드에서도 원래 indirect 렌더링이 복구됐다. 메시 생성 실패나 glyphfix 자체의 결함을 뒷받침하는 증거는 찾지 못했다. 드라이버 내부 원인이나 upstream 호출의 OpenGL 명세 위반을 입증한 것은 아니다.

첫 40회 계측에서 VAO/EBO, program, draw FBO, depth test 및 depth write mask의 실제 GL 값과 GLSM 캐시가 일치했다. 예를 들어 count=5706, instanceCount=1, firstIndex=0, baseVertex=20028, baseInstance=0인 정상 명령을 읽었다. 전체 프레임의 모든 GL 상태가 정상이라는 증명은 아니며 이 계측 범위 안에서 불일치를 찾지 못했다는 의미다.

같은 월드 위치에서 임시 진단 모드를 전환했다:

| 진단 경로 | 관찰 |
|---|---|
| 원래 multi-draw indirect, stride=0 | 지형 누락 |
| 명시적인 stride=20 | 지형 누락 |
| 같은 버퍼에서 개별 glDrawElementsIndirect | 지형 누락 |
| 같은 버퍼를 읽고 동일 파라미터로 glDrawElementsInstancedBaseVertexBaseInstance | 지형 표시 복구 |
| 원래 indirect 호출 직전 glFinish | 지형 누락 |
| 매 draw마다 패딩한 새 indirect 버퍼 재업로드 | 부분 표시, 해결로 인정하지 않음 |
| 같은 크기 새 indirect 버퍼 재업로드 | 지형 누락 |
| SSBO 타깃으로 새 버퍼 업로드 후 indirect 소비 | 지형 표시를 관찰했으나 후속 정지로 안정성 미확인 |

진단 중 두 번 입력/화면 정지가 발생했다. 첫 실행은 `Responding=False` 및 27초 간격의 두 스레드 덤프에서 클라이언트가 `SDL_GL_SwapWindow`에 정지한 것을 확인했다. 서버 스레드는 복사본을 계속 자동 저장했고 정상 종료 입력은 처리되지 않았다. 로그/덤프 보존 후 해당 Java 프로세스만 종료했다. 두 번째 실행의 후속 재개 시점에는 기존 프로세스가 이미 없었다. 이 정지와 원래 투명화 현상의 인과관계는 확정하지 않았다.

최소 SDL/LWJGL3 프로브에서는 같은 Intel 드라이버의 OpenGL 3.3 및 4.6 core 모두 indirect와 direct-instanced가 64/64 픽셀을 그렸다(GL error=0). 단순 기능 검사는 실제 GTNH 오류를 재현하지 못한다. 컨텍스트 flags=1로 no-error flag는 없었다.

수정은 진단 코드와 per-draw readback을 제거하고 `IndirectMultiDrawBatch.upload`의 CPU 명령 업로드만 SSBO 타깃으로 수행한다. OpenGL 버퍼 객체는 타깃 간 공유할 수 있으므로 같은 저장소를 `DRAW_INDIRECT_BUFFER`로 소비한다. 업로드한 크기와 기존 command-list 바인딩 추적을 갱신하고, 호출 전의 generic SSBO 바인딩을 `finally`에서 복원한다. 제조사 분기나 강제 동기화 없이 기존 indirect 제출, vertex pulling, 배치 캐싱을 유지한다. SSBO 미지원 및 SDL GPU는 기존 경로를 사용한다. 바인딩 조회는 배치 업로드 때 수행하며 draw마다 명령을 읽거나 재업로드하지 않는다.

관련 구현:

- `IndirectCommandUpload.upload`: 업로드 타깃 변경과 SSBO 바인딩 보존.
- `MixinIndirectMultiDrawBatch.angelica$uploadCommands`: 외부 의존성을 수정하지 않고 CPU 업로드 한 지점만 redirect (`require=1`).
- `Mixins.CELERITAS`: mixin 등록.
- `IndirectCullDrawParityTest.storageUploadedCpuIndirectMatchesDirectAcrossFrames`: opaque/cutout/sorted 데이터와 메시 변경 후 direct 비교, generic SSBO 바인딩 보존 검사.

수정 커밋은 `3e26fc5b` (`Use storage-buffer uploads for cached CPU indirect commands`)이며 upstream 병합 커밋과 독립적이다. 외부 Celeritas JAR이나 소스는 수정하지 않았다. upstream 제출 시 이 커밋만 분리할 수 있다.

Intel의 실제 수정 빌드에서 원래 `INDIRECT` / pulling ON 상태로 지형 표시, 유리·물·나뭇잎·상자, 위치 이동과 월드 재접속을 확인했다. NVIDIA에서도 같은 빌드와 옵션으로 정상 지형과 테스트 블록을 확인했다. 두 GPU의 실제 사용 여부는 OpenGL Renderer 로그로 확인했다. 자세한 회전·이동 검사와 성능 수치는 후속 표에 기록한다.

NVIDIA의 실제 renderer는 `NVIDIA GeForce RTX 3050 4GB Laptop GPU/PCIe/SSE2`, OpenGL `4.6.0 NVIDIA 581.29`이다. 수정 후보에서 512블록(32청크 거리) 직선 이동을 완료했고, 이동 중 눈 덮인 지형과 나무가 정상 표시됐다. 이동 종료 로그의 x=506.5 및 재접속 후 테스트 지점의 지형·유리·물·나뭇잎을 확인했다. 한 지점의 chunk mesh를 다시 읽는 월드 재접속도 정상이다. NVIDIA 직선 이동 측정은 17,434 frames / 51.25s, 평균 2.94ms, p99 9.96ms, 최대 192.65ms였다. 비교 기준 없는 이동 수치이므로 성능 회귀율로 해석하지 않는다.

Intel에서는 코드 커밋 후 새로 빌드한 JAR로도 720도 회전을 완료했다. 유리 뒤 지형, 물, 나뭇잎과 상자가 opaque 지형과 함께 표시됐으며 `final-intel-pan-blocks.png`에 남겼다. 7,554 frames / 24.05s, 평균 3.18ms, p50 2.42ms, p99 10.67ms, 최대 151.00ms였다. 오류가 있는 Intel 기준 빌드는 지형 자체를 그리지 않으므로 그 FPS를 수정 빌드의 성능 기준으로 사용하지 않는다.

Intel 512블록 직선 이동도 완료했다(x=-5.5에서 506.5, render distance 9 chunks). 출발 청크의 렌더 거리 밖까지 이동한 뒤 도구가 출발 위치로 복귀했고 지형이 다시 표시됐다. 이후 월드를 나갔다 재접속해 메시를 다시 로드한 상태에서도 정상이다. 13,606 frames / 51.25s, 평균 3.77ms, p50 2.72ms, p99 13.12ms, 최대 143.96ms. `final-intel-pan-traverse.log`, `final-intel-distant-chunks.png`, `final-intel-rejoin.png` 참조. F3+A 키 조합은 확실한 작동을 확인하지 못해 통과 항목으로 계산하지 않았다. 청크 갱신 검증은 이동·복귀와 월드 재접속 결과에 근거한다.

수정 빌드에서 `/say Glyphfix 한글 ⁰¹²³⁴⁵⁶⁷⁸⁹ ₀₁₂₃₄₅₆₇₈₉`를 실행해 한글과 첨자 글리프가 사각형으로 깨지지 않는 것을 확인했다(`final-intel-glyphfix.png`). 기존 리소스 팩의 글꼴과 레시피 표시 화면 내 한글 표기도 관찰했다. 모든 언어·리소스 팩 조합을 검사한 것은 아니다.

수정 빌드의 Intel 세션(13:27 이후와 14:00~14:06), NVIDIA 세션(13:38 이후와 13:53~14:00)은 정상적으로 월드를 나가고 클라이언트를 종료했다. 수정 빌드에서 입력 정지나 투명화 재발은 관찰하지 못했다. 장시간 플레이의 안정성을 증명하는 길이는 아니다. 임시 진단 빌드의 두 정지는 앞 절과 같이 별도로 기록했다.

관련 upstream 보고: [#2404](https://github.com/GTNewHorizons/Angelica/issues/2404), [#2038](https://github.com/GTNewHorizons/Angelica/issues/2038), [#2338](https://github.com/GTNewHorizons/Angelica/issues/2338). 이는 별도 사용자의 관찰이다. 특히 드라이버 내부가 파라미터를 잘못 읽는다는 댓글의 추론을 이번 조사에서 입증한 사실로 취급하지 않는다. [OpenGL indirect 호출 문서](https://docs.gl/gl4/glMultiDrawElementsIndirect)는 stride=0과 동일 파라미터 direct-instanced 비교의 명세 근거다.

## 자동화 검사

통합 기준 빌드:

```powershell
.\gradlew.bat check assemble -x :lwjgl3-backend:glesTest -x :sdl-gpu:glsmSdlTest --continue --no-daemon --console=plain
```

`BUILD SUCCESSFUL` (6분 10초). 집계 4,103 tests, 0 failures/errors, 26 skipped. `merged-check.log`, `merged-test-summary.json` 참조. 이 통과 결과에도 실제 월드 오류가 재현되므로 해결 판정에 사용하지 않는다.

수정 후 같은 `check` 명령은 1분 38초에 성공했다. 4,104 tests, 0 failures/errors, 26 skipped (`candidate-full-check.log`, `candidate-test-summary.json`). `:glCoreTest --tests '*IndirectCullDrawParityTest'`의 6개 검사도 통과했다.

제외했던 장치 검사를 별도로 실행했다. GLES는 `SDL_CreateWindow: Could not initialize OpenGL / GLES library`로 초기화에 실패해 미검증이다. SDL GLSM은 최초 실행에서 `Could not create D3D12Device (0x887A0007)`로 한 클래스 초기화에 실패했다. 단독 재실행 `:sdl-gpu:glsmSdlTest --rerun-tasks`는 성공했다(263 tests, 0 failures/errors, 1 skipped, `candidate-sdl-retry.log`). 장치 생성 실패를 렌더링 출력 성공으로 계산하지 않았다.

## 성능 비교 방법

Prism의 임시 JVM 인자 `-Dangelica.debug.tooling=true -Dangelica.flyby.pitch=20`으로 기존 `/angelica flyby` 도구를 활성화했다. 별도 제품 진단 코드는 추가하지 않았다. 같은 복사 월드, 원점 (-5.5, -76.5), yaw -90, 자동 높이 123.62, 400 tick 준비 후 720도 회전을 사용했다. 도구가 시간·날씨를 고정하고 프레임 제한을 해제하며, 완료 후 옵션과 플레이어 위치를 복원한다. 측정 중 빌드나 다른 GPU 검사를 실행하지 않았다.

| NVIDIA / 720도 pan | 프레임 / 측정 시간 | 평균 | p50 | p99 | 최대 | GC |
|---|---|---|---|---|---|---|
| upstream 통합 기준 | 7,462 / 24.05s | 3.22ms | 2.66ms | 9.99ms | 51.16ms | 3회 / 73ms |
| 수정 후보 | 8,764 / 24.05s | 2.74ms | 2.29ms | 8.02ms | 79.74ms | 0회 |

로그: `merged-nvidia-pan.log`, `candidate-nvidia-pan-traverse.log`. 단일 실행이며 캐시, GC, 드라이버 클럭과 온도 차이를 통제하지 못했다. 평균/p99 저하가 보이지 않았다는 관찰이며 속도 향상 보장이나 장시간 hitch 부재의 증명은 아니다. 최댓값은 수정 후보에서 더 높았다.

## 최종 빌드 및 산출물 구분

코드 커밋 후 `assemble --no-daemon --console=plain` 성공(1분 54초, `final-assemble.log`). 이 빌드의 실제 Intel 테스트 JAR SHA-256은 `AB1F31149D51926AA87FA0A00D6C92C6AD827ADC9ACBAF4A77AD377E7F1B584C`이다. NVIDIA에서 실행한 앞선 후보 JAR은 `44369F7DD32F22BE804143D98BF1E2DD07089D0D6A3576EFBF5EC24A222908D2`이며 제품 소스는 동일하다. 테스트 JAR과 로그는 `build/verification/intel-rendering/`에 보관했다.

문서 커밋 `46b92c63` 후 깨끗한 Git 상태에서 최종 전달용 `assemble`도 성공했다(1분 8초, `clean-final-assemble.log`). 기존 `build/libs` JAR은 필요한 실행 검증본을 보관한 뒤 정리했다. 최종 파일은 `build/libs/angelica-2.2.30fork-glyphfix2-master.18+46b92c63af.jar`, SHA-256 `E0FF246CBBB1D6ECB3DED346067A9ABB47C0D7D3E0080C364493858B0D504DAC`이다. 파일명의 기존 fork 태그 기반 접두사는 그대로이며, 코드에는 공식 2.2.51이 merge되어 있다. 버전 생성 스크립트와 릴리스 workflow를 변경하거나 버전을 수동 지정하지 않았다.

실행 검증본과 최종 산출물의 클래스 차이는 `build/verification/intel-rendering/final-artifact.json`에 기록했다. Intel 및 NVIDIA에서 실제 실행한 두 JAR 각각에 대해 5,761개 클래스 전체를 비교했다. 상수 풀의 자동 생성 버전 문자열만 정규화하면 모든 클래스 바이트가 일치하며 추가·삭제 클래스도 없다. 최종 파일 자체의 새 게임 세션을 반복 실행한 것은 아니고, 위 실제 게임 검증본과 제품 코드가 같은 재패키징임을 확인한 것이다. 이 최종 결과 문서 갱신에는 제품 소스 변경이 없다.

## 테스트 환경 복원

- 게임과 Prism은 정상 종료했다. 로딩이 진행되는 프로세스를 강제 종료하지 않았다.
- 테스트 JAR 3개는 인스턴스에서 `installed-test-jars/` 증거 디렉터리로 회수했다. mods에는 원래 `angelica-2.2.51.jar`만 활성화되어 있다. SHA-256 `3EBF0AA371C4E8D0743756DF2657BEA6F3005334A197BCA26D4E6DBD1B7ECEA7`로 원본 백업과 일치한다.
- `options.txt`, `optionsnf.txt`, `config/angelica-options.json`은 원본 백업과 바이트 해시가 일치한다(`restored-options.json`). `options.txt`는 게임이 키 저장 순서만 바꾼 것을 확인한 뒤 원본 순서까지 복원했다.
- `OverrideJavaArgs=false` 및 원래 없던 `JvmArgs` 키 제거로 임시 debug/flyby JVM 인자를 해제했다. 실행 시간 등 Prism 자체 운영 기록은 덮어쓰지 않았다.
- GPU 레지스트리는 이번 테스트 직전 저장한 해당 Temurin `javaw.exe`의 값만 복원했다. 원래 값이 없었으므로 테스트 값을 제거했다. 다른 실행 파일의 GPU 설정은 변경하지 않았다.
- 임시 diagnostic switch 파일은 제거했다. backend 계측 소스와 과도한 로그는 제품 소스에 남기지 않았다. 테스트용 복사 월드와 증거 파일은 보존했다. 원본 월드와 멀티플레이 서버에는 접속하지 않았다.
- NEI `2.8.176-GTNH` 및 별도 NEI Recipe Panel JAR은 교체하지 않았다.

## 남은 제한과 수동 검증 항목

- 직접 확인한 해결 범위는 위 Intel 드라이버와 GTNH 월드/옵션이다. CPU indirect 저장소와 드라이버 사이의 호환성 문제를 좁혀 재현 환경에서 완화했지만 드라이버 내부의 정확한 실패 원리는 미확정이다. 최소 GL 프로브에서 재현되지 않았으므로 모든 Intel indirect 기능이 고장났다고 일반화할 수 없다.
- 하루 이상 플레이, 큰 기지와 다수 TESR, 다른 차원·기후·모드 조합, 셰이더 팩 및 FAST 이외의 반투명 모드는 별도 수동 검증이 필요하다. 물·유리·나뭇잎과 상자는 검사했지만 모든 TESR/immediate 경로를 순회하지는 않았다.
- AMD, 다른 Intel 세대/드라이버, macOS, OpenGL SSBO 미지원 fallback의 실제 게임 검증은 하지 않았다. GLES는 장치 초기화 실패로 미검증이며 SDL GPU는 자동화 검사만 수행했다.
- Zulu Java 25.0.5 비교는 사용자가 제공한 결과이다. 이번 실제 게임 재검증은 Temurin 25에서 수행했다.
- 성능은 짧은 단일 경로 관찰이다. 최대 프레임 시간의 일회성 상승과 임시 진단 빌드 정지의 원인은 추가 조사 대상이다.
