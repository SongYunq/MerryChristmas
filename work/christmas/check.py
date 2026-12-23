from pathlib import Path
import shutil
root=Path('MerryChristmas')
ui=Path('ui')
for f in ('popup.css','fir.svg','icon16.png','icon32.png','icon48.png','icon128.png'):
 shutil.copyfile(root/f,ui/f)
template=(root/'popup.html').read_text().replace('<script src="popup.js" defer></script>','')
code=(root/'popup.js').read_text().split('function communicate')[0]
cases=[('ready',0,1,'已识别自测页。将从第 1 题开始选择并核对。'),('running',28,29,'第 29 / 50 题 · 多选　ACDE'),('done',50,50,'已核对 50 题的页面选择，未交卷。请自行复核。'),('error',19,20,'第 20 题选项与题库不一致，已停止。')]
for mode,done,page,message in cases:
 (ui/(mode+'.html')).write_text(template.replace('</body>',f'<script>{code}\nshow({{mode:"{mode}",done:{done},page:{page},message:"{message}"}});</script></body>'))
(ui/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>MerryChristmas · 界面校验</title><style>body{background:#eeeae4;display:flex;align-items:start;gap:16px;margin:16px;flex-wrap:wrap}iframe{border:0;width:350px;border-radius:14px;box-shadow:0 3px 12px #2b2b1920}img{margin:10px}</style>'+''.join(f'<iframe src="{x[0]}.html" onload="this.height=this.contentDocument.body.offsetHeight"></iframe>' for x in cases)+'<div>'+''.join(f'<img src="icon{n}.png" width="{n}">' for n in [16,32,48,128])+'</div>')
