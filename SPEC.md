# 실행 명세서 v2 — 가계도 기반 멘델 유전병 발병 확률 계산기

작성일: 2026-12-08 · 갱신: 2026-12-10 (구현 결과 반영) · 이전 버전(v1, 상염색체 열성 전용)은 `week03/` 기록과 커밋 `c5da8db` 참고

---

## 0. 한 줄 요약

**최대 3세대(조부모·부모) 가계도**와 **유전 형태**를 입력하면, 태어날 자녀의 발병 확률(0.0~1.0)을
**아들 / 딸 / 성별 미정**으로 나누어 계산하는 프로그램. CSV 일괄 처리와 Streamlit 웹 계산기 두 가지로 실행한다.

## 1. 목표와 가정

- 목표: 멘델의 분리 법칙과 우열의 원리, 반성 유전을 소프트웨어로 구현하고 대량 데이터로 검증한다.
- 가정
  - 멘델 유전 100% 작동: 돌연변이(신생 변이) 없음, **침투도 100%**, 표현형은 유전자형으로 완전히 결정된다.
  - 한 질환 = 한 유전자좌. 복합 이형접합은 "병원성 대립유전자 2개"로 단순화한다.
  - 근친혼 없음. 이미 태어난 형제·자녀 정보는 계산에 쓰지 않는다(향후 과제).
  - 아들과 딸이 태어날 확률은 각각 0.5.
- **실제 진단 근거로 사용할 수 없다.** 결과 화면과 출력 파일에 항상 표시한다.
- 범위 밖: 미토콘드리아 유전, 다인자 유전, 동형접합 치사(예: 연골무형성증 DD), 불완전 침투, 표현 촉진.

## 2. 유전 형태 5가지와 표기

| 코드 | 유전 형태 | 여성 유전자형 | 남성 유전자형 | 환자 조건 |
|---|---|---|---|---|
| `AR` | 상염색체 열성 | AA, Aa, aa | AA, Aa, aa | 병원성 2개 (aa) |
| `AD` | 상염색체 우성 | dd, Dd, DD | dd, Dd, DD | 병원성 1개 이상 (Dd, DD) |
| `XLR` | X-연관 열성 | XAXA, XAXa, XaXa | XAY, XaY | 여성 XaXa, 남성 XaY |
| `XLD` | X-연관 우성 | XdXd, XDXd, XDXD | XdY, XDY | 병원성 X 1개 이상 |
| `YL` | Y-연관 | XX | XY, XY* | 남성 XY* (여성은 항상 정상) |

- 대문자/소문자 규칙: 열성은 A가 정상·a가 병원성, 우성은 D가 병원성·d가 정상, Y-연관은 `*`가 병원성.
- **보인자**: 환자가 아니지만 병원성 대립유전자를 가진 사람. 열성 형태에서만 존재한다(AR의 Aa, XLR 여성의 XAXa).
- 침투도 100%이므로 정상인의 불확실성과 환자의 불확실성이 형태마다 다르다.
  - AR: **정상인**이 AA인지 Aa인지 모른다.
  - AD: 정상인은 dd로 확정, **환자**가 Dd인지 DD인지 모른다.
  - XLR·XLD 남성: 표현형만으로 유전자형이 확정된다(반접합).

### 코드 내부 표현 (모든 형태 공통)

유전자형 = 대립유전자 토큰 2개의 정렬된 튜플.

| 형태 | 토큰 | 예 |
|---|---|---|
| AR, AD | `N`(정상), `M`(병원성) | Aa → `("M","N")` |
| XLR, XLD | `XN`, `XM`, `Y` | XaY → `("XM","Y")` |
| YL | `X`, `YN`, `YM` | XY* → `("X","YM")` |

이렇게 하면 **생식세포 조합 함수 하나로 5가지 형태를 모두** 계산할 수 있다. 각 부모는 토큰 2개 중 하나를
확률 0.5로 물려주고(분리 법칙), 성염색체 형태에서는 아버지가 Y 계열 토큰을 주면 아들이 된다.

## 3. 입력 CSV (가족 1개 = 파일 1개)

### 열

