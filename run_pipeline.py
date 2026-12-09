"""run_pipeline.py - 입력 CSV를 읽어 발병 확률 요약 CSV를 만드는 실행 스크립트

흐름: 파일 찾기 -> 파일 읽기 -> 검증 -> 분석 -> 요약 CSV 저장

실행:
    python run_pipeline.py                      # data/real, data/test 둘 다 처리
    python run_pipeline.py <입력폴더> <출력CSV>  # 폴더 하나만 처리
"""

import csv
import glob
import os
import sys

from mendel_utils import (
    calc_risk,
    child_genotype_probs,
    parent_genotype_dist,
    status_to_genotype,
)

# 입력 가계도 파일이 아닌 CSV (정답표). 폴더 안에 있어도 건너뛴다.
EXCLUDED_FILES = {"expected_results.csv"}

# 입력 CSV가 반드시 가져야 하는 열
REQUIRED_COLUMNS = ("role", "status")

# 한 가족 파일에 반드시 있어야 하는 6개 역할 (조부모 4명 + 부모 2명)
REQUIRED_ROLES = (
    "paternal_grandfather",
    "paternal_grandmother",
    "maternal_grandfather",
    "maternal_grandmother",
    "father",
    "mother",
)

# 요약 CSV의 note 열에 항상 들어가는 문구
NOTE_DISCLAIMER = "실제 진단 근거로 사용 불가(멘델 유전 100% 가정, 돌연변이·침투도 미고려)"
NOTE_RANGE = "정보 부족으로 범위로 계산"

# 요약 CSV의 열 이름(순서 고정)
SUMMARY_COLUMNS = ("case_id", "risk_min", "risk_max", "note")

# 기본 입력/출력 위치 (이 파일이 있는 폴더 기준이라 어디서 실행해도 같다)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_JOBS = (
    (os.path.join(BASE_DIR, "data", "real"), os.path.join(BASE_DIR, "results", "summary_real.csv")),
    (os.path.join(BASE_DIR, "data", "test"), os.path.join(BASE_DIR, "results", "summary_test.csv")),
)


def find_input_files(folder: str) -> list:
    """폴더 안의 입력 CSV 파일 경로를 이름순으로 돌려준다.

    Args:
        folder (str): CSV 파일이 들어 있는 폴더 경로

    Returns:
        list[str]: 파일 경로 목록 (이름순). 파일이 없으면 빈 리스트.

    Raises:
        FileNotFoundError: folder가 존재하지 않는 경우
    """
    if not os.path.isdir(folder):
        raise FileNotFoundError(f"폴더를 찾을 수 없습니다: {folder}")

    paths = glob.glob(os.path.join(folder, "*.csv"))
    paths = [p for p in paths if os.path.basename(p) not in EXCLUDED_FILES]
    return sorted(paths)


def read_case(path: str) -> dict:
    """가계도 CSV 한 파일을 읽어 {역할: 상태} 딕셔너리로 돌려준다.

    예) {"father": "carrier", "mother": "carrier", ...}

    여기서는 '읽기'만 한다. 역할 6개가 모두 있는지, status 값이 올바른지는
    다음 단계인 validate_case에서 검사한다.

    Args:
        path (str): 입력 CSV 파일 경로

    Returns:
        dict[str, str]: role -> status (앞뒤 공백 제거)

    Raises:
        FileNotFoundError: 파일이 없는 경우
        ValueError: role/status 열이 없거나, 같은 role이 두 번 나온 경우
    """
    case = {}
    # utf-8-sig: 엑셀에서 저장한 CSV 앞의 BOM 문자를 자동으로 제거한다
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        columns = reader.fieldnames or []
        missing = [c for c in REQUIRED_COLUMNS if c not in columns]
        if missing:
            raise ValueError(f"{os.path.basename(path)}: 필요한 열이 없습니다: {missing}")

        for row in reader:
            role = (row["role"] or "").strip()
            status = (row["status"] or "").strip()
            if role == "":
                continue  # 빈 줄은 건너뛴다
            if role in case:
                raise ValueError(f"{os.path.basename(path)}: role이 중복되었습니다: {role}")
            case[role] = status
    return case


