"""CCM, Centre for Comparative Medicine: the name on the low wall, some life in the three walls of rubble, mullions,
battens and rails."""
import sys
sys.path.insert(0, __file__.replace('\\', '/').rsplit('/', 2)[0])
from far5 import Building

b = Building()
b.trim()
b.letters('323939', [26.6, .2, 54.1, 31.3, .75, 62.8])
at = lambda s: (43.60+.4528*s, 59.29-.8916*s)
for i, (x0, x1) in enumerate(((0, 8.75), (31.1, 42.6), (60.4, 69.1))):
    b.courses(at(x0), at(x1), -.72, 4.05, .085, ['masonry 94938d', 'masonry 7a7b76'], share=.16, seed=i)
b.fins('9ca0a2', every=3, tall=1.5, box=[-90, 4, -80, 80, 7.2, 65])
b.bars(170, worth=.004, kind=['metal', 'plaster', 'timber'])
b.save()
