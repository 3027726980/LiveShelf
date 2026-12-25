"""LHF · 2026-12-25 · 拾光桌面工具栏线性图标与导入页插画。"""
from functools import lru_cache

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# 共用 24px 坐标系。图形和配色随程序分发，无图标字体或网络依赖。
PATHS = {
    "all": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "photo": "M5 3H19Q21 3 21 5V19Q21 21 19 21H5Q3 21 3 19V5Q3 3 5 3Z M3 16l5-5 4 4 4-4 5 5 M15 7a1.3 1.3 0 1 0 2.6 0a1.3 1.3 0 1 0 -2.6 0",
    "live": "M12 2a10 10 0 1 1-7 3 M7 3.4l.15-.1 M12 6a6 6 0 1 1 0 12a6 6 0 0 1 0-12 M12 10a2 2 0 1 1 0 4a2 2 0 0 1 0-4",
    "video": "M5 5h14q2 0 2 2v10q0 2-2 2H5q-2 0-2-2V7q0-2 2-2z M10 9l5 3-5 3z",
    "edit": "M4 7h6m4 0h6M4 17h2m4 0h10 M10 4h4v6h-4z M6 14h4v6H6z",
    "check": "M21 12a9 9 0 1 1-18 0a9 9 0 0 1 18 0 M12 7v6m0 3v.3",
    "copy": "M10 9h9q2 0 2 2v8q0 2-2 2h-9q-2 0-2-2v-8q0-2 2-2z M5 15Q3 15 3 13V5q0-2 2-2h8q2 0 2 2v1",
    "move": "M3 5h10m-3-3 3 3-3 3 M4 11v8q0 2 2 2h13q2 0 2-2V10H11l-2 3H4",
    "folder": "M3 18V6q0-2 2-2h5l3 3h6q2 0 2 2v1 M3 19l3-8h16l-3 9H5q-2 0-2-1z",
    "archive": "M3 4h18v5H3z M5 9v11h14V9 M10 13h4",
    "undo": "M9 5l-6 6 6 6 M4 11h10q6 0 6 7",
    "right": "M4 12h16m-6-6 6 6-6 6",
    "left": "M20 12H4m6-6-6 6 6 6",
    "up": "M4 6h9m-9 5h6m-6 5h3 M17 19V5m-4 4 4-4 4 4",
    "down": "M4 6h9m-9 5h6m-6 5h3 M17 5v14m-4-4 4 4 4-4",
    "chevron": "M6 9l6 6 6-6",
    "search": "M17.5 10.5a7 7 0 1 1-14 0a7 7 0 1 1 14 0 M16 16l5 5",
    "scan": "M3 8V4h5m8 0h5v4M3 16v4h5m8 0h5v-4 M3 12h18",
    "details": "M3 4h18v16H3z M3 9h18 M3 14.5h18 M10 4v16",
    "list": "M8 5h13M8 12h13M8 19h13 M3 5h.7M3 12h.7M3 19h.7",
    "sort": "M6 4v16m-3-3 3 3 3-3M12 6h9m-9 6h7m-7 6h4",
    "panel": "M4 4h16q1 0 1 2v12q0 2-1 2H4q-1 0-1-2V6q0-2 1-2z M14.5 4v16",
    "expand": "M9 3H3v6m12-6h6v6m0 6v6h-6m-6 0H3v-6",
    "play": "M7 4l13 8-13 8z",
    "stop": "M5 5h14v14H5z",
    "tick": "M4 12l5 5L20 6",
    "batch": "M5 4h14v15H5z M8 11l3 3 5-6",
    "split": "M4 12h3q5 0 5-6h8M17 3l3 3-3 3M7 12q5 0 5 6h8m-3-3 3 3-3 3",
    "open": "M14 4h6v6m-9 3 9-9 M10 5H5q-1 0-1 2v11q0 2 2 2h11q2 0 2-2v-4",
    "file": "M5 3h9l5 5v13H5z M14 3v5h5 M9 12h6M9 16h5",
    "close": "M6 6l12 12M18 6L6 18",
    "lock": "M6 10h12q2 0 2 2v6q0 2-2 2H6q-2 0-2-2v-6q0-2 2-2z M8 10V7a4 4 0 1 1 8 0v3 M12 14v2",
}