def validate_case(case: dict) -> list:
    """한 가족의 {역할: 상태}가 계산 가능한 형태인지 검사한다.

    검사 항목
      1) 역할 6개가 모두 있는가, 모르는 역할이 섞이지 않았는가
      2) 각 status가 normal / carrier / affected / unknown 중 하나인가
      3) 멘델 법칙(돌연변이 없음)과 모순되지 않는가
         - 조부모 둘의 유전자형이 알려져 있는데, 그 자녀로 나올 수 없는 유전자형을
           부모에게 적은 경우 (예: 조부모 AA x AA 인데 부모가 carrier)
         - 부모가 unknown(정상 표현형)인데 조부모가 모두 affected인 경우

    Args:
        case (dict[str, str]): read_case가 돌려준 {role: status}

    Returns:
        list[str]: 오류 메시지 목록. 문제가 없으면 빈 리스트.
    """
    errors = []

    # 1) 역할 확인
    for role in REQUIRED_ROLES:
        if role not in case:
            errors.append(f"역할이 없습니다: {role}")
    for role in case:
        if role not in REQUIRED_ROLES:
            errors.append(f"알 수 없는 역할입니다: {role}")

    # 2) status 값 확인 (status_to_genotype이 ValueError를 내는 값이 잘못된 값)
    for role in REQUIRED_ROLES:
        if role in case:
            try:
                status_to_genotype(case[role])
            except ValueError:
                errors.append(f"{role}의 status가 올바르지 않습니다: {case[role]!r}")

    # 앞 단계에서 문제가 있으면 모순 검사는 하지 않는다 (메시지가 뒤섞이는 것을 방지)
    if errors:
        return errors

    # 3) 멘델 법칙과의 모순 검사 (아버지 쪽, 어머니 쪽 각각)
    for parent, gf, gm in (
        ("father", "paternal_grandfather", "paternal_grandmother"),
        ("mother", "maternal_grandfather", "maternal_grandmother"),
    ):
        parent_gt = status_to_genotype(case[parent])
        gf_gt = status_to_genotype(case[gf])
        gm_gt = status_to_genotype(case[gm])
        if gf_gt is None or gm_gt is None:
            continue  # 조부모 정보가 부족하면 모순을 판단할 수 없다

        if parent_gt is None:
            # unknown 부모는 환자가 아니다 -> 조부모가 모두 aa면 불가능
            try:
                parent_genotype_dist(case[parent], case[gf], case[gm])
            except ValueError:
                errors.append(f"{parent}: 조부모가 모두 affected인데 {parent}가 환자가 아닙니다")
        elif child_genotype_probs(gf_gt, gm_gt)[parent_gt] == 0:
            errors.append(
                f"{parent}({case[parent]})는 조부모({case[gf]} x {case[gm]})의 "
                "자녀로 나올 수 없습니다 (멘델 법칙과 모순)"
            )
    return errors


def analyze_case(case: dict) -> dict:
    """한 가족의 발병 확률(최소, 최대)을 계산해 결과 한 줄로 돌려준다.

    흐름: 부모 분포 계산(아버지, 어머니) -> calc_risk -> 결과 딕셔너리
    case_id는 파일 이름에서 얻으므로 이 함수가 아니라 main이 붙인다.

    Args:
        case (dict[str, str]): read_case가 돌려준 {role: status}

    Returns:
        dict[str, str | float]:
            "risk_min" (float, 0.0~1.0, 소수 4자리), "risk_max" (float), "note" (str)

    Raises:
        ValueError: validate_case에서 오류가 나오는 입력인 경우
    """
    errors = validate_case(case)
    if errors:
        raise ValueError("; ".join(errors))

    father_dist = parent_genotype_dist(
        case["father"], case["paternal_grandfather"], case["paternal_grandmother"]
    )
    mother_dist = parent_genotype_dist(
        case["mother"], case["maternal_grandfather"], case["maternal_grandmother"]
    )
    risk_min, risk_max = calc_risk(father_dist, mother_dist)

    note = NOTE_DISCLAIMER
    if abs(risk_max - risk_min) > 1e-9:
        note = NOTE_RANGE + " / " + note
    return {
        "risk_min": round(risk_min, 4),
        "risk_max": round(risk_max, 4),
        "note": note,
    }


