"""rapport_technique.md -> rapport_technique.pdf. Usage : pip install markdown xhtml2pdf ; python tools/make_pdf.py .  (polices Windows Segoe UI)"""
import re, sys
from pathlib import Path
import markdown
from xhtml2pdf import pisa

proj = Path(sys.argv[1]).resolve()
src = (proj / 'rapport_technique.md').read_text(encoding='utf-8')

meta = {}
m = re.match(r'^---\n(.*?)\n---\n', src, re.S)
if m:
    for line in m.group(1).splitlines():
        k, v = line.split(':', 1)
        meta[k.strip()] = v.strip().strip('"')
    src = src[m.end():]

# Python-Markdown attend 4 espaces pour l'imbrication (GitHub en accepte 2)
src = re.sub(r'(?m)^  (?=\S)', '    ', src)
body = markdown.markdown(src, extensions=['tables', 'sane_lists'])
FIG_W = "17cm"


def figure(mo):
    alt, path = mo.group(1), proj / mo.group(2)
    return (f'<div class="fig"><img src="{path.as_posix()}" width="{FIG_W}">'
            f'<p class="cap">{alt}</p></div>')


# Saut de page avant les sections longues (tableau de résultats, discussion)
for h in ('4. Résultats',):
    body = body.replace(f'<h1>{h}', f'<pdf:nextpage /><h1>{h}')
body = re.sub(r'<p><img alt="([^"]*)" src="([^"]*)" ?/?></p>', figure, body)

# Polices TrueType enregistrées directement dans ReportLab (le @font-face de xhtml2pdf échoue sous Windows)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping
import xhtml2pdf.default as xd
F = 'C:/Windows/Fonts/'
for name, fn in [('Body', 'segoeui'), ('Body-B', 'segoeuib'), ('Body-I', 'segoeuii'), ('Body-BI', 'segoeuiz'), ('Mono', 'consola')]:
    pdfmetrics.registerFont(TTFont(name, F + fn + '.ttf'))
for b_, i_, n_ in [(0, 0, 'Body'), (1, 0, 'Body-B'), (0, 1, 'Body-I'), (1, 1, 'Body-BI')]:
    addMapping('body', b_, i_, n_)
for b_ in (0, 1):
    for i_ in (0, 1):
        addMapping('mono', b_, i_, 'Mono')
xd.DEFAULT_FONT.update({'body': 'body', 'mono': 'mono'})
css = f"""
@page {{ size: a4 portrait; margin: 18mm 17mm 20mm 17mm;
        @frame footer {{ -pdf-frame-content: footer; bottom: 8mm; height: 8mm; left: 17mm; right: 17mm; }} }}
@page cover {{ size: a4 portrait; margin: 18mm 17mm 20mm 17mm; }}
body {{ font-family: Body; font-size: 10pt; line-height: 1.4; color: #191919; }}
h1 {{ font-size: 15pt; margin-top: 14pt; margin-bottom: 5pt; padding-bottom: 2pt; border-bottom: 1pt solid #cccccc; -pdf-keep-with-next: true; }}
h2 {{ font-size: 12pt; margin-top: 10pt; margin-bottom: 3pt; -pdf-keep-with-next: true; }}
p {{ margin-top: 0; margin-bottom: 5pt; text-align: justify; }}
ul, ol {{ margin-top: 0; margin-bottom: 5pt; }}
li {{ margin-bottom: 2pt; text-align: justify; }}
code {{ font-family: Mono; font-size: 8.8pt; color: #333333; }}
table {{ width: 100%; margin-top: 3pt; margin-bottom: 8pt; font-size: 8.8pt; }}
th {{ background-color: #eeeeee; text-align: left; padding: 3pt 4pt 2pt 4pt; border-bottom: 1pt solid #666666; }}
td {{ padding: 3pt 4pt 2pt 4pt; border-bottom: 0.5pt solid #d0d0d0; vertical-align: top; }}
.fig {{ text-align: center; margin-top: 6pt; margin-bottom: 8pt; }}
.cap {{ font-size: 8.5pt; color: #555555; font-style: italic; text-align: center; margin-top: 2pt; }}
.school {{ font-size: 10.5pt; color: #555555; }}
.ctitle {{ font-size: 26pt; font-weight: bold; line-height: 1.15; margin-top: 12pt; margin-bottom: 8pt; }}
.csub {{ font-size: 13pt; color: #555555; margin-bottom: 18pt; }}
.cmeta {{ font-size: 11pt; line-height: 1.7; padding-top: 10pt; border-top: 2pt solid #257de0; }}
#footer {{ font-size: 8pt; color: #777777; text-align: center; }}
"""

title = meta.get('title', '').split('—', 1)[-1].strip()
cover = f"""
<div style="height: 230mm; padding-top: 70mm;">
  <p class="school">EIGSI — Déploiement IA (EIA_IAB_09_019) — TP 1</p>
  <p class="ctitle">{title}</p>
  <p class="csub">{meta.get('subtitle', '')}</p>
  <p class="cmeta">{meta.get('author', '')}<br/>{meta.get('date', '')}</p>
</div>
<pdf:nextpage />"""

html = f"""<html lang="fr"><head><meta charset="utf-8"><style>{css}</style></head><body>
<div id="footer">Rapport technique TP1 — Déploiement IA — page <pdf:pagenumber /> / <pdf:pagecount /></div>
{cover}{body}</body></html>"""

out = proj / 'rapport_technique.pdf'
with open(out, 'wb') as fh:
    status = pisa.CreatePDF(html, dest=fh, encoding='utf-8')
if status.err:
    sys.exit(f'Erreur xhtml2pdf : {status.err}')
print('PDF écrit :', out, f'({out.stat().st_size / 1e3:.0f} ko)')
