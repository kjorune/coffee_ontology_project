"""커피를 즐기는 분, 배우는 바리스타, 더 깊이 보는 분에게 맞춘 입구를 만든다.

질문은 위키 허브의 빠른 탐색 표에 있는 문장을 그대로 적는다. 열리는 개념은 빌드할 때 그 표에서 찾는다.
표에 없는 질문을 적으면 빌드가 멈춘다. 질문을 더할 때는 열리는 개념에 답이 있는지 먼저 읽는다.
"""
import html

READERS = [
    {
        "id": "enjoy",
        "name": "커피를 즐기는 분",
        "lead": "좋아하는 커피가 어디서 왔고 왜 그런 맛이 나는지 알아봅니다.",
        "home": ["약하게 볶은 커피와 강하게 볶은 커피는 맛이 어떻게 다른가?",
                 "디카페인 커피에는 카페인이 전혀 없나?",
                 "원두는 냉장고에 보관해도 되나?"],
        "pages": [("journey.html", "한 잔까지", "묘목이 한 잔의 커피가 되는 아홉 단계를 그림으로 따라갑니다."),
                  ("globe.html", "지구본", "국내에서 파는 생두가 어느 나라, 어느 농장에서 왔는지 찾아봅니다.")],
        "groups": [
            ("맛이 궁금할 때", ["약하게 볶은 커피와 강하게 볶은 커피는 맛이 어떻게 다른가?",
                         "커피의 쓴맛은 카페인 때문인가?",
                         "설탕을 넣지 않은 커피가 왜 달게 느껴지나?",
                         "커피의 바디가 무겁다는 말은 무슨 뜻인가?",
                         "고도가 높으면 커피 맛은 어떻게 달라지나?"]),
            ("원두를 고를 때", ["게이샤라고 부르는 커피는 모두 같은 품종인가?",
                         "허니 가공은 워시드 가공과 무엇이 다른가?",
                         "스페셜티 커피를 설명할 때 어떤 특징을 보나?",
                         "디카페인 커피에는 카페인이 전혀 없나?",
                         "커피 봉투에는 왜 구멍 같은 밸브가 있나?"]),
            ("집에서 마실 때", ["원두는 냉장고에 보관해도 되나?",
                         "커피 비율 1대 15는 무슨 뜻인가?",
                         "모카포트는 찬물로 시작해야 하나?",
                         "콜드브루는 뜨거운 커피보다 덜 신가?",
                         "우리나라 성인은 커피를 하루 몇 잔까지 마셔도 되나?"]),
            ("커피 이야기", ["한국 사람은 한 해에 커피를 몇 잔 마시나?",
                        "한국 다방에서는 커피 말고 무엇을 했나?",
                        "에티오피아 커피 의례는 어떤 순서로 하나?",
                        "피카는 무슨 뜻인가?",
                        "커피의 제1, 제2, 제3의 물결은 무엇인가?"]),
        ],
    },
    {
        "id": "barista",
        "name": "커피를 배우는 바리스타",
        "lead": "에스프레소, 분쇄, 드립, 우유에서 자주 쓰는 말과 원리를 익힙니다.",
        "home": ["에스프레소는 어떤 조건으로 추출하나?",
                 "커피를 곱게 갈면 왜 추출이 느려지나?",
                 "우유 거품은 왜 생기나?"],
        "note": "수치는 논문과 기관 자료에 나온 조건이며 매장의 레시피가 아닙니다. "
                "가루 담는 양 맞추기, 우유 스팀, 기계 청소처럼 손으로 익히는 방법은 아직 싣지 못했습니다.",
        "pages": [("journey.html#roast", "한 잔까지의 로스팅, 분쇄, 추출", "볶은 정도와 가루의 굵기, 내리는 방법을 그림으로 견줍니다."),
                  ("glossary.html", "용어장", "모르는 말이 나오면 짧은 뜻부터 찾습니다.")],
        "words": ["분쇄도", "물과 커피의 비율", "추출 농도", "추출 수율", "에스프레소 탬핑", "에스프레소 채널링"],
        "groups": [
            ("에스프레소", ["에스프레소는 어떤 조건으로 추출하나?",
                       "에스프레소 머신은 어떤 압력으로 추출하나?",
                       "프리인퓨전에서 물은 무엇을 하나?",
                       "크레마는 왜 생기나?"]),
            ("분쇄", ["커피를 곱게 갈면 왜 추출이 느려지나?",
                    "에스프레소를 뽑을 때 미분이 많으면 물 흐름이 어떻게 달라지나?",
                    "원두를 갈 때 정전기를 줄이려면 어떻게 하나?"]),
            ("드립과 물", ["드립 커피의 농도는 무엇으로 조절하나?",
                       "드립 커피는 물 온도가 몇 도여야 하나?",
                       "푸어오버에서 뜸은 왜 들이나?",
                       "물의 경도와 알칼리도 가운데 커피 맛에 더 크게 영향을 주는 것은 무엇인가?"]),
            ("우유와 메뉴", ["우유 거품은 왜 생기나?",
                        "카페 라테에는 무엇을 넣나?",
                        "IEI가 설명하는 인증 이탈리아 카푸치노에는 에스프레소와 우유를 얼마나 쓰나?",
                        "같은 양의 커피 가루를 쓸 때 리스트레토는 일반 에스프레소와 어떻게 다른가?",
                        "룽고와 에스프레소의 차이는 잔에 받은 양으로 어떻게 확인하나?"]),
            ("맛을 말로 옮길 때", ["플레이버 휠은 어떻게 읽나?",
                           "프래그런스와 아로마는 어떻게 다른가?",
                           "커피의 바디가 무겁다는 말은 무슨 뜻인가?",
                           "떫은맛과 쓴맛은 어떻게 다른가?"]),
        ],
    },
    {
        "id": "expert",
        "name": "더 깊이 보는 분",
        "lead": "측정값과 실험 조건을 원문 출처와 함께 확인합니다.",
        "home": ["컵 전체의 추출 수율만으로 커피 가루가 고르게 추출됐는지 알 수 있나?",
                 "생두에서 재는 수분활성도와 수분 함량은 무엇이 다른가?",
                 "SL34의 선발 당시 표기와 유전 검사 결과는 어떻게 다른가?"],
        "note": "개념 페이지 아래쪽의 ‘근거와 출처’에 원문 주소와 확인한 날짜, 참고한 부분을 적었습니다.",
        "pages": [("graph.html", "관계도", "개념이 서로 어떻게 이어지는지 관계의 종류와 함께 봅니다."),
                  ("candidates.html", "DB 반영 후보", "아직 사람이 검수하지 않은 개념과 관계를 모아 두었습니다.")],
        "groups": [
            ("추출과 측정", ["추출 농도와 추출 수율은 어떻게 다른가?",
                        "컵 전체의 추출 수율만으로 커피 가루가 고르게 추출됐는지 알 수 있나?",
                        "같은 유량에서 커피를 더 곱게 갈면 필요한 압력은 어떻게 달라지나?",
                        "푸어오버에서 물을 붓는 높이와 유속은 커피 가루에 어떤 영향을 주나?",
                        "콜드브루 실험에서 pH가 비슷한데도 차이가 난 산도 지표는 무엇인가?"]),
            ("로스팅", ["로스팅 온도가 오르는데 상승률은 떨어질 수 있나?",
                     "원두를 얼마나 볶았는지 색을 재어 어떻게 비교하나?",
                     "강하게 볶으면 클로로겐산은 어떻게 되나?",
                     "원두를 볶는 동안 트리고넬린과 NMP는 어떻게 변하나?"]),
            ("생두와 감각 평가", ["생두의 1차 결점과 2차 결점은 무엇이 다른가?",
                           "생두에서 재는 수분활성도와 수분 함량은 무엇이 다른가?",
                           "과테말라 생두 보관 실험에서 어느 온도의 시료가 가장 빨리 변했나?",
                           "커핑에서 향의 강도와 품질 인상은 어떻게 읽나?",
                           "트라이앵귤레이션에서 평가자는 무엇을 고르며 결과로 무엇을 알 수 있나?"]),
            ("품종과 재배", ["SL34의 선발 당시 표기와 유전 검사 결과는 어떻게 다른가?",
                        "루이루 11은 어떤 부모를 쓰며 어떻게 종자를 만드나?",
                        "자체 유도 무산소 발효 연구에서 탱크 뚜껑의 장치는 무엇을 했나?",
                        "2022년 연구는 2050년 아라비카 재배에 매우 적합한 땅의 면적이 어떻게 변할 것으로 보았나?"]),
            ("거래와 제도", ["ICO 지표가격을 어떻게 읽나?",
                        "생두 계약의 가격 차액은 무엇인가?",
                        "독일 소매 연구에서 소비자 가격 중 농가에 돌아간 몫은 얼마인가?",
                        "유럽연합에 커피를 수출하려면 재배지 정보가 왜 필요한가?"]),
        ],
    },
]


