"""Mark QUEUE.md rows: python mark.py <AREA> <verdict> [--wed WED]"""
import sys, pathlib
p = pathlib.Path(__file__).with_name('QUEUE.md')
area, verdict = sys.argv[1], sys.argv[2]
wed = sys.argv[sys.argv.index('--wed') + 1] if '--wed' in sys.argv else None
lines, n = p.read_text(encoding='utf-8').split('\n'), 0
for i, l in enumerate(lines):
    cells = l.split(' | ')
    if l.startswith('| [') and len(cells) >= 7 and cells[1] == area and (wed is None or cells[2].split()[0] == wed):
        cells[0] = '| [x]'; cells[-1] = verdict + ' |'; lines[i] = ' | '.join(cells); n += 1
assert n, f'no row for {area}'
p.write_text('\n'.join(lines), encoding='utf-8'); print(n, 'row(s)')
