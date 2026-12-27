"""묘목에서 한 잔까지 페이지를 만들고 site/journey/ 의 그림을 옮긴다.

화면을 내리면 journey.js가 그림과 아래 막대를 단계에 맞춰 바꾼다. 그림은 AI(Codex)가 그린 것이다.
개념의 설명과 출처는 위키에서 그대로 가져온다. 타페세의 커피 기록은 2026-12-26에 커피리브레 상품 설명에서 확인했다.
"""
import html
import shutil

SHOP = "https://coffeelibre.kr/product/x/7919/"
GLOBE = "globe.html#route/tafese"
FLAVOR = ("라벤더", "블루베리", "체리", "살구", "오렌지", "레드와인")
ITC = "ITC The Coffee Guide 제4판"
SCA_ROAST = "SCA의 로스팅 정도와 맛 연구 소개"

# id: 주소, name: 막대 이름, thing: 막대 그림, scene: 큰 그림, picture: 큰 그림 설명, record: 타페세의 커피 기록,
# ways: 비교 (제목, [(이름, 설명, [(그림, 설명)], 색)]), concepts: 위키 개념, source: 위키 개념에 없는 내용의 (무엇, 위키 출처, 쪽 이름, 주소 끝)
STEPS = [
    dict(id="nursery", name="묘목", thing="seedling", scene="nursery", picture="그늘막 아래 봉지에 심은 어린 커피나무",
         title="그늘에서 어린 나무를 기릅니다",
         text=["씨를 뿌려 싹을 틔우는 자리를 모판이라고 합니다. 싹이 나면 흙을 담은 봉지로 옮겨 심습니다.",
               "밭으로 나가기 두 달 전부터는 그늘을 조금씩 걷어 햇볕에 익숙하게 합니다. FAO의 라오스 재배 안내서가 설명하는 방법입니다."],
         concepts=["커피 묘목 기르기"]),
    dict(id="farm", name="재배", thing="blossom", scene="farm", picture="고원의 그늘나무 사이에서 꽃을 피운 커피나무",
         title="꽃이 피고 열매가 맺힙니다",
         text=["햇볕에 익숙해진 어린 나무를 밭에 옮겨 심습니다. 첫 수확까지는 약 3~5년이 걸립니다.",
               "높은 곳일수록 기온이 낮아 열매가 천천히 익습니다."],
         record=[("농장", "에티오피아 시다마, 치리의 호라 엘라"), ("높이", "해발 2,200m"), ("품종", "74110, 74112"),
                 ("둘레", "엔셋(에티오피아 바나나)과 과일나무가 함께 자랍니다")],
         concepts=["커피나무의 첫 수확 시기", "커피 재배 고도"]),
    dict(id="harvest", name="수확", thing="cherry", scene="harvest", picture="빨간 커피 체리를 가득 담은 바구니",
         title="붉게 익은 체리만 골라 땁니다",
         text=["커피 열매를 체리라고 부릅니다. 한 나무에서도 익는 때가 달라서, 덜 익은 체리는 남겨 두고 익을 때마다 다시 땁니다.",
               "시간과 일손이 많이 드는 방식입니다. 기계로 거두는 곳도 있습니다."],
         record=[("수확", "붉게 익은 체리만 손으로 땄습니다")],
         concepts=["선택 수확", "기계 수확"]),
    dict(id="drying", name="건조", thing="pod", scene="drying", picture="내추럴 방식으로 체리를 통째로 말리는 모습",
         title="체리를 통째로 말립니다",
         text=["껍질과 과육을 벗기지 않고 말리는 방식을 내추럴이라고 합니다. 햇볕에 말릴 때는 얇게 펴 놓고 자주 뒤집습니다.",
               "걸리는 날은 곳마다 다릅니다. 수분을 재어 충분히 말랐는지 확인한 뒤 껍질을 벗깁니다."],
         record=[("건조", "높은 건조대에서 햇볕에 약 15일"), ("관리", "건조대 위로 공기가 고르게 흐르게 했습니다")],
         ways=("가공 방식마다 말리는 모습이 다릅니다", [
             ("내추럴", "체리를 통째로 말립니다. 타페세의 커피가 이 방식입니다.",
              [("cherry", "체리"), ("pod", "통째로 말린 체리"), ("green", "껍질을 벗긴 씨앗(생두)")], ""),
             ("워시드", "과육을 벗기고, 씨앗에 남은 끈적한 점액질까지 없앤 뒤 말립니다. 점액질은 미생물이 분해하게 두었다가 씻어 내거나 기계로 벗깁니다.",
              [("cherry", "체리"), ("parch", "점액질 없이 말린 씨앗"), ("green", "껍질을 벗긴 씨앗(생두)")], ""),
             ("허니", "과육을 벗기고, 끈적한 점액질을 전부 또는 일부 남긴 채 말립니다. 꿀을 넣는다는 뜻은 아닙니다.",
              [("cherry", "체리"), ("parch", "점액질째 말린 씨앗"), ("green", "껍질을 벗긴 씨앗(생두)")], "honey")]),
         concepts=["내추럴 가공", "워시드 가공", "허니 가공"],
         source=("점액질과 건조", ITC, "ITC 커피 안내서 4판 167쪽", "#page=193")),
    dict(id="mill", name="탈각", thing="green", scene="mill", picture="탈각 기계에서 쏟아지는 생두와 삼베 자루",
         title="마른 껍질을 벗기면 생두가 나옵니다",
         text=["마른 겉껍질과 과육, 씨앗을 싼 얇은 속껍질을 한 번에 벗깁니다. 이 작업을 탈각 또는 밀링이라고 하고, 볶기 전의 커피 씨앗을 생두라고 합니다.",
               "그다음 크기와 무게, 색에 따라 나누고 나쁜 콩을 골라냅니다. 크기와 밀도가 고르면 볶을 때 열이 고르게 들어갑니다."],
         record=[("밀링", "건조를 마친 뒤 치리 지역에서 했습니다")],
         concepts=["내추럴 가공의 탈각", "생두 선별"]),
    dict(id="port", name="운송", thing="bag", scene="port", picture="생두를 보통 실어 보내는 모습",
         title="생두가 산지를 떠납니다",
         text=["생두는 보통 컨테이너에 실어 배로 보냅니다. 자루에 담아 쌓거나, 컨테이너 안에 큰 속포장을 치고 채웁니다. 20피트 컨테이너 하나에 평균 약 21톤이 들어갑니다.",
               "값비싼 커피를 조금 보낼 때는 비행기를 쓰기도 합니다."],
         record=[("수출", "아디스아바바를 거쳤습니다"), ("입고", "2026년 8월 12일, 커피리브레")],
         concepts=["생두의 컨테이너 운송"],
         source=("비행기 운송", ITC, "ITC 커피 안내서 4판 251쪽", "#page=277"),
         after="상품 설명에 적힌 이동 기록은 여기까지입니다. 다음부터는 어느 커피에나 해당하는 과정입니다."),
    dict(id="roast", name="로스팅", thing="roasted", scene="roast", picture="로스터 냉각판에 펼쳐진 갓 볶은 원두",
         title="볶으면 가벼워지고 갈색이 됩니다",
         text=["볶는 동안 물이 날아가고 이산화탄소 같은 기체가 빠져나갑니다. 케냐 워시드 커피를 한 번 볶은 2026년 실험에서는 처음 생두 무게의 13.2%가 줄었습니다."],
         ways=("얼마나 볶느냐에 따라 달라집니다", [
             ("약배전", "밝은 갈색이고 겉에 기름이 없습니다. 산미가 두드러지고 산지의 특성이 잘 드러나는 편입니다.", [("roasted", "")], "light"),
             ("중배전", "더 짙은 갈색입니다. 약하게 볶았을 때보다 산미가 덜 두드러집니다.", [("roasted", "")], ""),
             ("강배전", "짙은 갈색이나 거의 검은색이고 겉에 기름이 보입니다. 산미가 줄고 쓴맛과 볶은 향이 강해지며, 산지의 특성은 구별하기 어렵습니다.", [("roasted", "")], "dark")]),
         concepts=["로스팅 정도", "로스팅 중 무게 손실"],
         source=("볶은 정도와 맛", SCA_ROAST, "SCA 25 매거진의 로스팅 감각 실험", "")),
    dict(id="grind", name="분쇄", thing="ground", scene="grind", picture="손 그라인더 서랍에 쌓인 커피 가루",
         title="고운 가루일수록 성분이 빨리 녹습니다",
         text=["원두를 곱게 갈면 물이 닿는 면이 넓어지기 때문입니다.",
               "다만 에스프레소처럼 물이 가루 사이를 지나가야 할 때는, 너무 고우면 물이 지나가기 어려워 추출이 오래 걸립니다.",
               "커피를 가는 그라인더의 눈금은 기기마다 달라서, 같은 숫자에 맞춰도 가루의 굵기가 다를 수 있습니다."],
         concepts=["분쇄도"]),
    dict(id="brew", name="추출", thing="cup", scene="brew", picture="드립으로 커피를 내리는 모습",
         title="물이 가루의 성분을 옮겨 담습니다",
         text=["커피에 녹아 있는 성분이 음료 무게의 몇 퍼센트인지를 농도라고 합니다. 같은 양의 가루에 물을 더 많이 쓰면 대체로 농도가 낮아집니다."],
         ways=("물과 가루가 만나는 방법도 여럿입니다", [
             ("드립", "종이 필터 등에 담은 가루에 물을 흘려 보냅니다.", [], ""),
             ("침출식", "가루에 물을 한꺼번에 붓고 기다렸다가 걸러 냅니다. 프렌치프레스가 대표적입니다.", [], ""),
             ("에스프레소", "곱게 갈아 다진 가루에 뜨거운 물을 압력으로 밀어 넣어 짧은 시간에 뽑습니다.", [], "")]),
         concepts=["드립 추출", "침출식 추출", "에스프레소", "추출 농도"]),
]

