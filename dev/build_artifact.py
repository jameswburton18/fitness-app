"""Build the copy of Sturdy that runs inside Claude. usage: python3 dev/build_artifact.py OUTDIR
Same code as the GitHub Pages app, as a complete HTML document without the install files."""
import pathlib, re, shutil, sys
root=pathlib.Path(__file__).resolve().parent.parent
out=pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
s=(root/'index.html').read_text()
s=re.sub(r'<link rel="(?:manifest|icon)"[^>]*>\n','',s)
s=s.replace('<title>Sturdy</title>','<title>Sturdy</title>\n<meta name="design-system" content="none: a personal fitness app with its own look">\n<meta name="claude:search" content="Sturdy, a home strength and rehab workout app. It shows today\'s session, plays it with animated demos and timers, and keeps a log of sessions, exercise levels and body scores. Workout tracker, training log, exercise player.">')
head,body=s.split('</style>',1)
(out/'index.html').write_text('<!DOCTYPE html>\n<html lang="en">\n<head>\n'+head+'</style>\n</head>\n<body>'+body+'</body>\n</html>\n')
for f in ('figure.js','moves.js','sync.js'): shutil.copy(root/f,out/f)
print(*sorted(x.name for x in out.iterdir()))
