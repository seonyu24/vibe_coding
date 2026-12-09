"""mendel_utils.py - 멘델 유전 계산 도구 함수 모음

약속:
  A = 정상 대립유전자, a = 낭포성 섬유증(열성) 대립유전자
  유전자형은 문자열 "AA", "Aa", "aa" 로 표현한다.
"""

# 상태(status) -> 유전자형 변환표
# unknown 은 유전자형을 알 수 없으므로 None 으로 둔다.
STATUS_TO_GENOTYPE = {
    "normal": "AA",
    "carrier": "Aa",
    "affected": "aa",
    "unknown": None,
}


def status_to_genotype(status: str):
    """상태 문자열을 유전자형으로 바꾼다.

    Args:
        status (str): "normal", "carrier", "affected", "unknown" 중 하나.
                      (앞뒤 공백과 대소문자는 무시한다)

    Returns:
        str | None: "AA", "Aa", "aa". status가 "unknown"이면 None.

    Raises:
        ValueError: 위 4가지가 아닌 값이 들어온 경우.
    """
    if not isinstance(status, str):
        raise ValueError(f"status는 문자열이어야 합니다: {status!r}")

    key = status.strip().lower()
    if key not in STATUS_TO_GENOTYPE:
        raise ValueError(f"알 수 없는 status 값입니다: {status!r}")
    return STATUS_TO_GENOTYPE[key]


VALID_GENOTYPES = ("AA", "Aa", "aa")


def _gamete_probs(genotype: str) -> dict:
    """유전자형 하나가 만드는 생식세포(배우자)의 확률 (분리 법칙).

    "AA" -> {"A": 1.0, "a": 0.0}
    "Aa" -> {"A": 0.5, "a": 0.5}
    "aa" -> {"A": 0.0, "a": 1.0}
    """
    return {
        "A": genotype.count("A") / 2,
        "a": genotype.count("a") / 2,
    }


def child_genotype_probs(father_gt: str, mother_gt: str) -> dict:
    """아버지와 어머니의 유전자형으로 자녀의 유전자형 확률을 구한다.

    아버지 생식세포 x 어머니 생식세포의 모든 조합(퍼넷 사각형)을 만들어
    같은 유전자형끼리 확률을 더한다.

    Args:
        father_gt (str): 아버지 유전자형. "AA", "Aa", "aa" 중 하나.
        mother_gt (str): 어머니 유전자형. "AA", "Aa", "aa" 중 하나.

    Returns:
        dict[str, float]: {"AA": 확률, "Aa": 확률, "aa": 확률}. 합은 1.0.

    Raises:
        ValueError: 유전자형이 "AA", "Aa", "aa"가 아닌 경우 (None 포함).
    """
    for gt in (father_gt, mother_gt):
        if gt not in VALID_GENOTYPES:
            raise ValueError(f"유전자형은 AA, Aa, aa 중 하나여야 합니다: {gt!r}")

    father_gametes = _gamete_probs(father_gt)
    mother_gametes = _gamete_probs(mother_gt)

    result = {"AA": 0.0, "Aa": 0.0, "aa": 0.0}
    for f_allele, f_prob in father_gametes.items():
        for m_allele, m_prob in mother_gametes.items():
            # 대문자 A가 소문자 a보다 앞에 오도록 정렬 -> "Aa" (aA 방지)
            child = "".join(sorted(f_allele + m_allele))
            result[child] += f_prob * m_prob
    return result