| 열 | 값 | 설명 |
|---|---|---|
| `inheritance` | AR, AD, XLR, XLD, YL | 모든 행이 같은 값이어야 함 |
| `disease` | 자유 문자열 | 질환 이름(선택). 모든 행이 같은 값 |
| `role` | 아래 6개 | 각 1번씩 |
| `phenotype` | affected, unaffected, unknown | 표현형 |
| `genotype` | 빈칸 또는 2절의 표기 | **유전자 검사 결과가 있을 때만** 적는다 |
| `evidence` | tested, not_described, not_tested_in_text, synthetic | 근거(계산에 안 씀) |
| `source` | 자유 문자열 | 출처(계산에 안 씀) |

- role과 성별: `paternal_grandfather`(남), `paternal_grandmother`(여), `maternal_grandfather`(남),
  `maternal_grandmother`(여), `father`(남), `mother`(여). 성별은 role로 정해지므로 열이 따로 없다.
- v1의 status는 이렇게 바뀐다: normal → unaffected + AA, carrier → unaffected + Aa, affected → affected,
  unknown(부모) → unaffected + 빈칸, unknown(조부모) → unknown + 빈칸.
- 조부모 정보가 없으면 phenotype을 unknown으로 둔다. 2세대 가계도도 그대로 계산된다.

### 예시 (`data/real/case02_shao2020_gen2.csv`)

```csv
inheritance,disease,role,phenotype,genotype,evidence,source
AR,cystic fibrosis,paternal_grandfather,unaffected,Aa,tested,Shao2020 Fig2 I-1
AR,cystic fibrosis,paternal_grandmother,unaffected,Aa,tested,Shao2020 Fig2 I-2
AR,cystic fibrosis,maternal_grandfather,unknown,,not_described,Shao2020
AR,cystic fibrosis,maternal_grandmother,unknown,,not_described,Shao2020
AR,cystic fibrosis,father,affected,,tested,"Shao2020 proband, compound het (treated as aa)"
AR,cystic fibrosis,mother,unaffected,,not_tested_in_text,Shao2020 spouse
```

## 4. 계산 방법

1. **후보 유전자형 만들기**: 각 사람마다 (형태, 성별)의 모든 유전자형 중 표현형·검사 결과와 맞는 것만 남긴다.
   후보가 하나도 없으면 입력 모순(예: YL에서 여성 환자).
2. **조부모 경우의 수 나열**: 조부모 4명은 후보 중 하나로 "실제로 정해져 있지만 모르는 값"으로 보고,
   가능한 조합(최대 3×3×3×3 = 81가지)을 모두 나열한다.
3. **부모 분포 계산(조건부 확률)**: 조합마다 조부모 두 명을 교배해 부모 성별의 자녀 분포를 구하고,
   부모의 표현형·검사 결과와 맞지 않는 유전자형을 지운 뒤 합이 1이 되게 다시 나눈다.
   예: AR에서 조부모가 Aa×Aa이고 부모가 정상이면 AA 1/3, Aa 2/3.
   합이 0이면 그 조합은 불가능하므로 버린다.
4. **자녀 확률 계산**: 부모 분포의 모든 조합을 교배해 아들·딸 각각의 환자/보인자/정상 확률을 구한다.
   성별 미정 = (아들 + 딸) / 2.
5. **범위 정하기**: 가능한 조부모 조합마다 3~4단계의 결과가 나오므로, 그 최솟값과 최댓값을 출력한다.
   정보가 충분하면 두 값이 같다.
6. **모순 검사**: 가능한 조합이 하나도 없으면 "멘델 법칙과 모순"으로 오류를 낸다.
   (예: YL에서 아버지가 환자인데 친조부가 정상, XLD에서 아버지가 환자인데 친조모가 정상)

v1의 "unknown이면 AA와 Aa 두 극단으로 계산"은 3~5단계에 자연스럽게 포함된다(결과 동일).

## 5. 출력

### 요약 CSV (`results/summary_*.csv`, 입력 파일 1개당 1행)

`case_id, inheritance, disease, son_min, son_max, daughter_min, daughter_max, any_min, any_max,
carrier_min, carrier_max, n_scenarios, note`

- 확률은 0.0~1.0, 소수 4자리 반올림. 백분율 쓰지 않음.
- `carrier_*`: 성별 미정 자녀가 보인자일 확률. 우성·Y-연관은 빈칸.
- `n_scenarios`: 가능한 조부모 조합 수.
- `note`: "실제 진단 근거로 사용 불가" 고정 + 범위일 때 "정보 부족으로 범위로 계산".