# 导入页的纸质相片与视频标记。使用与软件图标相同的松绿和暖黄色。
SCENE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 204">
<defs>
  <linearGradient id="sky" x1="0%" y1="0%" x2="0%" y2="100%">
    <stop offset="0%" stop-color="#87cdd1"/><stop offset="100%" stop-color="#ffedbd"/>
  </linearGradient>
  <linearGradient id="lake" x1="0%" y1="0%" x2="0%" y2="100%">
    <stop offset="0%" stop-color="#89d8c7"/><stop offset="100%" stop-color="#21948d"/>
  </linearGradient>
</defs>
<ellipse cx="163" cy="176" rx="113" ry="10" fill="#d4eae5"/>
<g transform="rotate(-14 92 95)">
  <rect x="32" y="29" width="129" height="122" rx="10" fill="#cadece"/>
  <rect x="32" y="26" width="129" height="122" rx="10" fill="#ffffff"/>
  <rect x="39" y="33" width="115" height="103" rx="6" fill="#ffda95"/>
  <circle cx="64" cy="57" r="13" fill="#fff6d2"/>
  <path d="M39 90Q59 64 90 82L154 72V135H39Z" fill="#e69c69"/>
  <path d="M39 106L84 95L154 115V136H39Z" fill="#bb7154"/>
</g>
<g transform="rotate(13 230 92)">
  <rect x="166" y="26" width="120" height="116" rx="10" fill="#c7dfdf"/>
  <rect x="166" y="23" width="120" height="116" rx="10" fill="white"/>
  <rect x="173" y="30" width="106" height="96" rx="5" fill="#b2c9ed"/>
  <path d="M173 89L253 48L279 75V126H173Z" fill="#788ec4"/>
  <path d="M173 103L279 83V126H173Z" fill="#455e94"/>
</g>
<rect x="69" y="47" width="181" height="135" rx="12" fill="#234744" opacity=".12"/>
<rect x="69" y="42" width="181" height="135" rx="12" fill="white"/>
<rect x="77" y="50" width="165" height="115" rx="6" fill="url(#sky)"/>
<circle cx="192" cy="79" r="17" fill="#fff5c2"/>
<path d="M77 108L105 83L117 90L149 61L194 101L223 78L242 97V127H77Z" fill="#559799"/>
<path d="M117 90L149 61L174 83L161 79L157 84L148 74L138 85L135 80Z" fill="#eefaf9"/>
<path d="M77 85L116 106L145 102L176 114L210 99L242 88V119H77Z" fill="#247375"/>
<rect x="77" y="116" width="165" height="49" fill="url(#lake)"/>
<path d="M77 107L130 124L77 136ZM242 101L199 123L242 131Z" fill="#0f5c5a"/>
<path d="M149 120h30m-65 10h38m26 6h36m-76 7h46m-21 10h54"
 stroke="#d2f6dc" stroke-width="2" stroke-linecap="round" opacity=".8"/>
<path d="M77 139L158 159L242 146V165H77Z" fill="#17635b"/>
<path d="M93 108L82 131H87L77 148H84L77 164H110L101 147H108L98 130H103Z
 M119 119L108 141H113L102 164H135L125 141H130Z" fill="#124946"/>
<circle cx="233" cy="147" r="28" fill="#0c655a" stroke="white" stroke-width="5"/>
<path d="M227 136L244 147L227 158Z" fill="white" stroke="white" stroke-width="2" stroke-linejoin="round"/>
<path d="M168 7L171 16L180 19L171 22L168 31L165 22L156 19L165 16Z" fill="#dea050"/>
<path d="M37 153v14m-7-7h14m247-22v12m-6-6h12" stroke="#5aae9a" stroke-width="3" stroke-linecap="round"/>
</svg>"""


def render(svg: str, width: int, height: int) -> QPixmap:
    """以双倍像素渲染，适配 Windows 的高分屏缩放。"""
    pixmap = QPixmap(width * 2, height * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        QSvgRenderer(QByteArray(svg.encode("utf-8"))).render(painter)
    finally:
        painter.end()
    pixmap.setDevicePixelRatio(2.0)
    return pixmap


@lru_cache(maxsize=160)
def icon(name: str, color="#415b60", size=18) -> QIcon:
    """在主界面线程延迟生成并缓存矢量图标。"""
    path = PATHS[name]
    drawing = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
               f'<path d="{path}" stroke="{color}" fill="none" stroke-width="1.8" '
               'stroke-linejoin="round" stroke-linecap="round"/></svg>')
    return QIcon(render(drawing, size, size))
