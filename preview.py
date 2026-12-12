"""Plot measured output from demo.py as a GitHub-compatible SVG."""
from pathlib import Path
from demo import signal
from analysis.record import plots

bounds, spec = plots(signal())
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="410" viewBox="0 0 1100 410">',
       '<rect width="1100" height="410" rx="14" fill="#0c1925"/>',
       '<g font-family="Consolas,monospace" font-size="15" fill="#cfe2ed">',
       '<text x="64" y="36" fill="#67e4cb" font-size="20">ACOUSTIC / ANALYZER</text>',
       '<text x="1036" y="36" text-anchor="end">REFERENCE   ·   48 kHz   /   PCM 16</text>']
for y,h in [(63,112),(213,144)]:
    svg.append(f'<rect x="64" y="{y}" width="970" height="{h}" fill="#14293b"/>')
for i in range(11):
    x=64+97*i
    svg.append(f'<path d="M{x} 63v112 M{x} 213v144" stroke="#284053"/>')
    svg.append(f'<text x="{x}" y="385" text-anchor="middle">{i}s</text>')
for y,label in [(75,'+1'),(125,'0'),(174,'−1'),(225,'24'),(290,'12'),(357,'0')]:
    svg.append(f'<text x="50" y="{y}" text-anchor="end">{label}</text>')
svg.append('<text x="64" y="201">Spectrum · kHz</text><text x="1034" y="201" text-anchor="end">−70 to 0 dBFS</text>')
svg.append('<g transform="translate(64 0) scale(.97 1)">')
for i,(lo,hi) in enumerate(bounds):
    svg.append(f'<path stroke="#64e0c3" d="M{i} {119-hi*55:.1f}V{119-lo*55+.5:.1f}"/>')
    for k in (spec[i]>76).nonzero()[0]:
        color=['#336e91','#38bdb1','#a8f098','#ffe282'][min(3,(int(spec[i,k])-76)//45)]
        svg.append(f'<path stroke="{color}" stroke-width="1.2" d="M{i} {356-k*144/256:.1f}v1"/>')
svg.append('</g></g></svg>')
Path('docs').mkdir(exist_ok=True)
Path('docs/reference.svg').write_text(''.join(svg), encoding='utf8')