### 웹 계산기 화면 (`app.py`, Streamlit)

1. 입력: 질환 검색(질환 목록에서 고르면 유전 형태 자동 선택) 또는 유전 형태 직접 선택
2. 가계도 = 입력 화면: 6명이 가계도 모양으로 놓인 카드. 카드마다 가계도 기호(□ 남성, ○ 여성 / 환자는 칠함,
   검사로 확인된 보인자는 가운데 점, 모름은 ?)와 입력 칸 2개(표현형, 유전자 검사 결과). 맨 아래 '자녀(◇, 앞으로 태어날 아이)'
   카드에 아들·딸 발병 확률
3. 핵심 결과 = 자녀 상태별 확률 표 하나: 칸 = 아들 / 딸, 줄 = 환자(발병 확률) / 보인자 / 정상.
   맨 윗줄 환자(발병 확률)를 큰 빨간 백분율(예: `11.1%`)로, 그 아래 정확한 값(분수, `1/9`)을 작게.
   범위면 `0% ~ 50%`와 함께 표 아래에 이유, 실제 예시(예: 어머니가 AA이면 0%, Aa(보인자)이면 50%),
   조부모 조합에 따라 가능한 값(예: 0%, 25%, 33.3%, 50%). 범위는 "둘 중 하나"가 아니라 그 사이 값도 가능함을 보여 줌.
   가계도의 자녀 카드에도 아들·딸 발병 확률을 보여 줌 (입력하는 동안 바로 확인). 결과 그림(PNG)의 가계도에는 적지 않음
   '성별 미정'(아들:딸 = 1:1 평균)은 아들·딸 값의 평균일 뿐이라 화면에서는 빼고 CSV에만 남김
4. 보인자가 없는 유전 형태(우성, Y-연관)는 보인자 줄을 뺌. 표 아래 설명: 보인자 줄이 있으면 보인자 뜻, 결과가 범위면 범위 뜻
5. 계산 과정 보기(펼치기): 가능한 조부모 조합 표(대소문자를 구분하는 유전자형 검색), 퍼넷 사각형 표
6. 내려받기: 결과 CSV, 결과 그림 PNG(가계도 + 분포 표 한 장)
7. 진단 불가 문구 상시 표시

## 6. 모듈과 함수 입출력 계약

### ① `genetics.py` — 계산 엔진 (v1 `mendel_utils.py` 대체)

| 함수 | 입력 | 반환 | 하는 일 |
|---|---|---|---|
| `all_genotypes(mode, sex)` | str, str("M"/"F") | list[tuple] | 그 형태·성별의 모든 유전자형 |
| `is_affected(mode, gt)` | str, tuple | bool | 환자 조건 판정 |
| `is_carrier(mode, gt)` | str, tuple | bool | 보인자 판정(열성만) |
| `parse_genotype(mode, sex, text)` | str, str, str | tuple | "XaY" → `("XM","Y")`. 잘못된 표기는 ValueError |
| `format_genotype(mode, gt)` | str, tuple | str | 위의 반대 |
| `candidates(mode, sex, phenotype, genotype_text)` | str×4 | list[tuple] | 1단계. 빈 리스트 = 모순 |
| `gametes(gt)` | tuple | dict[str, float] | 분리 법칙: 토큰별 0.5 |
| `cross(mode, father_gt, mother_gt)` | str, tuple, tuple | dict[(sex, tuple), float] | 자녀의 (성별, 유전자형) 확률. 합 1.0 |
| `parent_distribution(mode, sex, cands, gf_gt, gm_gt)` | str, str, list, tuple, tuple | dict[tuple, float] \| None | 3단계. 불가능하면 None |
| `child_outcome(mode, father_dist, mother_dist)` | str, dict, dict | dict | 4단계. 아들·딸의 affected/carrier/unaffected 확률 |
| `calc_risk(mode, people)` | str, dict[role, (phenotype, genotype_text)] | dict | 5~6단계. `son`, `daughter`, `any`, `carrier`(각 (min, max)), `n_scenarios`, `scenarios`(계산 과정용). 모순이면 ValueError |

### ② `run_pipeline.py` — CSV 일괄 처리