HEAD = '<link rel="stylesheet" href="journey.css"><script src="journey.js" type="module"></script>'
e = html.escape


def picture(name, size, alt="", extra=""):
    width, height = size
    return f'<img src="journey/{name}.webp" alt="{e(alt)}" width="{width}" height="{height}"{extra}>'


def outside(url, label):
    return f'<a href="{e(url)}" target="_blank" rel="noopener">{e(label)}</a>'


def concept_box(concept, sources):
    cited = ", ".join(outside(sources[i]["url"], sources[i]["title"]) for i in concept["sourceIds"][:3])
    return (f'<details><summary>{e(concept["name"])}</summary><p>{e(concept["beginner"] or concept["definition"])}</p>'
            f'<p class="from">출처: {cited}</p>'
            f'<p><a class="read" href="{e(concept["url"])}">{e(concept["name"])} 페이지 열기</a></p></details>')


def compare(step_id, title, ways):
    choices = panes = ""
    for number, (name, text, things, tone) in enumerate(ways):
        checked, hidden = (" checked", "") if number == 0 else ("", " hidden")
        choices += f'<label><input type="radio" name="{step_id}-way" value="{number}"{checked}><span>{e(name)}</span></label>'
        # 허니는 가운데 그림(점액질째 말린 씨앗)에만, 로스팅은 한 장뿐인 그림에 색을 입힌다
        tones = ["", tone, ""] if len(things) == 3 else [tone]
        items = "".join(f'<li{f" class={shade}" if shade else ""}>{picture(thing, (72, 72))}{f"<span>{e(label)}</span>" if label else ""}</li>'
                        for (thing, label), shade in zip(things, tones))
        panes += f'<div data-way="{number}"{hidden}>{f"<ol>{items}</ol>" if items else ""}<p>{e(text)}</p></div>'
    return f'<fieldset class="fork"><legend>{e(title)}</legend><div class="seg">{choices}</div>{panes}</fieldset>'


