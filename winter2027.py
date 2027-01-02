"""Publish MAT 1320 D after generate_courses.py finishes building the course archive.

This module edits only the files destined for publication. No source HTML, PDF or
CV is overwritten. Only files placed in the public material folders are listed.
"""
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
import re
import shutil

PAGE = 'mat1320-winter-2027.html'
LABEL = 'Calculus 1 · Winter 2027'
TERM = Path('courses/calculus-1/winter-2027')
SYLLABUS = TERM / 'syllabus/MAT-1320-D-Winter-2027-Syllabus.pdf'
VISIBLE = {'.html', '.pdf'}
NAV = re.compile(r"""(<nav\b(?=[^>]*\bclass=["'][^"']*\bsite-nav\b[^"']*["'])[^>]*>)(.*?)(</nav\s*>)""", re.I | re.S)
TAB = f'<a href="{PAGE}">{LABEL}</a>'

class LectureList(HTMLParser):
    """Read only actual Calculus I links from the published course catalogue."""
    def __init__(self):
        super().__init__()
        self.active = False
        self.links = {}
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'section':
            self.active = attrs.get('id') in {'calculus-1-shared', 'calculus-1-winter-2027'}
        if tag != 'a' or not self.active:
            return
        url = urlsplit(attrs.get('href',''))
        path = unquote(url.path)
        matched = re.fullmatch(r'courses/calculus-1/[\w-]+/lecture-(\d+)(?:-(\d+))?\.(?:pdf|html)',path,re.I)
        if matched and not url.netloc and not url.scheme:
            low = int(matched[1])
            high = int(matched[2] or low)
            self.links[(low,high)] = Path(path)
    def handle_endtag(self, tag):
        if tag == 'section':
            self.active = False

def topic_of(file):
    if file.suffix.lower() != '.html':
        return ''
    with file.open('r',encoding='utf-8',errors='replace') as stream:
        page = stream.read(8192)
    match = re.search(r'<title\b[^>]*>(.*?)</title>',page,re.S | re.I)
    if not match:
        return ''
    title = unescape(' '.join(match[1].split())).split('|')[0].strip()
    if title.casefold().startswith('review problems'):
        return 'Review problems'
    return re.sub(r'^Lectures?\s+\d+(?:\s*[-–]\s*\d+)?\s*(?:[–—:\-]\s*|$)','',title,flags=re.I)

def file_row(path, title, number=''):
    url = escape(quote(path.as_posix(),safe='/'),quote=True)
    kind = path.suffix[1:].upper()
    out = f'<li><a class="material" href="{url}">'
    if number:
        out += f'<span class="number">{escape(number)}</span>'
    out += f'<span class="subject">{escape(title)}</span>'
    return out + f'<span class="file-kind">{kind}</span></a></li>'

def lectures_in(catalogue,output):
    parser=LectureList()
    parser.feed(catalogue)
    parser.close()
    rows=[]
    for (lo,hi), path in sorted(parser.links.items()):
        file=output/path
        if not file.is_file():
            continue
        name=f'Lecture {lo}' if lo==hi else f'Lectures {lo}–{hi}'
        topic=topic_of(file)
        rows.append(file_row(path,topic or name,name if topic else ''))
    if not rows:
        return '<p class="notice">Lecture notes will appear here as they are posted.</p>'
    return '<ul class="resources lecture-list">\n'+'\n'.join(rows)+'\n</ul>'

def readable_name(path):
    # Mixed-case words in a filename are preserved, e.g. "DGD 01 - Limits.pdf".
    stem=path.stem
    if ' ' not in stem:
        stem=stem.replace('-', ' ')
    stem=' '.join(stem.replace('_',' ').split())
    stem=re.sub(r'\bdgd\b','DGD',stem,flags=re.I)
    stem=re.sub(r'\b(midterm|final|solutions|solution|review|practice|sample|worksheet)\b',
                lambda obj:obj[0].capitalize(),stem,flags=re.I)
    return stem[:1].upper()+stem[1:]

def sortkey(p):
    return [int(x) if x.isdecimal() else x for x in re.split(r'(\d+)',p.name.casefold())]

