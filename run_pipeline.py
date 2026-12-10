"""run_pipeline.py - 입력 CSV를 읽어 발병 확률 요약 CSV를 만드는 실행 스크립트 (v2)

흐름: 파일 찾기 -> 파일 읽기 -> 형식 검증 -> 분석(genetics.calc_risk) -> 요약 CSV 저장
멘델 법칙과의 모순은 genetics.calc_risk가 판정하고, 그런 파일은 건너뛴 뒤 이유를 출력한다.

입력 CSV 열 (SPEC.md 3절)
    inheritance, disease, role, phenotype, genotype, evidence, source

실행:
    python run_pipeline.py                      # data/real, data/test 둘 다 처리
    python run_pipeline.py <입력폴더> <출력CSV>  # 폴더 하나만 처리
"""

import csv
import glob
import os
import sys

import genetics as g

# 입력 가계도 파일이 아닌 CSV (정답표, 실제 자녀 관측표). 폴더 안에 있어도 건너뛴다.
EXCLUDED_FILES = {"expected_results.csv", "observed_children.csv"}

# 입력 CSV가 반드시 가져야 하는 열
REQUIRED_COLUMNS = ("inheritance", "role", "phenotype")

# 한 가족 파일에 반드시 있어야 하는 6개 역할 (조부모 4명 + 부모 2명)
REQUIRED_ROLES = g.ROLES

# 요약 CSV의 note 열에 들어가는 문구
NOTE_DISCLAIMER = "실제 진단 근거로 사용 불가(멘델 유전·침투도 100% 가정, 돌연변이 미고려)"
NOTE_RANGE = "정보 부족으로 범위로 계산"