| 함수 | 입력 | 반환 |
|---|---|---|
| `find_input_files(folder)` | str | list[str] |
| `read_case(path)` | str | dict: `inheritance`, `disease`, `people`({role: (phenotype, genotype)}). 열 누락, role 중복, 행마다 다른 inheritance·disease는 ValueError |
| `validate_case(case)` | dict | list[str]: 형식 오류(잘못된 inheritance, 역할 누락·추가, 잘못된 phenotype, 형태·성별에 맞지 않는 genotype). 멘델 모순은 calc_risk가 판정 |
| `analyze_case(case)` | dict | dict: 요약 CSV 한 행(case_id 제외) |
| `write_summary(results, path)` | list[dict], str | None |
| `run_folder(folder, out_path)` / `main()` | | v1과 같음 |

### ③ `verify_all.py` — 전수 검사 (대량 데이터 ①)

- 형태마다 6명의 입력 조합을 **전부** 만든다(표현형 3가지 × 가능한 검사 결과).
- `calc_risk` 결과를 **따로 짠 단순 계산**(6명 + 자녀의 결합 확률을 직접 나열)과 비교한다.
- 출력: `results/verify_all.csv` (형태별 조합 수, 일치 수, 모순으로 거부된 수, 최대 오차)

### ④ `simulate.py` — 몬테카를로 시뮬레이션 (대량 데이터 ②)

| 함수 | 입력 | 반환 |
|---|---|---|
| `simulate_family(mode, gp_genotypes, people, rng)` | str, dict, dict, random.Random | (sex, tuple) \| None |
| `simulate_scenario(mode, gp_genotypes, people, n, seed)` | str, dict, dict, int, int | dict: 관측 아들·딸 발병 비율, 표본 수 |
| `run_simulations(scenarios, n, seed)` | list, int, int | list[dict]: 계산값, 관측값, 오차, 표준오차 |

- 조부모 유전자형을 정하고, 생식세포를 `random`으로 뽑아 부모를 만든다. 부모가 입력 표현형과 맞지 않으면 버리고(조건부 확률을 표본으로 구현) 자녀를 만든다.
- 조부모 조합 756개 × 가족 10,000개 → 관측 비율이 계산값의 ±4 표준오차 안에 있는지 확인(비교 1,512건이라 우연한 실패를 피하려고 4로 정함). 계산값이 0 또는 1이면 정확히 같아야 통과.
- 출력: `results/simulation.csv`, `results/simulation.png`(계산값 vs 관측값 산점도)

### ⑤ `prepare_diseases.py` — 질환 목록 (대량 데이터 ③)

- 입력: Orphadata 자연사 데이터(질환별 발병 연령·유전 형태, XML). 사용자가 orphadata.com에서 직접 내려받아 `data/raw/`에 둔다.
- 유전 형태가 멘델 유전 5가지 중 **정확히 하나**인 질환만 남긴다(다인자·미토콘드리아·복수 형태 제외).
- 출력: `data/diseases.csv` (`orphacode, name, inheritance, disorder_group, age_of_onset`) + `results/diseases_summary.csv`(제외 이유별·형태별 질환 수)
- 출처 표기: Orphanet/Orphadata, CC BY 4.0

### ⑥ `plot_results.py` — 그래프

- `plot_child_outcome(result)` → matplotlib Figure: 아들·딸의 환자/보인자/정상 누적 막대(웹 계산기용). 범위면 최소·최대 경우를 나란히
- `read_summary_v2(path)`, `plot_summary_by_mode(rows, out_path, title)` → 케이스별 아들·딸 발병 확률을 유전 형태별 칸으로 나눈 막대(범위는 빗금). 출력: `results/risk_real.png`, `results/risk_test.png`
- v1 형식 요약 CSV를 위한 `read_summary`, `plot_risk_bars`도 남겨 둠

### ⑦ `compare_observed.py` — 실제 자녀 결과와 비교

| 함수 | 입력 | 반환 |
|---|---|---|
| `read_observed(path)` | str | dict[case_id, list[자녀]] — `data/real/observed_children.csv` |
| `usable(child)` | dict | bool: 발단자가 아니고 상태를 아는 자녀만 True |
| `compare_family(case, children)` | dict, list | dict: 자녀 수, 실제 환자 수, 기대 환자 수(최소·최대)와 분산 |
| `consistent(...)` | | bool: 실제 환자 수가 '기대 범위 ± 표준편차 2배' 안인가 |
| `run()` | | (가족별 행, 유전 형태별 요약 행) |

