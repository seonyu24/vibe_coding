# Week 03 기록 (2026-12-03)

## 1. 이번 주 목표
- 2주차에 세운 실행 명세서(v1)대로 계산 함수, 실행 스크립트, 시각화를 구현한다.
- 함수를 하나씩 AI에게 요청하고, 만들 때마다 단위 테스트로 바로 검증한다.

## 2. 가상 테스트 케이스 (손계산 정답 먼저 작성)
논문 사례 3개만으로는 멘델 조합을 모두 검증할 수 없어서, 정답을 손으로 계산할 수 있는 가상 케이스 8개를 만들었다.
파일 위치: `data/test/`, 정답표: `data/test/expected_results.csv`

| 파일 | 아버지 × 어머니 | 조부모 | 기대 확률 | 근거 |
|---|---|---|---|---|
| test01 | normal × normal | - | 0.0 | AA × AA |
| test02 | normal × carrier | - | 0.0 | AA × Aa |
| test03 | normal × affected | - | 0.0 | AA × aa, 자녀는 모두 Aa |
| test04 | carrier × carrier | - | 0.25 | Aa × Aa |
| test05 | carrier × affected | - | 0.5 | Aa × aa |
| test06 | affected × affected | - | 1.0 | aa × aa |
| test07 | unknown × unknown | 4명 모두 carrier | 1/9 ≈ 0.1111 | 부모 각각 Aa일 확률 2/3 → (2/3 × 1/2)² |
| test08 | unknown × unknown | 모두 unknown | 0.0 ~ 0.25 | 정보 없음 → 범위 |

## 3. 구현한 함수

### `mendel_utils.py` — 계산 도구 (4개)
| 함수 | 하는 일 |
|---|---|
| `status_to_genotype(status)` | normal→AA, carrier→Aa, affected→aa, unknown→None. 그 외 값은 ValueError |
| `child_genotype_probs(father_gt, mother_gt)` | 분리 법칙으로 생식세포 확률을 구하고 퍼넷 사각형으로 자녀 유전자형 확률 계산 |
| `parent_genotype_dist(status, gf_status, gm_status)` | 부모가 unknown이면 조부모로 추정. aa를 제외하고 다시 나누는 조건부 확률 (carrier×carrier → AA 1/3, Aa 2/3) |
| `calc_risk(father_dist, mother_dist)` | 자녀가 aa일 확률. 정보가 없는 부모는 AA·Aa 두 극단으로 계산해 (최소, 최대) 범위 반환 |

### `run_pipeline.py` — 실행 스크립트 (7개)
| 함수 | 하는 일 |
|---|---|
| `find_input_files(folder)` | 폴더의 입력 CSV 목록 (정답표는 제외) |
| `read_case(path)` | CSV를 `{role: status}`로 읽기 (BOM·공백·따옴표 처리) |
| `validate_case(case)` | 역할 6개, status 값, **멘델 법칙과의 모순** 검사 → 오류 메시지 목록 |
| `analyze_case(case)` | 검증 → 부모 분포 → 발병 확률 → 결과 한 행 |
| `write_summary(results, path)` | 요약 CSV 저장 |
| `run_folder(folder, out_path)` | 폴더 하나 처리, 문제 있는 파일은 건너뛰고 계속 |
| `main()` | `data/real`, `data/test`를 각각 처리 |

### `plot_results.py` — 시각화 (3개)
| 함수 | 하는 일 |
|---|---|
| `read_summary(path)` | 요약 CSV 읽기, 값 범위 검사 |
| `plot_risk_bars(results, out_path, title)` | 케이스별 가로 막대그래프. 범위는 빗금, 멘델 비율 0.25·0.5 기준선 |
| `main()` | 그래프 2장 생성 |

## 4. AI와 협업하며 내가 확인·결정한 것
- 명세의 오류를 바로잡음: carrier는 "Aa"(처음 요청에 "aa"로 잘못 적음), affected → "aa" 누락 보완
- unknown 처리 방식 결정: 값 하나로 억지로 정하지 않고 최소~최대 범위로 출력
- 가족 1개 = 입력 파일 1개로 결정
- `validate_case`에 멘델 모순 검사 추가 (예: 조부모가 normal × normal인데 부모가 carrier인 경우 오류)
- 단위 테스트를 대상 모듈마다 파일 하나씩, 3개로 나눔

## 5. 검증 결과
| 테스트 파일 | 대상 | 개수 |
|---|---|---|
| `test_mendel_utils.py` | 계산 함수 | 31 |
| `test_run_pipeline.py` | 실행 스크립트 (실제 CSV 포함) | 53 |
| `test_plot_results.py` | 시각화 | 14 |
| **합계** | | **98개 모두 통과** |

- 가상 케이스 8개가 손계산 정답표와 **8/8 일치**
- 추가로 입력 상태 조합 4,096가지 전체를 별도 계산과 비교하여, 가능한 2,601가지는 모두 일치하고 모순인 1,495가지는 모두 오류로 걸러짐을 확인함 (일회성 점검으로, 코드는 v2에서 `verify_all.py`로 정식 추가 예정)

## 6. 실행 방법
```bash
python run_pipeline.py      # results/summary_real.csv, summary_test.csv 생성
python plot_results.py      # results/risk_real.png, risk_test.png 생성
python -m unittest -v       # 전체 테스트
```

## 7. 결과 (논문 사례)
| 케이스 | 발병 확률 |
|---|---|
| case01 Shao 2020 1세대 부부 (보인자 × 보인자) | 0.25 |
| case02 Shao 2020 2세대 부부 (환자 × 미검사) | 0.0 ~ 0.5 |
| case03 Dasgupta 2025 부부 (보인자 × 보인자) | 0.25 |

![논문 사례 결과](../results/risk_real.png)
![테스트 케이스 결과](../results/risk_test.png)

## 8. 3차 발표 (1분 30초)
발표자료: [presentation_week3.pdf](presentation_week3.pdf)

## 9. 다음 주 계획
- v1의 한계를 보완해 주제를 확장한다 (→ [week04](../week04/README.md), [SPEC.md](../SPEC.md))
  - 유전 형태 5가지(상염색체 열성·우성, X-연관 열성·우성, Y-연관)로 확장
  - 전수 검사, 시뮬레이션, 공개 질환 목록으로 데이터 규모 확대
  - Streamlit 웹 계산기 제작
