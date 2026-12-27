"""설치 정보, 서비스 워커, 오프라인 안내 페이지처럼 앱으로 쓰는 데 필요한 파일을 만든다."""
import hashlib
import json
import shutil

NAME, SHORT_NAME = "커피 온톨로지 위키", "커피 위키"
ICONS = ("icon-192.png", "icon-512.png", "maskable-512.png", "apple-touch-icon.png", "favicon-48.png")
PNG_HEAD = b"\x89PNG\r\n\x1a\n"
CORE_PAGES = ("index.html", "search.html", "graph.html", "domains.html", "tree.html", "glossary.html",
              "questions.html", "offline.html")

OFFLINE_BODY = """<h1>오프라인입니다</h1>
<p class="lead">인터넷에 연결되지 않아 이 페이지를 열지 못했습니다. 검색, 분야, 관계도, 개념 트리, 용어장은 지금도 열 수 있습니다.</p>
<section id="saved-section" hidden><h2>열어 본 개념</h2><ul id="saved-pages" class="link-list" role="list"></ul></section>"""


def head_tags(prefix):
    return (f'<link rel="manifest" href="{prefix}manifest.webmanifest"><meta name="theme-color" content="#faf7f2">'
            f'<link rel="icon" type="image/png" sizes="48x48" href="{prefix}icons/favicon-48.png">'
            f'<link rel="apple-touch-icon" href="{prefix}icons/apple-touch-icon.png">'
            f'<script src="{prefix}app.js" defer></script>')


def is_icon(relative):
    return len(relative.parts) == 2 and relative.parts[0] == "icons" and relative.name in ICONS


def write_app_files(site, out):
    """다른 파일을 모두 쓴 뒤에 부른다. 서비스 워커 버전을 파일 내용으로 계산하기 때문이다."""
    (out / "icons").mkdir(exist_ok=True)
    for name in ICONS:
        shutil.copyfile(site / "icons" / name, out / "icons" / name)
    manifest = {
        "name": NAME, "short_name": SHORT_NAME, "lang": "ko", "start_url": "./index.html", "scope": "./",
        "display": "standalone", "background_color": "#faf7f2", "theme_color": "#faf7f2",
        "icons": [{"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "icons/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}
    (out / "manifest.webmanifest").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8", newline="\n")
    template = (site / "sw.template.js").read_text(encoding="utf-8")
    files = [*CORE_PAGES, "data/wiki.json", "data/globe.json", "manifest.webmanifest",
             *(f"icons/{name}" for name in ICONS),
             *sorted(f"{folder}/{file.name}" for folder in ("domains", "readers") for file in (out / folder).glob("*.html")),
             *sorted(file.name for pattern in ("*.css", "*.js") for file in out.glob(pattern) if file.name != "sw.js"),
             # 글꼴은 목록만 미리 받는다. 글자 조각은 화면에 쓰일 때 받아 저장한다
             *sorted(file.relative_to(out).as_posix() for file in (out / "fonts").glob("*/*.css"))]
    digest = hashlib.sha256(template.encode("utf-8"))
    for name in files:
        digest.update(name.encode("utf-8") + (out / name).read_bytes())
    worker = template.replace("__VERSION__", digest.hexdigest()[:12]).replace("__FILES__", json.dumps(files, indent=2))
    (out / "sw.js").write_text(worker, encoding="utf-8", newline="\n")