- 이미 태어난 자녀는 계산 입력에 넣지 않고, 계산값과 비교하는 데만 쓴다.
- 발단자(proband)는 확인 편향(환자가 있어서 가계도가 보고됨) 때문에 비교에서 뺀다.
- 출력: `results/observed_by_family.csv`, `results/observed_summary.csv`, `results/observed_vs_expected.png`

### ⑧ `calculator.py` + `pedigree_view.py` + `result_image.py` + `app.py` — 웹 계산기 (5절 화면)

- `calculator.py`: 화면과 분리한 보조 함수 (Streamlit 없이 테스트 가능)
  - 입력: `genotype_options`, `build_people`
  - 설명: `dist_text`, `uncertain_parents`, `range_reason`, `scenario_rows`, `parent_pairs`, `punnett`, `short_range`, `korean_message`
  - 백분율·분포 표·검색: `percent`, `percent_range`, `fraction_text`, `outcome_table`, `has_carrier`, `is_range`, `range_example`, `possible_values`,
    `table_notes`, `filter_rows`(대소문자 구분)
  - 질환 목록: `disease_label`, `disease_options`, `disease_note`
  - 내려받기·예시: `result_csv`, `example_cases`, `load_example`
- `pedigree_view.py`: 가계도 기호(`symbol_img`, `child_img`), 세대 연결선(`connector_img`), 분포 표(`outcome_table_html`)를
  HTML 글자로 만든다 (Streamlit 없이 테스트 가능)
- `result_image.py`: 내려받는 결과 그림(PNG). `make_result_figure` → 가계도 + 분포 표, `result_png` → PNG 바이트
- `app.py`: 위 함수들을 Streamlit 화면에 배치. 실행: `python -m streamlit run app.py`

### 테스트 (unittest)

`test_genetics.py`, `test_run_pipeline.py`, `test_verify_all.py`, `test_simulate.py`, `test_compare_observed.py`,
`test_prepare_diseases.py`, `test_calculator.py`, `test_pedigree_view.py`, `test_result_image.py`, `test_plot_results.py`
— 모두 203개 통과 (2026-12-12)

## 7. 손계산 정답표 (단위 테스트 기준값)

표기: 아들 / 딸 / 성별 미정. 별도 계산으로 확인함(2026-12-08).

| ID | 형태 | 입력 요약 | 기대값 |
|---|---|---|---|
| AR04 | AR | 부모 모두 보인자(Aa 검사) | 1/4 / 1/4 / 1/4 |
| AR07 | AR | 조부모 4명 보인자, 부모 정상·미검사 | 1/9 / 1/9 / 1/9 |
| AR08 | AR | 부모 정상·미검사, 조부모 정보 없음 | 0~1/4 (모두) |
| AR-case02 | AR | 친조부모 보인자, 아버지 환자, 어머니 정상·미검사 | 0~1/2 (모두) |
| AD01 | AD | 아버지 환자(Dd), 어머니 정상 | 1/2 / 1/2 / 1/2 |
| AD02 | AD | 부모 모두 환자(Dd) | 3/4 (모두) |
| AD03 | AD | 친조부 환자·친조모 정상 → 아버지 환자(Dd로 추정), 어머니 정상 | 1/2 (모두) |
| AD04 | AD | 부모 모두 정상 (침투도 100% → 둘 다 dd) | 0 (모두) |
| AD05 | AD | 친조부모 모두 환자, 아버지 환자, 어머니 정상 | 2/3~1 (모두) |
| XLR01 | XLR | 어머니 보인자(XAXa), 아버지 정상 | 1/2 / 0 / 1/4 |
| XLR02 | XLR | 아버지 환자, 어머니 비보인자(XAXA) | 0 / 0 / 0 (딸은 모두 보인자) |
| XLR03 | XLR | 외조부 환자 → 어머니 필연적 보인자, 아버지 정상 | 1/2 / 0 / 1/4 |
| XLR04 | XLR | 외조모 보인자·외조부 정상, 부모 정상 | 1/4 / 0 / 1/8 |
| XLR05 | XLR | 아버지 환자, 어머니 보인자 | 1/2 / 1/2 / 1/2 |
| XLD01 | XLD | 아버지 환자, 어머니 정상 | 0 / 1 / 1/2 |
| XLD02 | XLD | 어머니 환자(XDXd), 아버지 정상 | 1/2 / 1/2 / 1/2 |
| XLD03 | XLD | 아버지 환자인데 친조모 정상 | **모순 → 오류** |
| YL01 | YL | 아버지 환자 | 1 / 0 / 1/2 |
| YL02 | YL | 아버지 정상 | 0 / 0 / 0 |
| YL03 | YL | 아버지 환자인데 친조부 정상 | **모순 → 오류** |
| YL04 | YL | 어머니 환자 | **모순 → 오류** |

