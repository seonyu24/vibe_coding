# 가계도 기반 멘델 유전병 발병 확률 계산기

조부모와 부모의 상태를 담은 3세대 가계도 정보로, 태어날 자녀의 유전병 발병 확률(0.0~1.0)을 아들·딸로 나누어 계산하는 프로그램입니다.
프로그래밍기반데이터분석 수업의 바이브 코딩 프로젝트로, 멘델의 분리 법칙과 우열의 원리를 소프트웨어로 구현하고 검증하는 것을 목표로 합니다.

> ⚠️ **실제 진단 근거로 사용할 수 없습니다.** 멘델 유전 100%, 침투도 100%를 가정하며 새로운 돌연변이와 이미 태어난 자녀 정보는 반영하지 않습니다.

## 버전

| 버전 | 내용 | 상태 |
|---|---|---|
| v1 | 상염색체 열성(낭포성 섬유증) 전용, CSV 입력 → 요약 CSV + 그래프 | 완료 → [week03](week03/README.md) |
| v2 | 유전 형태 5가지(상염색체 열성·우성, X-연관 열성·우성, Y-연관), 실제 가계도 34개, 대량 검증, 웹 계산기 | 완료 → [SPEC.md](SPEC.md) |

## 결과 요약

| 확인한 것 | 데이터 | 결과 |
|---|---|---|
| 실제 가계도에 적용 | 논문 6편의 가족 34개 (5가지 형태 모두) | 모두 멘델 모순 없이 계산 |
| 실제로 태어난 자녀와 비교 | 자녀 63명 (발단자·상태 미상 제외) | 5가지 형태 모두 실제 환자 수가 기대 범위 ± 2SD 안 |
| 모든 입력 조합 전수 검사 | 155,312가지 | 따로 짠 계산과 불일치 0건 |
| 몬테카를로 시뮬레이션 | 자녀 7,560,000명 (조부모 조합 756개) | 1,512건 모두 계산값과 일치 (±4 표준오차) |
| 공개 질환 목록 분석 | Orphanet 7,790개 질환 | 멘델 유전 한 가지인 질환 3,866개 (AR 2,169 · AD 1,382 · XLR 254 · XLD 60 · YL 1) |
| 단위 테스트 | 손계산 가상 케이스 25개 포함 | 203개 통과 |

## 실행 방법

```bash
pip install -r requirements.txt

python -m streamlit run app.py   # 웹 계산기 (브라우저에서 localhost:8501, 결과 CSV·그림 내려받기)

python run_pipeline.py           # data/real, data/test → results/summary_*.csv
python plot_results.py           # results/risk_*.png
python compare_observed.py       # 실제 자녀 결과와 비교 → results/observed_*
python verify_all.py             # 전수 검사 → results/verify_all.csv (약 1분)
python simulate.py               # 시뮬레이션 → results/simulation.*
python prepare_diseases.py       # data/raw/en_product9_ages.xml → data/diseases.csv
python -m unittest -v            # 전체 테스트
```

`prepare_diseases.py`의 입력 파일은 [Orphadata](https://www.orphadata.com/)에서 내려받아 `data/raw/`에 둡니다(GitHub에는 올리지 않음).

## 폴더 구조

```
├─ SPEC.md               실행 명세서 (v2)
├─ genetics.py           계산 엔진 (유전 형태 5가지)
├─ run_pipeline.py       CSV 일괄 처리
├─ compare_observed.py   실제 자녀 결과와 비교
├─ verify_all.py         입력 조합 전수 검사
├─ simulate.py           몬테카를로 시뮬레이션
├─ prepare_diseases.py   Orphanet 질환 목록 정리
├─ plot_results.py       그래프
├─ calculator.py         웹 계산기 보조 함수 (백분율, 분포 표, 검색 등)
├─ pedigree_view.py      웹 계산기의 가계도 기호·분포 표
├─ result_image.py       내려받는 결과 그림(PNG)
├─ app.py                웹 계산기 (Streamlit)
├─ test_*.py             단위 테스트
├─ data/real/            논문 실제 가계도 + 실제 자녀 결과 + 출처(SOURCES.md)
├─ data/test/            손계산 가상 케이스 + 정답표
├─ data/diseases.csv     Orphanet 질환 목록 (정리본)
├─ results/              출력 결과 (CSV, 그래프)
└─ week01~04/            주차별 진행 기록
```

## 주차별 기록

| 주차 | 내용 |
|---|---|
| [Week 01](week01/README.md) | 주제 선정, 초기 파이프라인 구상 |
| [Week 02](week02/README.md) | 대상 질환(낭포성 섬유증)과 논문 선정, 입력 CSV 설계 |
| [Week 03](week03/README.md) | v1 구현, 단위 테스트 98개 |
| [Week 04](week04/README.md) | 유전 형태 5가지, 실제 가계도 34개, 대량 검증, 웹 계산기 (v2) |

## 데이터 출처

실제 가계도 (자세한 내용: [data/real/SOURCES.md](data/real/SOURCES.md))

- Shao H, et al. Identification of a Mutation in the Novel Compound Heterozygous CFTR in a Chinese Family with Cystic Fibrosis. *Can Respir J.* 2020. https://doi.org/10.1155/2020/6507583
- Dasgupta S, Datta D, Pal S, Ghosh K, Sett S. When 25% Feels Like 100%: Confronting Recurrent Cystic Fibrosis Risk Across Consecutive Pregnancies. *Cureus.* 2025. https://doi.org/10.7759/cureus.97373
- Wang Y, Li X, Li R, Yang Y, Du J. Identification of Novel Causal FBN1 Mutations in Pedigrees of Marfan Syndrome. *Int J Genomics.* 2018. https://doi.org/10.1155/2018/1246516
- Lv X, Li T, Li H, Liu HY, Wang Z, Guo ZP. Genetic analysis of a hemophilia B family with a novel F9 gene mutation. *Medicine.* 2019. https://doi.org/10.1097/MD.0000000000015688
- Yamamoto A, Nakamura T, Ohata Y, Kubota T, Ozono K. Phenotypes of a family with XLH with a novel PHEX mutation. *Hum Genome Var.* 2020. https://doi.org/10.1038/s41439-020-0095-1
- Di Stazio M, et al. TBL1Y: a new gene involved in syndromic hearing loss. *Eur J Hum Genet.* 2018. https://doi.org/10.1038/s41431-018-0282-4

질환 목록

- Orphanet. Orphadata: Rare diseases with their associated natural history (en_product9_ages). https://www.orphadata.com/ — CC BY 4.0

참고

- OMIM #219700 Cystic Fibrosis: https://omim.org/entry/219700