def address(reader):
    return f'readers/{reader["id"]}.html'


class ReaderPages:
    def __init__(self, questions, by_name, question_list, inline):
        self.questions = {question["text"]: question for question in questions}
        self.by_name, self.question_list, self.inline = by_name, question_list, inline
        asked = [text for reader in READERS for _, texts in reader["groups"] for text in texts]
        asked += [text for reader in READERS for text in reader["home"]]
        lost = [text for text in dict.fromkeys(asked) if text not in self.questions]
        lost += [name for reader in READERS for name in reader.get("words", []) if name not in by_name]
        if lost:
            raise ValueError(f"독자별 입구에 적은 질문이나 개념이 위키에 없습니다: {lost}")

    def list(self, texts, prefix=""):
        return self.question_list([self.questions[text] for text in texts], prefix)

    def render_doors(self):
        """홈에 놓는 입구. 휴대폰에서는 질문을 감춰 세 입구가 한 화면에 보이게 한다."""
        doors = "".join(
            f'<li><div><h3><a href="{address(reader)}">{html.escape(reader["name"])}</a></h3>'
            f'<p>{html.escape(reader["lead"])}</p></div>{self.list(reader["home"])}</li>' for reader in READERS)
        return f'<ul class="doors" role="list">{doors}</ul>'

    def render(self, reader):
        body = [f'<div class="domain-page"><p class="back"><a href="../index.html">홈으로</a></p>'
                f'<h1>{html.escape(reader["name"])}</h1><p class="lead">{html.escape(reader["lead"])}</p>']
        if "note" in reader:
            body.append(f'<p class="note">{html.escape(reader["note"])}</p>')
        pages = "".join(f'<li><a href="../{href}">{html.escape(name)}</a><p>{html.escape(text)}</p></li>'
                        for href, name, text in reader["pages"])
        body.append(f'<h2>먼저 볼 곳</h2><ul class="entry-list" role="list">{pages}</ul>')
        if "words" in reader:
            known = [self.by_name[name] for name in reader["words"]]
            words = "".join(f'<li><a href="../{html.escape(word["url"])}">{html.escape(word["name"])}</a>'
                            f'<p>{self.inline(word["beginner"], "../")}</p></li>' for word in known)
            body.append(f'<h2>먼저 알아 둘 말</h2><ul class="entry-list" role="list">{words}</ul>')
        for title, texts in reader["groups"]:
            body.append(f'<h2>{html.escape(title)}</h2>{self.list(texts, "../")}')
        others = "".join(f'<a href="../{address(other)}">{html.escape(other["name"])}</a>'
                         for other in READERS if other is not reader)
        body.append(f'<h2>다른 입구</h2><p class="page-actions">{others}<a href="../questions.html">질문 {len(self.questions)}개 모두 보기</a></p></div>')
        return "".join(body)
