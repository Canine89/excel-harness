"""영업/마케팅 시나리오용 400줄 raw 데이터를 생성하여 Excel 파일에 기록한다."""

import json
import hashlib
from pathlib import Path

OUTPUT_JSON = Path(__file__).parent.parent / "data" / "sales_data.json"

CUSTOMERS = [
    ("한빛전자", "VIP"), ("미래산업", "Gold"), ("대성물산", "Silver"),
    ("세진테크", "Gold"), ("동아건설", "Bronze"), ("코리아소프트", "VIP"),
    ("삼영기계", "Silver"), ("하나유통", "Gold"), ("진성화학", "Bronze"),
    ("우리정보", "VIP"), ("서울메디컬", "Gold"), ("태광섬유", "Silver"),
    ("중앙식품", "Bronze"), ("신한로지스", "Gold"), ("제일기획", "VIP"),
    ("글로벌트레이딩", "Silver"), ("파인텍", "Gold"), ("에이스전자", "Silver"),
    ("동방엔지니어링", "Bronze"), ("넥스트솔루션", "VIP"),
]

REGIONS = ["서울", "경기", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "제주"]

SALES_REPS = ["김민수", "이서연", "박지훈", "최유진", "정태영", "한소미", "오동혁", "윤하은"]

PRODUCTS = {
    "전자기기": [
        ("노트북 프로 15", 1250000), ("무선 마우스 M300", 35000),
        ("27인치 모니터", 450000), ("기계식 키보드 K7", 89000),
        ("USB-C 허브 8in1", 62000), ("외장 SSD 1TB", 120000),
    ],
    "사무용품": [
        ("A4 복사용지 5000매", 28000), ("프리미엄 볼펜 세트", 15000),
        ("데스크 오거나이저", 42000), ("화이트보드 120x90", 85000),
        ("스테이플러 HD-10", 8500), ("레이저 포인터", 25000),
    ],
    "소프트웨어": [
        ("클라우드 ERP 라이선스", 3500000), ("보안 솔루션 연간", 1200000),
        ("그룹웨어 50인", 2800000), ("화상회의 프로", 480000),
        ("프로젝트 관리 툴", 360000), ("CRM 솔루션", 1800000),
    ],
    "가구": [
        ("인체공학 의자 E7", 520000), ("전동 스탠딩 데스크", 680000),
        ("3단 서랍장", 195000), ("회의용 테이블 8인", 450000),
        ("파티션 1200x1600", 135000), ("수납 캐비닛", 220000),
    ],
    "소모품": [
        ("토너 카트리지 TK-50", 95000), ("잉크젯 카트리지 세트", 45000),
        ("라벨 프린터 용지", 18000), ("파일 폴더 100P", 12000),
        ("점착 메모지 팩", 8000), ("손 세정제 5L", 22000),
    ],
}

CHANNELS = ["온라인광고", "SNS", "이메일", "오프라인", "소개", "검색엔진"]

CAMPAIGNS = [
    "2026 신년 프로모션", "봄맞이 할인전", "기업고객 특별가",
    "디지털 전환 캠페인", "신제품 런칭 이벤트", "VIP 감사 행사",
    "분기 타겟 프로모션", "온라인 한정 특가", "파트너사 공동 마케팅",
    "리뉴얼 오픈 기념", "얼리버드 할인", "대량구매 인센티브",
]

STATUSES = ["완료", "완료", "완료", "완료", "완료", "배송중", "배송중", "취소", "반품"]

DISCOUNT_RATES = [0, 0, 0, 0.05, 0.05, 0.10, 0.10, 0.15, 0.20]

COST_RATIOS = {
    "전자기기": 0.65, "사무용품": 0.50, "소프트웨어": 0.20,
    "가구": 0.55, "소모품": 0.45,
}


def pseudo_random(seed: int, mod: int) -> int:
    h = hashlib.md5(str(seed).encode()).hexdigest()
    return int(h[:8], 16) % mod


def generate_date(row_idx: int) -> str:
    day_offset = pseudo_random(row_idx * 7 + 3, 90)
    month = day_offset // 31 + 1
    day = day_offset % 28 + 1
    return f"2026-{month:02d}-{day:02d}"


def generate_rows(n: int = 400) -> list[list]:
    header = [
        "주문번호", "거래일자", "고객사", "고객등급", "지역",
        "영업담당자", "제품카테고리", "제품명", "수량", "단가",
        "할인율", "매출액", "원가", "마케팅채널", "캠페인명", "주문상태",
    ]
    rows = [header]

    categories = list(PRODUCTS.keys())

    for i in range(n):
        seed = i + 1
        order_id = f"ORD-2026-{seed:04d}"
        date = generate_date(seed)

        cust_idx = pseudo_random(seed * 13, len(CUSTOMERS))
        customer, grade = CUSTOMERS[cust_idx]

        region = REGIONS[pseudo_random(seed * 17, len(REGIONS))]
        rep = SALES_REPS[pseudo_random(seed * 23, len(SALES_REPS))]

        cat_idx = pseudo_random(seed * 31, len(categories))
        category = categories[cat_idx]
        products_in_cat = PRODUCTS[category]
        prod_idx = pseudo_random(seed * 37, len(products_in_cat))
        product_name, unit_price = products_in_cat[prod_idx]

        qty = pseudo_random(seed * 41, 20) + 1
        discount = DISCOUNT_RATES[pseudo_random(seed * 43, len(DISCOUNT_RATES))]
        sales_amount = round(unit_price * qty * (1 - discount))
        cost = round(sales_amount * COST_RATIOS[category], -2)

        channel = CHANNELS[pseudo_random(seed * 47, len(CHANNELS))]
        campaign = CAMPAIGNS[pseudo_random(seed * 53, len(CAMPAIGNS))]
        status = STATUSES[pseudo_random(seed * 59, len(STATUSES))]

        rows.append([
            order_id, date, customer, grade, region,
            rep, category, product_name, qty, unit_price,
            discount, sales_amount, cost, channel, campaign, status,
        ])

    return rows


if __name__ == "__main__":
    data = generate_rows(400)
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print(f"Generated {len(data) - 1} rows → {OUTPUT_JSON}")
