"""지구본 페이지의 틀을 만들고 site/globe/ 의 파일을 옮긴다.

화면은 globe.js가 그리고, 이동 경로의 그림은 scene.js가 art 폴더의 조각으로 꾸민다. 조각은 AI(Codex)가 그린 것이다. data.js(상품, 산지, 이동 경로)와 map.js(나라 모양)는 저장소 밖의 도구로 만들어 넣는다.
"""
import hashlib
import json
import re
import shutil

FILES = ("globe.css", "globe.js", "scene.js", "data.js", "map.js", "globe.gl.min.js", "topojson-client.min.js", "licenses.txt")
# 압축된 라이브러리에는 PC 경로처럼 보이는 정규식이 들어 있다. 글자를 훑는 대신 받은 그대로인지 확인한다.
LIBRARIES = {"globe.gl.min.js": "2c3e445c04d121215910a89688b96091c8a72071c122a4f830081a39b636c94c",
             "topojson-client.min.js": "25cd02ae486cc5063e0215a4e4cfb15de83700c87ac48bac4d57dc6aaf3ebb89"}

HEAD = ('<link rel="stylesheet" href="globe/globe.css">'
        + "".join(f'<script src="globe/{name}" defer></script>'
                  for name in ("topojson-client.min.js", "globe.gl.min.js", "map.js", "data.js", "scene.js", "globe.js")))

BODY = """<div class="stage" id="stage">
  <div id="globe" aria-hidden="true"></div>
  <div id="ships" aria-hidden="true"></div>
  <p class="key" id="key" hidden></p>
  <div class="scene" id="scene" role="group" aria-label="커피가 거치는 곳을 차례로 그린 그림" hidden></div>
  <p class="nogl" id="nogl" hidden>이 브라우저에서는 3D 지구본을 그릴 수 없습니다. 목록으로 같은 내용을 볼 수 있습니다.</p>
  <div class="tools" id="tools" hidden>
    <button type="button" id="home" aria-label="세계로 돌아가기">세계<span class="wide">로 돌아가기</span></button>
    <span class="seg" id="mode" role="group" aria-label="이동 경로를 보는 방식" hidden><button type="button" id="aspic" aria-pressed="true">그림</button><button type="button" id="asmap" aria-pressed="false">지구본</button></span>
    <button type="button" id="pause" hidden>멈추기</button>
    <button type="button" id="zin" aria-label="확대">+</button>
    <button type="button" id="zout" aria-label="축소">−</button>
    <button type="button" id="help">보는 법</button>
  </div>
  <section class="guide" id="guide" aria-label="보는 법" hidden>
    <h2>보는 길은 두 가지입니다</h2>
    <ul>
      <li><b>나라와 지역으로 찾기</b> 지구본이나 목록에서 나라를 누르고 지역을 누르면, 국내에서 파는 커피와 농장이 나옵니다.</li>
      <li><b>커피가 들어온 길로 찾기</b> 농장과 가공소를 차례로 따라가고, 나라마다 다른 방식을 비교합니다.</li>
    </ul>
    <p>나라 색은 국내 상품에서 가장 많이 보이는 품종입니다. 진한 회색은 확인한 국내 상품이 없는 산지입니다.</p>
    <button type="button" id="guideok">시작하기</button>
  </section>
</div>
<section id="panel" tabindex="-1" aria-label="지구본 내용" aria-live="polite">
  <h1>커피 지구본</h1>
  <p>국내에서 파는 생두가 어느 나라, 어느 지역, 어느 농장에서 왔는지 따라가 봅니다.</p>
  <p>지구본을 불러오고 있습니다. 이 글이 계속 보이면 인터넷 연결을 확인하고 새로고침해 주세요.</p>
  <p><a href="search.html">위키에서 찾아보기</a></p>
</section>"""


def is_library(relative):
    return relative.as_posix() in {f"globe/{name}" for name in LIBRARIES}


def is_picture(relative):
    return relative.suffix == ".webp" and relative.as_posix().startswith(("globe/art/", "journey/"))


def library_unchanged(file):
    return hashlib.sha256(file.read_bytes()).hexdigest() == LIBRARIES[file.name]


