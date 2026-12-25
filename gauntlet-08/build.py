from pathlib import Path
src=Path('view.html').read_text()
for tag,file in [('__RESULTS__','results.json'),('__FACTORS__','factor_fit.json'),('__HELPERS__','helpers.js')]:
 src=src.replace(tag,Path(file).read_text())
Path('Neural-Investing-08.html').write_text(src)
