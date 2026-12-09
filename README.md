# 가계도 기반 멘델 유전병 발병 확률 계산기

조부모와 부모의 상태를 담은 가계도 정보로, 태어날 자녀의 유전병 발병 확률(0.0~1.0)을 계산하는 프로그램입니다.
프로그래밍기반데이터분석 수업의 바이브 코딩 프로젝트로, 멘델의 분리 법칙과 우열의 원리를 소프트웨어로 구현하고 검증하는 것을 목표로 합니다.

> ⚠️ **실제 진단 근거로 사용할 수 없습니다.** 멘델 유전 100%, 침투도 100%를 가정하며 돌연변이와 이미 태어난 자녀 정보는 반영하지 않습니다.

## 버전

| 버전 | 내용 | 상태 |
|---|---|---|
| v1 (`week03-v1` 태그) | 상염색체 열성(낭포성 섬유증) 전용, CSV 입력 → 요약 CSV + 그래프 | 완료 (테스트 98개 통과) |
| v2 | 유전 형태 5가지(상염색체 열성·우성, X-연관 열성·우성, Y-연관), 웹 계산기, 대량 검증 | 진행 중 → [SPEC.md](SPEC.md) |

## 실행 방법 (v1)

```bash
pip install -r requirements.txt
python run_pipeline.py      # data/real, data/test → results/summary_*.csv
python plot_results.py      # results/risk_*.png
python -m unittest -v       # 전체 테스트
```

## 폴더 구조

```
├─ SPEC.md            실행 명세서 (v2)
├─ genetics.py       계산 엔진 (유전 형태 5가지)
├─ run_pipeline.py    CSV 일괄 처리
├─ plot_results.py    그래프
├─ test_*.py          단위 테스트
├─ data/real/         논문 실제 사례
├─ data/test/         손계산 가상 케이스 + 정답표
├─ results/           출력 결과
└─ week01~04/         주차별 진행 기록
```

## 주차별 기록

| 주차 | 내용 |
|---|---|
| [Week 01](week01/README.md) | 주제 선정, 초기 파이프라인 구상 |
| [Week 02](week02/README.md) | 대상 질환(낭포성 섬유증)과 논문 선정, 입력 CSV 설계 |
| [Week 03](week03/README.md) | v1 구현, 단위 테스트 98개 |
| [Week 04](week04/README.md) | 유전 형태 5가지와 웹 계산기로 확장 (v2) |

## 데이터 출처

- Shao H, et al. Identification of a Mutation in the Novel Compound Heterozygous CFTR in a Chinese Family with Cystic Fibrosis. *Can Respir J.* 2020. https://doi.org/10.1155/2020/6507583
- Dasgupta S, Datta D, Pal S, Ghosh K, Sett S. When 25% Feels Like 100%: Confronting Recurrent Cystic Fibrosis Risk Across Consecutive Pregnancies. *Cureus.* 2025. https://doi.org/10.7759/cureus.97373
- OMIM #219700 Cystic Fibrosis: https://omim.org/entry/219700