def copy_globe(site, out):
    (out / "globe").mkdir(exist_ok=True)
    for name in FILES:
        shutil.copyfile(site / "globe" / name, out / "globe" / name)
    shutil.copytree(site / "globe" / "art", out / "globe" / "art", dirs_exist_ok=True)


def read_globe(folder):
    text = (folder / "globe" / "data.js").read_text(encoding="utf-8")
    return json.loads(re.fullmatch(r"window\.COFFEE=(.*);\s*", text, re.S)[1])


def search_list(data, words):
    """검색 화면이 위키 개념과 함께 찾을 지구본의 나라, 지역, 경로, 상품. words는 search_words.json의 globe 칸이다."""
    entries = []
    names = {country["id"]: country["name"] for country in data["countries"]}
    regions = {(country["id"], region["id"]): region["name"] for country in data["countries"] for region in country["regions"]}

    def places(route):
        # 모든 경로가 한국에서 끝나므로 마지막 단계의 이름은 찾는 데 쓰지 않는다
        return [text for node in route["nodes"] if node["art"] != "korea" for text in (node["k"], node["t"])]

    def add(group, label, name, url, about, *found_by):
        extra = [word for word, targets in words.items() if name in targets]
        entries.append({"group": group, "label": label, "name": name, "url": "globe.html" + url, "about": about,
                        "words": list(dict.fromkeys(word for word in (*found_by, *extra) if word and word != name))})

    add("화면", "지구본 화면", "커피 지구본", "", "국내에서 파는 생두가 어느 나라, 어느 지역, 어느 농장에서 왔는지 따라가 봅니다.")
    add("화면", "지구본 화면", "커피가 들어온 길", "#routes", "나라마다 다른 생산 방식과, 산지에서 확인된 길을 그림으로 따라갑니다.", "이동 경로")
    for country in data["countries"]:
        count = country["n"]
        add("나라", "나라", country["name"], f'#{country["id"]}', f"국내에서 파는 상품 {count}개" if count else "확인한 국내 상품이 없습니다.")
        for region in country["regions"]:
            add("지역", f'{country["name"]}의 지역', region["name"], f'#{country["id"]}/{region["id"]}',
                " · ".join(filter(None, (region["about"], f'상품 {region["n"]}개' if region["n"] else ""))),
                country["name"], region["id"])
    for story in data["stories"]:
        lines = [line["t"] for node in story["nodes"] for line in node.get("leg", {}).get("lines", ())]
        add("경로", "커피의 이동 경로", story["name"], f'#route/{story["id"]}', story["kind"], story["kind"],
            *places(story), *lines, *(data["items"][number]["t"] for number in story["products"]))
    for way in data["ways"]:
        name = way.get("area") or names[way["country"]]
        add("경로", "나라에서 흔한 방식", f"{name} 커피가 움직이는 방식", f'#route/{way["id"]}', way["kind"], way["kind"], names[way["country"]],
            *places(way))
    for number, item in enumerate(data["items"]):
        # 판매처가 가공법 칸에 수상 경력을 함께 적은 상품이 있다. 화면에는 가공법만 보인다
        process = item["p"].split("수상경력")[0].strip()
        mill = item["st"] or item["mill"]
        about = (f'농장 {item["farm"]}' if item["farm"] else "", f"가공소 {mill}" if mill else "", item["v"], process, f'{item["s"]}에서 판매')
        add("상품", "상품", item["t"], f'#{item["c"]}/{item["r"] or "-"}/{number}', " · ".join(filter(None, about)),
            names[item["c"]], regions.get((item["c"], item["r"])), item["farm"], item["by"], item["st"], item["mill"], item["where"], item["v"], item["p"], item["s"])
    return entries


def region_spots(data):
    """위키 노트가 있는 지역. 노트 주소마다 지구본에서 열 자리와 보일 이름을 돌려준다."""
    return {region["url"]: (f'globe.html#{country["id"]}/{region["id"]}', region["name"])
            for country in data["countries"] for region in country["regions"] if "url" in region}


def broken_wiki_links(out):
    """지구본의 나라와 지역이 가리키는 위키 페이지 가운데 없는 것을 돌려준다."""
    data = read_globe(out)
    places = [place for country in data["countries"] for place in (country, *country["regions"])]
    return [f'{place["name"]}: {place["url"]}' for place in places if "url" in place and not (out / place["url"]).is_file()]
