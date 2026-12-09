# Week 02 기록 (2026-11-26)

## 1. 1주차 피드백 반영 및 대상 질환 선정
- **대상 질환**: 낭포성 섬유증 (Cystic Fibrosis, OMIM #219700)
- **선정 이유**: 1주차 피드백을 반영해 실제 인간에서 멘델의 **상염색체 열성 유전** 패턴을 따르는 대표 임상 질환으로 선정함

## 2. 참고 문헌 및 데이터 출처
- **출처 유형**: 오픈 엑세스 임상 사례 논문 (조부모-부모-자녀 3세대 가계도 포함)
- **OMIM 링크**: https://omim.org/entry/219700
- 논문 PDF는 저장소에 올리지 않고 서지 정보와 DOI만 기록함

### 논문 1 (주 사례)
- **논문 제목**: Identification of a Mutation in the Novel Compound Heterozygous CFTR in a Chinese Family with Cystic Fibrosis
- **저자/출판연도/저널**: Shao H, Hua J, Wu Q, et al. / 2020 / Canadian Respiratory Journal
- **DOI/URL**: https://doi.org/10.1155/2020/6507583
- **사용한 정보**: 1세대 부모가 모두 건강한 보인자(c.400A>G, c.3484C>T), 2세대 남매가 복합 이형접합 환자, 3세대 쌍둥이가 c.400A>G 보인자 (Figure 2와 본문)

### 논문 2 (보완 사례)
- **논문 제목**: When 25% Feels Like 100%: Confronting Recurrent Cystic Fibrosis Risk Across Consecutive Pregnancies
- **저자/출판연도/저널**: Sujoy Dasgupta, Dipanjana Datta, Soumyajit Pal, Kusagradhi Ghosh, Shyamal Sett / 2025 / Cureus
- **DOI/URL**: https://doi.org/10.7759/cureus.97373
- **사용한 정보**: 부모가 모두 검사로 확인된 보인자(F508del, exon 4–11 결실), 연속된 임신에서 환자가 반복됨. 조부모 유전자형은 본문에 없음

## 3. 입력 CSV 파일 설계
- **파일 경로**:
  - `data/real/case01_shao2020_gen1.csv` — Shao 논문 1세대 부부 (보인자 × 보인자)
  - `data/real/case02_shao2020_gen2.csv` — Shao 논문 2세대 부부 (환자 아버지 × 미검사 어머니), 친조부모 = case01의 부부
  - `data/real/case03_dasgupta2025.csv` — Dasgupta 논문 부부 (보인자 × 보인자)
- **구성 방식**: 확보한 3세대 가계도 데이터를 바탕으로 친조부모, 외조부모, 부모의 상태를 각각 정상(`normal`), 보인자(`carrier`), 환자(`affected`), 미확인(`unknown`)으로 기록한 가계별 입력 CSV 설계
- **가족 1개 = 파일 1개**: 처음에는 한 파일에 여러 가족을 행으로 넣었으나, "작은 입력 CSV 하나가 한 가족의 확률을 낸다"는 처음 구상에 맞추어 파일을 나눔
- **열 구성**: `role, status, evidence, source`
  - `role`: paternal_grandfather, paternal_grandmother, maternal_grandfather, maternal_grandmother, father, mother
  - `status`: normal(AA), carrier(Aa), affected(aa), unknown(표현형은 정상이나 유전자형 미확인)
  - `evidence`: tested(논문에 검사 결과 있음), not_described(논문에 언급 없음), not_tested_in_text(검사 대상 목록에 없음)
- **열 구성 예시** (`case02_shao2020_gen2.csv`):

```csv
role,status,evidence,source
paternal_grandfather,carrier,tested,Shao2020 Fig2 (generation I)
paternal_grandmother,carrier,tested,Shao2020 Fig2 (generation I)
maternal_grandfather,unknown,not_described,Shao2020
maternal_grandmother,unknown,not_described,Shao2020
father,affected,tested,"Shao2020 proband, compound het (treated as aa)"
mother,unknown,not_tested_in_text,Shao2020 spouse
```

## 4. 데이터 작성 원칙
- **논문에 있는 내용만 기록**: 검사하지 않았거나 언급되지 않은 사람은 임의로 채우지 않고 `unknown`으로 둠
- **복합 이형접합 단순화**: 두 논문의 환자는 서로 다른 변이 2개를 가진 복합 이형접합이지만, 단일 유전자좌의 `aa`로 단순화함
- **그림과 본문이 어긋나는 부분은 본문을 따름**: Shao 논문 Figure 2의 일부 기호가 본문 설명과 맞지 않아 본문 기준으로 작성함
- **정답이 섞이지 않게 함**: 이미 태어난 자녀의 상태(관측값)는 입력에서 빼고 비교용 참고값으로만 사용함

## 5. 손계산 기준값 (코드 작성 전)
| 케이스 | 부모 조합 | 손계산 발병 확률 |
|---|---|---|
| case01 | 보인자 × 보인자 | 0.25 |
| case02 | 환자 × 미검사(정상 표현형) | 0.0 ~ 0.5 (범위) |
| case03 | 보인자 × 보인자 | 0.25 |

- 미검사 부모는 AA일 수도 Aa일 수도 있으므로 한 값이 아닌 범위로 계산함

## 6. 실행 명세서 (v1) 요약
| 모듈 | 역할 |
|---|---|
| `mendel_utils.py` | 계산 도구 함수 (상태 → 유전자형, 퍼넷 사각형, 조부모로 부모 추정, 발병 확률) |
| `run_pipeline.py` | 입력 CSV 읽기 → 검증 → 계산 → 요약 CSV 저장 |
| `plot_results.py` | 요약 CSV를 막대그래프로 시각화 |
| `test_*.py` | 손계산 값과 비교하는 단위 테스트 |

- 출력 요약 CSV 열: `case_id, risk_min, risk_max, note`
- 확률은 0.0~1.0 (백분율 사용 안 함), note에 "실제 진단 근거로 사용 불가" 고정

## 7. 2차 발표 (1분 30초) 요약
- 대상 질환과 논문 사례 소개, 가계별 입력 CSV 설계
- 계산 함수를 역할별로 나눈 구조 설명
- 확보한 실제 가계도 데이터가 적어, 여러 유전형 조합을 검증할 테스트용 파일을 따로 만들 계획임을 언급

## 8. 다음 주 계획
- 멘델 조합 전체를 다루는 가상 테스트 CSV와 손계산 정답표 작성
- `mendel_utils.py` 함수를 하나씩 구현하고 즉시 단위 테스트로 검증