def write_summary(results: list, path: str) -> None:
    """분석 결과들을 요약 CSV 한 파일로 저장한다.

    열: case_id, risk_min, risk_max, note  (SUMMARY_COLUMNS 순서)
    이미 파일이 있으면 덮어쓰고, 저장 폴더가 없으면 만든다.
    결과가 하나도 없어도 헤더 줄만 있는 파일을 만든다.

    Args:
        results (list[dict[str, str | float]]):
            각 원소는 case_id, risk_min, risk_max, note 키를 가진 딕셔너리
        path (str): 저장할 CSV 경로

    Returns:
        None

    Raises:
        ValueError: 결과 딕셔너리에 필요한 키가 없거나 모르는 키가 있을 때
    """
    for i, row in enumerate(results):
        missing = [c for c in SUMMARY_COLUMNS if c not in row]
        extra = [k for k in row if k not in SUMMARY_COLUMNS]
        if missing or extra:
            raise ValueError(f"{i}번째 결과의 키가 올바르지 않습니다 (없는 키 {missing}, 모르는 키 {extra})")

    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)

    # utf-8-sig: 엑셀에서 한글 note가 깨지지 않도록 BOM을 붙여 저장한다
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=SUMMARY_COLUMNS)
        writer.writeheader()
        writer.writerows(results)


def run_folder(input_folder: str, output_path: str) -> dict:
    """폴더 하나를 처리해 요약 CSV를 저장한다 (main이 부르는 작업 단위).

    파일 하나에 문제가 있어도 전체를 멈추지 않고, 그 파일만 건너뛴 뒤 목록에 남긴다.

    Returns:
        dict: {"done": 성공한 case_id 리스트,
               "skipped": [(파일 이름, 이유), ...]}
    """
    results = []
    done = []
    skipped = []

    for path in find_input_files(input_folder):
        name = os.path.basename(path)
        case_id = os.path.splitext(name)[0]
        try:
            case = read_case(path)
            errors = validate_case(case)
            if errors:
                skipped.append((name, "; ".join(errors)))
                continue
            row = analyze_case(case)
        except ValueError as e:      # read_case 오류(열 누락, role 중복 등)
            skipped.append((name, str(e)))
            continue
        row["case_id"] = case_id
        results.append(row)
        done.append(case_id)

    write_summary(results, output_path)
    return {"done": done, "skipped": skipped}


def main(argv=None) -> None:
    """실행 진입점.

    인자 없음           : data/real, data/test 를 각각 처리
    인자 2개(폴더, CSV) : 그 폴더 하나만 처리
    """
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 0:
        jobs = DEFAULT_JOBS
    elif len(args) == 2:
        jobs = ((args[0], args[1]),)
    else:
        print("사용법: python run_pipeline.py [<입력폴더> <출력CSV>]")
        return

    for input_folder, output_path in jobs:
        print(f"[입력] {input_folder}")
        try:
            report = run_folder(input_folder, output_path)
        except FileNotFoundError as e:
            print(f"  오류: {e}")
            continue
        print(f"  성공 {len(report['done'])}건 -> {output_path}")
        for name, reason in report["skipped"]:
            print(f"  건너뜀: {name} ({reason})")
    print("※ 이 결과는 실제 진단 근거로 사용할 수 없습니다.")


if __name__ == "__main__":
    main()
