# 실제 가계도 데이터 출처 (data/real)

모든 데이터는 오픈액세스 증례 논문의 **가계도 그림과 본문**에서 직접 읽어 옮겼다.
논문에 없는 정보는 채우지 않고 `unknown`으로 두었다.

## 데이터 만드는 원칙

- **한 가족 = 한 부부 + 그 부모(조부모)**: 한 가계도에서 자녀가 그려진 부부마다 입력 CSV를 하나씩 만들었다.
  가계도 밖에서 결혼해 들어온 사람의 부모는 `unknown`(evidence = `not_in_pedigree`)이다.
- **표현형**: 그림에서 칠해진 기호 = `affected`, 빈 기호 = `unaffected`, `?` 표시나 사망으로 상태가 표시되지 않은 사람 = `unknown`
- **유전자형(genotype)**: 본문이나 그림에서 검사 결과가 확인된 사람만 적었다 (evidence = `tested`)
- **이미 태어난 자녀**: 계산 입력에 넣지 않고 `observed_children.csv`에 따로 적었다. 계산값과 비교하는 데만 쓴다.
- **발단자(proband)**: `is_proband = yes`로 표시하고 비교에서 뺀다 (확인 편향을 줄이기 위해)

## 논문 목록

| 유전 형태 | 질환 | 논문 | 사용한 그림 | 입력 가족 수 |
|---|---|---|---|---|
| AR | 낭포성 섬유증 | Shao H, et al. Identification of a Mutation in the Novel Compound Heterozygous CFTR in a Chinese Family with Cystic Fibrosis. *Can Respir J.* 2020. doi:10.1155/2020/6507583 (PMC7229557) | Fig 2 | 2 |
| AR | 낭포성 섬유증 | Dasgupta S, Datta D, Pal S, Ghosh K, Sett S. When 25% Feels Like 100%: Confronting Recurrent Cystic Fibrosis Risk Across Consecutive Pregnancies. *Cureus.* 2025. doi:10.7759/cureus.97373 | 본문 | 1 |
| AD | 마르팡 증후군 | Wang Y, Li X, Li R, Yang Y, Du J. Identification of Novel Causal FBN1 Mutations in Pedigrees of Marfan Syndrome. *Int J Genomics.* 2018. doi:10.1155/2018/1246516 (PMC5932419) | Fig 1a–c (가계 3개) | 19 |
| XLR | 혈우병 B | Lv X, Li T, Li H, Liu HY, Wang Z, Guo ZP. Genetic analysis of a hemophilia B family with a novel F9 gene mutation. *Medicine.* 2019. doi:10.1097/MD.0000000000015688 (PMC6571360) | Fig 1, Sanger 결과 | 2 |
| XLD | X-연관 저인산혈증 | Yamamoto A, Nakamura T, Ohata Y, Kubota T, Ozono K. Phenotypes of a family with XLH with a novel PHEX mutation. *Hum Genome Var.* 2020. doi:10.1038/s41439-020-0095-1 (PMC7109063) | Fig 1a | 2 |
| YL | Y-연관 난청 (TBL1Y) | Di Stazio M, et al. TBL1Y: a new gene involved in syndromic hearing loss. *Eur J Hum Genet.* 2018. doi:10.1038/s41431-018-0282-4 (PMC6460559) | Fig 1a (5세대) | 8 |

합계: 논문 6편, 입력 가족 34개, 비교에 쓴 실제 자녀 63명 (발단자·상태 미상 제외)

## 주의할 점

- 마르팡 증후군은 침투도가 높지만 표현형 차이가 크다. 그림의 칠해진 기호를 그대로 환자로 보았다.
- Di Stazio 가계도의 II-3, II-4, II-6(사망한 남성)은 그림에 환자로 표시되지 않았다. Y-연관 100% 침투도 가정과 맞지 않으므로 상태를 `unknown`으로 두었다. V-6은 변이를 가졌지만 17세라 아직 난청이 없다(`?`). 나이에 따라 늦게 나타나는 질환이라 침투도 100% 가정의 한계를 보여 준다.
- Yamamoto 가계도의 III-3(1세)은 유전자 검사를 하지 않았고 나이가 어려 아직 증상이 없을 수 있다.
- Lv 가계도의 III-2는 태아이며 산전 검사에서 정상(야생형)으로 확인되었다.
- 논문에 실린 가족은 환자가 있어서 선택된 가족이라(확인 편향) 발단자를 빼도 환자 비율이 실제보다 높게 나올 수 있다.