v1의 test01~08은 새 형식으로 바꿔 AR 테스트로 계속 쓴다.

## 8. 데이터 구성 (구현 결과)

| 종류 | 실제 규모 | 역할 | 결과 |
|---|---|---|---|
| 논문 실제 가계도 | 논문 6편, 가족 34개 (유전 형태 5가지 모두) | 실제 가계도에 적용 | 34개 모두 멘델 모순 없이 계산됨 |
| 실제로 태어난 자녀 | 가족 30개의 자녀 63명 (발단자·상태 미상 제외) | 계산값과 실제 결과 비교 | 5가지 형태 모두 기대 범위 ± 2SD 안 |
| Orphanet 질환 목록 | 7,790개 중 멘델 유전 한 가지인 3,866개 | 계산기 질환 검색, 적용 범위 분석 | AR 2,169 · AD 1,382 · XLR 254 · XLD 60 · YL 1 |
| 전수 검사 입력 | 155,312가지 | 따로 짠 계산과 비교 | 불일치 0건 |
| 시뮬레이션 | 조부모 조합 756개 × 10,000가족 = 자녀 7,560,000명 | 무작위 유전과 비교 | 1,512건 모두 통과 |
| 손계산 가상 케이스 | 25개 (모순 3개 포함) | 단위 테스트 정답 | 정답표와 모두 일치 |

논문별 가족 수와 데이터 작성 원칙: `data/real/SOURCES.md`

## 9. 폴더 구조

```
vibe_coding/
├─ SPEC.md
├─ genetics.py, run_pipeline.py, verify_all.py, simulate.py, compare_observed.py,
│  prepare_diseases.py, plot_results.py, calculator.py, pedigree_view.py, result_image.py, app.py
├─ test_*.py       단위 테스트 (10개 파일)
├─ data/real/      논문 가계도 34개 + observed_children.csv + SOURCES.md
├─ data/test/      손계산 가상 케이스 + expected_results.csv
├─ data/raw/       Orphadata 원본(GitHub에는 올리지 않아도 됨)
├─ data/diseases.csv
└─ results/        요약 CSV, 검증 결과, 그래프
```

## 10. 진행 기록

| 날짜 | 작업 |
|---|---|
| 12/8 | 이 명세서 작성 |
| 12/9~12/10 | `genetics.py`, `run_pipeline.py` v2, 가상 케이스 25개, `verify_all.py`, `simulate.py`, 논문 가계도 추가, `compare_observed.py`, `app.py`, `prepare_diseases.py`, 그래프 정리 |
| 12/11 | 계산기 화면 다듬기: 가계도 모양 입력, 백분율, 분포 표, 결과 그림(PNG), 대소문자 구분 검색 |

계획에서 바뀐 점: '실제 자녀 결과와 비교'(⑦)를 새로 넣었다. 전수 검사와 시뮬레이션은 계산이 정확하다는 근거일 뿐 실제 데이터가 아니므로, 실제 가계도에서 예측이 맞는지 확인하는 단계가 필요했다. 웹 배포는 하지 않고 노트북에서 실행한다.

## 11. v1에서 바뀐 점

- 유전 형태 1가지(AR) → 5가지. 자녀 확률을 아들/딸/성별 미정으로 출력.
- status 열 하나 → phenotype(표현형) + genotype(검사 결과) 두 열. inheritance·disease 열 추가.
- unknown 처리를 "조부모 경우의 수 나열 + 조건부 확률"로 일반화. 조부모 중 한 명만 알려진 경우도 이제 추정에 반영.
- 멘델 모순 검사를 calc_risk로 옮김(형태마다 규칙을 따로 쓰지 않음).
- 실제 가계도 3개(CF) → 34개(5가지 형태), 실제 자녀 결과와의 비교 추가.
- 검증 데이터 확대: 전수 검사, 시뮬레이션, 질환 목록.
- 웹 계산기 추가.