def files_in(root,output,folder,empty,subheading=''):
    base=root/TERM/folder
    rows=[]
    if base.is_dir() and not base.is_symlink():
        for file in sorted(base.iterdir(),key=sortkey):
            if (file.name.startswith('.') or file.is_symlink() or not file.is_file()
                    or file.suffix.lower() not in VISIBLE or not file.resolve().is_relative_to(root)):
                continue
            dest=output/file.relative_to(root)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(file,dest)
            rows.append(file_row(file.relative_to(root),readable_name(file)))
    if not rows:
        return '<p class="notice">'+escape(empty)+'</p>' if empty else ''
    head='<h3>'+escape(subheading)+'</h3>' if subheading else ''
    return head+'<ul class="resources">\n'+'\n'.join(rows)+'\n</ul>'

def navigation(source):
    match=NAV.search(source)
    if not match:
        return source
    body=match[2]
    if PAGE in body:
        return source
    start=match[1]
    if not re.search(r'\bstyle\s*=',start,re.I):
        start=start[:-1]+' style="flex-wrap:wrap;row-gap:.35rem">'
    updated=start+body.rstrip()+'\n    '+TAB+'\n  '+match[3]
    return source[:match.start()]+updated+source[match.end():]

def put(html,name,fragment):
    first='<!-- '+name+' START -->'
    last='<!-- '+name+' END -->'
    if html.count(first)!=1 or html.count(last)!=1 or html.index(first)>html.index(last):
        raise ValueError(f'Keep the {name} START and END comments in {PAGE}.')
    return html.split(first,1)[0]+first+'\n'+fragment+'\n'+last+html.split(last,1)[1]

def publish_course(root,output):
    root,output=Path(root).resolve(),Path(output).resolve()
    if root==output or output in root.parents or output.is_relative_to(root/'courses'):
        raise ValueError('Course output must be separate from the source files.')
    source=root/PAGE
    if not source.is_file():
        return
    html=source.read_text(encoding='utf-8')
    # Keep the instructor's editable HTML short and package the style with the published page.
    css=TERM / 'syllabus/course.css'
    html=html.replace(f'<link rel="stylesheet" href="{css.as_posix()}">',
                      '<style>\n'+(root/css).read_text(encoding='utf-8')+'</style>')
    catalogue=(output/'courses.html').read_text(encoding='utf-8')
    if not (root/SYLLABUS).is_file():
        raise FileNotFoundError('Upload your syllabus PDF to '+SYLLABUS.as_posix())
    (output/SYLLABUS).parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(root/SYLLABUS,output/SYLLABUS)
    dgd=html.split('<!-- DGD SCHEDULE START -->',1)[1].split('<!-- DGD SCHEDULE END -->',1)[0]
    html=put(html,'DGD COPY',dgd)
    html=put(html,'SHARED LECTURES',lectures_in(catalogue,output))
    extras=files_in(root,output,'lecture-notes','', 'Additional lecture notes')
    html=put(html,'WINTER NOTES',extras+'<h3>Lecture series</h3>' if extras else '')
    html=put(html,'DGD FILES',files_in(root,output,'dgds','No DGD worksheets or solutions have been posted yet.'))
    html=put(html,'EXAM FILES',files_in(root,output,'sample-exams','No sample exams or solutions have been posted yet.'))
    (output/PAGE).write_text(html,encoding='utf-8')
    # Only append the new public tab. Do not bring back any hidden navigation links.
    for name in ['index.html','courses.html','teaching.html','research.html']:
        page=output/name
        if not page.is_file():
            continue
        current=page.read_text(encoding='utf-8')
        updated=navigation(current)
        if name=='courses.html' and 'data-winter-course' not in updated:
            updated=re.sub(r'(<h3 id="calculus-1-(?:shared|winter-2027)-heading">.*?</h3>)',
                 lambda m:m[0]+f'\n            <p data-winter-course><a href="{PAGE}">Winter 2027 syllabus and course materials</a></p>',
                 updated,count=1,flags=re.S)
        if name=='index.html' and not NAV.search(updated):
            print('No site-nav on the home page. Add this link to the menu:', TAB)
        if updated!=current:
            page.write_text(updated,encoding='utf-8')
    print('Winter course ready:',output/PAGE)