def section(step, concepts, sources):
    out = [f'<section id="{step["id"]}" class="step"><h2>{e(step["title"])}</h2><p class="vh">그림: {e(step["picture"])}</p>']
    out += [f"<p>{e(text)}</p>" for text in step["text"]]
    if record := step.get("record"):
        rows = "".join(f"<div><dt>{e(name)}</dt><dd>{e(value)}</dd></div>" for name, value in record)
        out.append(f'<div class="rec"><h3>타페세의 커피</h3><dl>{rows}</dl></div>')
    if ways := step.get("ways"):
        out.append(compare(step["id"], *ways))
    out.append('<div class="more"><h3>위키에서 더 읽기</h3>' + "".join(concept_box(concepts[name], sources) for name in step["concepts"]))
    if source := step.get("source"):
        what, title, label, spot = source
        url = next(s["url"] for s in sources.values() if s["title"] == title).split("#")[0] + spot
        out.append(f'<p class="from">{e(what)} 출처: {outside(url, label)}</p>')
    out.append("</div>")
    if after := step.get("after"):
        out.append(f'<p class="turn">{e(after)}</p>')
    return "".join(out) + "</section>"


def render_journey(wiki):
    concepts = {concept["name"]: concept for concept in wiki["concepts"]}
    sources = {source["id"]: source for source in wiki["sources"]}
    wide = (1536, 1024)
    scenes = "".join(f'<figure data-for="{s["id"]}">{picture(s["scene"], wide, extra="" if n < 2 else " loading=lazy")}<figcaption>{e(s["picture"])}</figcaption></figure>'
                     for n, s in enumerate(STEPS))
    bar = "".join(f'<li><a href="#{s["id"]}">{picture(s["thing"], (56, 56))}<span>{e(s["name"])}</span></a></li>' for s in STEPS)
    return f"""<a class="skip" href="#bar">단계 고르기로 가기</a>
<div class="open"><div><h1>묘목에서 한 잔까지</h1><p>커피가 보통 거치는 과정에, 에티오피아 시다마에서 타페세가 기른 커피의 기록을 곁들였습니다.</p><a class="go" href="#nursery">따라가기</a></div>
{picture("window-farm", wide, "커피 농장이 내다보이는 창가에 놓인 커피 한 잔")}</div>
<div class="story"><div class="stage" aria-hidden="true">{scenes}</div><div class="steps">{"".join(section(s, concepts, sources) for s in STEPS)}</div></div>
<section class="end" id="cup">{picture("window-city", wide, "한국 동네가 내다보이는 창가에 놓인 커피 한 잔", " loading=lazy")}
<div><h2>그리고 한 잔이 됩니다</h2><p>커피리브레 상품 설명에 적힌, 타페세가 기른 커피의 향미입니다.</p><ul class="taste">{"".join(f"<li>{e(word)}</li>" for word in FLAVOR)}</ul>
<p class="next"><a class="go" href="#nursery">처음부터 다시 보기</a><a class="read" href="{GLOBE}">지구본에서 이 커피의 길 보기</a></p>
<small>타페세의 커피에 관한 내용은 {outside(SHOP, "커피리브레 상품 설명")}에서 확인했습니다(2026년 12월 26일). 과정 설명은 이 위키의 개념 노트를 줄인 것이며 아직 검수 전입니다. 그림은 AI(Codex)가 보통의 과정을 그린 것이고, 타페세의 농장이나 이 커피가 실린 모습이 아닙니다.</small></div></section>
<nav class="bar" id="bar" tabindex="-1" aria-label="커피의 단계"><ol>{bar}</ol></nav>"""


def copy_journey(site, out):
    shutil.copytree(site / "journey", out / "journey", dirs_exist_ok=True)
