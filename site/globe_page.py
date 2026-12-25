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
    return relative.as_posix().startswith("globe/art/") and relative.suffix == ".webp"


def library_unchanged(file):
    return hashlib.sha256(file.read_bytes()).hexdigest() == LIBRARIES[file.name]


def copy_globe(site, out):
    (out / "globe").mkdir(exist_ok=True)
    for name in FILES:
        shutil.copyfile(site / "globe" / name, out / "globe" / name)
    shutil.copytree(site / "globe" / "art", out / "globe" / "art", dirs_exist_ok=True)


def broken_wiki_links(out):
    """지구본의 나라가 가리키는 위키 페이지 가운데 없는 것을 돌려준다."""
    text = (out / "globe" / "data.js").read_text(encoding="utf-8")
    data = json.loads(re.fullmatch(r"window\.COFFEE=(.*);\s*", text, re.S)[1])
    return [f'{country["name"]}: {country["url"]}' for country in data["countries"] if not (out / country["url"]).is_file()]