def parent_genotype_dist(status: str, gf_status: str, gm_status: str):
    """부모 한 명의 유전자형 확률분포를 구한다.

    규칙
      1) status가 알려져 있으면(normal/carrier/affected) 그 값으로 확정한다.
         조부모 정보는 쓰지 않는다.
      2) status가 unknown이고 조부모 둘 다 알려져 있으면,
         조부모의 자녀 확률(child_genotype_probs)을 구한 뒤
         "이 부모는 환자가 아니다(표현형 정상)"는 조건에 따라 aa를 제외하고
         나머지 확률의 합이 1이 되도록 다시 나눈다(정규화).
      3) status가 unknown이고 조부모 중 한 명이라도 unknown이면 None.

    Args:
        status (str): 부모의 상태 (normal / carrier / affected / unknown)
        gf_status (str): 그 부모의 아버지(조부)의 상태
        gm_status (str): 그 부모의 어머니(조모)의 상태

    Returns:
        dict[str, float] | None:
            {"AA": 확률, "Aa": 확률, "aa": 확률} (합 1.0),
            정보가 부족하면 None.

    Raises:
        ValueError: 상태 값이 올바르지 않거나, 부모가 환자가 아닌데
            조부모가 모두 환자라서 계산할 수 없는 경우(자료가 서로 모순).
    """
    # 세 값 모두 먼저 변환 -> 잘못된 값이면 여기서 ValueError
    genotype = status_to_genotype(status)
    gf_gt = status_to_genotype(gf_status)
    gm_gt = status_to_genotype(gm_status)

    # 규칙 1: 부모 상태가 알려져 있으면 확정
    if genotype is not None:
        dist = {"AA": 0.0, "Aa": 0.0, "aa": 0.0}
        dist[genotype] = 1.0
        return dist

    # 규칙 3: 조부모 정보가 부족하면 계산하지 않는다
    if gf_gt is None or gm_gt is None:
        return None

    # 규칙 2: 조부모 -> 부모 확률에서 aa를 제외하고 다시 나눈다
    probs = child_genotype_probs(gf_gt, gm_gt)
    not_affected = probs["AA"] + probs["Aa"]
    if not_affected == 0:
        raise ValueError("조부모가 모두 환자이면 자녀는 항상 환자입니다. "
                         "부모를 unknown(표현형 정상)으로 둘 수 없습니다.")
    return {
        "AA": probs["AA"] / not_affected,
        "Aa": probs["Aa"] / not_affected,
        "aa": 0.0,
    }


# 정보가 없는(None) 부모가 가질 수 있는 두 극단.
# unknown = "표현형이 정상"이므로 가능한 유전자형은 AA 또는 Aa 뿐이다.
_UNKNOWN_EXTREMES = (
    {"AA": 1.0, "Aa": 0.0, "aa": 0.0},
    {"AA": 0.0, "Aa": 1.0, "aa": 0.0},
)


def _check_dist(dist: dict) -> None:
    """분포가 {"AA","Aa","aa"} 키를 가지고 합이 1.0인지 검사한다."""
    if not isinstance(dist, dict) or set(dist) != set(VALID_GENOTYPES):
        raise ValueError(f"분포는 AA, Aa, aa 키를 가진 dict여야 합니다: {dist!r}")
    if abs(sum(dist.values()) - 1.0) > 1e-9:
        raise ValueError(f"확률의 합이 1.0이 아닙니다: {dist!r}")


def _aa_prob(father_dist: dict, mother_dist: dict) -> float:
    """두 부모의 유전자형 분포가 확정되었을 때 자녀가 aa일 확률(가중 평균)."""
    total = 0.0
    for f_gt, f_p in father_dist.items():
        for m_gt, m_p in mother_dist.items():
            if f_p == 0 or m_p == 0:
                continue
            total += f_p * m_p * child_genotype_probs(f_gt, m_gt)["aa"]
    return total


def calc_risk(father_dist, mother_dist):
    """자녀의 발병(aa) 확률의 최솟값과 최댓값을 구한다.

    - 분포가 있으면: 부모 유전자형 조합마다 (아버지 확률 x 어머니 확률 x
      그 조합에서 자녀가 aa일 확률)을 모두 더한다.
    - 분포가 None(정보 없음)이면: 그 부모가 AA 또는 Aa일 수 있으므로
      두 경우를 모두 계산해 가장 작은 값과 큰 값을 (min, max)로 돌려준다.
      두 부모 모두 확정(또는 추정 완료)이면 min == max.

    Args:
        father_dist (dict[str, float] | None): 아버지 유전자형 분포 또는 None
        mother_dist (dict[str, float] | None): 어머니 유전자형 분포 또는 None

    Returns:
        tuple[float, float]: (risk_min, risk_max), 각각 0.0 ~ 1.0

    Raises:
        ValueError: 분포 형식이 올바르지 않은 경우
    """
    # None이면 가능한 극단 두 가지로 바꿔서 모두 시도한다
    father_options = _UNKNOWN_EXTREMES if father_dist is None else (father_dist,)
    mother_options = _UNKNOWN_EXTREMES if mother_dist is None else (mother_dist,)

    for dist in father_options + mother_options:
        _check_dist(dist)

    risks = [_aa_prob(f, m) for f in father_options for m in mother_options]
    return (min(risks), max(risks))