# 요약 CSV의 열 이름(순서 고정)
SUMMARY_COLUMNS = (
    "case_id", "inheritance", "disease",
    "son_min", "son_max", "daughter_min", "daughter_max", "any_min", "any_max",
    "carrier_min", "carrier_max", "n_scenarios", "note",
)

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
        list[str]: 파일 경로 목록 (이름순, 정답표 제외). 파일이 없으면 빈 리스트.

    Raises:
        FileNotFoundError: folder가 존재하지 않는 경우
    """
    if not os.path.isdir(folder):
        raise FileNotFoundError(f"폴더를 찾을 수 없습니다: {folder}")

    paths = glob.glob(os.path.join(folder, "*.csv"))
    paths = [p for p in paths if os.path.basename(p) not in EXCLUDED_FILES]
    return sorted(paths)


def read_case(path: str) -> dict:
    """가계도 CSV 한 파일을 읽는다.

    반환 예)
        {"inheritance": "AR", "disease": "cystic fibrosis",
         "people": {"father": ("affected", ""), "mother": ("unaffected", "Aa"), ...}}

    - inheritance는 대문자로, phenotype은 소문자로 맞춘다. genotype은 대소문자가 의미를 가지므로
      (Aa와 aa는 다르다) 앞뒤 공백만 지운다.
    - 여기서는 '읽기'만 한다. 값이 올바른지는 validate_case에서 검사한다.

    Raises:
        FileNotFoundError: 파일이 없는 경우
        ValueError: 필요한 열이 없거나, 같은 role이 두 번 나오거나,
                    inheritance/disease가 행마다 다른 경우
    """
    name = os.path.basename(path)
    people = {}
    inheritance_values = set()
    disease_values = set()

    # utf-8-sig: 엑셀에서 저장한 CSV 앞의 BOM 문자를 자동으로 제거한다
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        columns = [c.strip() for c in (reader.fieldnames or [])]
        reader.fieldnames = columns
        missing = [c for c in REQUIRED_COLUMNS if c not in columns]
        if missing:
            raise ValueError(f"{name}: 필요한 열이 없습니다: {missing}")

        for row in reader:
            role = (row.get("role") or "").strip()
            if role == "":
                continue  # 빈 줄은 건너뛴다
            if role in people:
                raise ValueError(f"{name}: role이 중복되었습니다: {role}")
            phenotype = (row.get("phenotype") or "").strip().lower()
            genotype = (row.get("genotype") or "").strip()
            people[role] = (phenotype, genotype)
            inheritance_values.add((row.get("inheritance") or "").strip().upper())
            disease_values.add((row.get("disease") or "").strip())

    if len(inheritance_values) > 1:
        raise ValueError(f"{name}: inheritance 값이 행마다 다릅니다: {sorted(inheritance_values)}")
    if len(disease_values) > 1:
        raise ValueError(f"{name}: disease 값이 행마다 다릅니다: {sorted(disease_values)}")

    return {
        "inheritance": inheritance_values.pop() if inheritance_values else "",
        "disease": disease_values.pop() if disease_values else "",
        "people": people,
    }


def validate_case(case: dict) -> list:
    """한 가족 입력의 '형식'이 올바른지 검사한다.

    검사 항목
      1) inheritance가 AR / AD / XLR / XLD / YL 중 하나인가
      2) 역할 6개가 모두 있는가, 모르는 역할이 섞이지 않았는가
      3) phenotype이 affected / unaffected / unknown 중 하나인가
      4) genotype(검사 결과)이 그 형태·성별의 표기인가 (예: 어머니에게 XaY는 오류)

    멘델 법칙과의 모순(예: Y-연관인데 아버지는 환자, 친조부는 정상)은
    여기서 보지 않고 genetics.calc_risk가 판정한다.

    Returns:
        list[str]: 오류 메시지 목록. 문제가 없으면 빈 리스트.
    """
    errors = []
    mode = case.get("inheritance", "")
    people = case.get("people", {})

    # 1) 유전 형태
    mode_ok = mode in g.MODES
    if not mode_ok:
        errors.append(f"inheritance가 올바르지 않습니다: {mode!r} (가능한 값: {', '.join(g.MODES)})")

    # 2) 역할
    for role in REQUIRED_ROLES:
        if role not in people:
            errors.append(f"역할이 없습니다: {role}")
    for role in people:
        if role not in REQUIRED_ROLES:
            errors.append(f"알 수 없는 역할입니다: {role}")

    # 3), 4) 사람별 값
    for role in REQUIRED_ROLES:
        if role not in people:
            continue
        phenotype, genotype = people[role]
        if phenotype not in g.PHENOTYPES:
            errors.append(f"{role}의 phenotype이 올바르지 않습니다: {phenotype!r}")
        if genotype and mode_ok:
            try:
                g.parse_genotype(mode, g.SEX_OF_ROLE[role], genotype)
            except ValueError as e:
                errors.append(f"{role}: {e}")
    return errors


def _round(p) -> float:
    return round(float(p), 4)


def analyze_case(case: dict) -> dict:
    """한 가족의 발병 확률을 계산해 요약 CSV 한 줄(case_id 제외)로 돌려준다.

    Returns:
        dict: SUMMARY_COLUMNS 중 case_id를 뺀 키. 확률은 0.0~1.0 float(소수 4자리).
              carrier_min/max는 열성 형태가 아니면 빈 문자열.

    Raises:
        ValueError: 형식 오류가 있거나 멘델 법칙과 모순되는 입력인 경우
    """
    errors = validate_case(case)
    if errors:
        raise ValueError("; ".join(errors))

    r = g.calc_risk(case["inheritance"], case["people"])

    is_range = any(lo != hi for lo, hi in (r["son"], r["daughter"], r["any"]))
    note = NOTE_RANGE + " / " + NOTE_DISCLAIMER if is_range else NOTE_DISCLAIMER

    row = {
        "inheritance": case["inheritance"],
        "disease": case.get("disease", ""),
        "son_min": _round(r["son"][0]), "son_max": _round(r["son"][1]),
        "daughter_min": _round(r["daughter"][0]), "daughter_max": _round(r["daughter"][1]),
        "any_min": _round(r["any"][0]), "any_max": _round(r["any"][1]),
        "carrier_min": "", "carrier_max": "",
        "n_scenarios": r["n_scenarios"],
        "note": note,
    }
    if r["carrier"] is not None:
        row["carrier_min"] = _round(r["carrier"][0])
        row["carrier_max"] = _round(r["carrier"][1])
    return row


def write_summary(results: list, path: str) -> None:
    """분석 결과들을 요약 CSV 한 파일로 저장한다.

    열 순서는 SUMMARY_COLUMNS. 이미 파일이 있으면 덮어쓰고, 저장 폴더가 없으면 만든다.
    결과가 하나도 없어도 헤더 줄만 있는 파일을 만든다.

    Raises:
        ValueError: 결과 딕셔너리에 필요한 키가 없거나 모르는 키가 있을 때 (파일을 만들지 않음)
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

    파일 하나에 문제가 있어도 전체를 멈추지 않고, 그 파일만 건너뛴 뒤 이유를 남긴다.

    Returns:
        dict: {"done": 성공한 case_id 리스트, "skipped": [(파일 이름, 이유), ...]}
    """
    results = []
    done = []
    skipped = []

    for path in find_input_files(input_folder):
        name = os.path.basename(path)
        case_id = os.path.splitext(name)[0]
        try:
            case = read_case(path)
            row = analyze_case(case)      # 형식 오류·멘델 모순이면 ValueError
        except ValueError as e:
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
