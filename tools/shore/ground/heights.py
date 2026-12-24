"""A/height.npy: the drawn ground (level 0) on 1 m nodes, the bed under the sea; outside the strip the survey joined to the old ground.
python heights.py "what changed"
Run it after EVERY mesh.py, then seat everything again (woods/export.py rows, things, built) and trace the light.
Without that trees and driftwood stand on the ground of before; things/checkheight.py shows it: 95 % within 3 cm is right. """
from surface import *
def swap(S):
    for _ in range(5):
        try: os.replace(A_/'height.part.npy',A_/'height.npy'); return
        except PermissionError: time.sleep(2)
    m=np.lib.format.open_memmap(A_/'height.npy','r+'); m[:]=S; m.flush(); (A_/'height.part.npy').unlink()      # somebody has it mapped: write into it
def main(note=''):
    S=np.array(np.load(FD/'S.npy')); T=[]
    for f in sorted((A_/'tiles').glob('*_0.npz')):
        d=np.load(f); x=d['xyz'].copy(); m=d['kind']==19; x[m,1]=d['bed'][m]; T.append(x[d['tri']].reshape(-1,9))
    q=drape(np.concatenate(T)); ok=np.isfinite(q); old=np.load(A_/'height.npy') if (A_/'height.npy').exists() else S; S[ok]=q[ok]; np.save(A_/'height.part.npy',S.astype('f4')); swap(S.astype('f4')); np.save(A_/'inside.npy',ok)
    e=np.abs(S-old)[ok]; line=f'{time.strftime("%H:%M")} {note} Changed by more than 5 cm on {100*(e>.05).mean():.1f} % of the strip, more than 30 cm on {100*(e>.3).mean():.1f} %, largest {e.max():.1f} m.'; print(line)
    with open(A_/'heights.md','a') as f: f.write('- '+line+'\n')
if __name__=='__main__': main(sys.argv[1] if len(sys.argv)>1 else '')
