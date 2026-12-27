# Makes the far versions of this share again, all scripts lie beside this file. ULOT starts from pre/ (../ULOT/ULOT.py).
cd "$(dirname "$0")"
L=$(cd ../../.. && pwd)
P=${DATA:-../../../../../public}; export DATA=$P/
mkdir -p near2/buildings/horizon near4/buildings/horizon
for d in near2 near4; do cp $P/buildings/index.json $d/buildings/; cp $P/buildings/horizon/index.json $d/buildings/horizon/; done
# The tool wants a folder with all far versions, out is the automatic one.
for d in try try4 tryh; do cp -r out $d; done
mkdir -p fourh
# Most: chosen face by face (make.json), the rest by the tool, joined, moved apart, in the order that packs best.
node go.mjs FAR1 FAR2 NEST LIFE EXCH FOCL
node go.mjs APR6 APR3 ACAH SOPR MEWS PTHW ETN3
node go.mjs WGR4 WGR5 WGR6 ULOT TAP1 TAP2
node go.mjs LAR1 KEEN LARK IVYH PTHE APRH
# Four: the frames of the windows by hand, all else by the tool (table6.json).
OUT=near2/buildings node windows.mjs QLCN QTYN SQMK finsLevel=1
OUT=near2/buildings node windows.mjs TMES plate=-.035 pane=0 finsLevel=1
node $L/buildings.mjs --from near2 --out try --table table6.json --workers 2 TMES QLCN QTYN SQMK
node write.mjs try QLCN QTYN SQMK TMES
# One: the automatic version with its lettering and benches (add.json), from a folder with all far versions.
node add.mjs out ALSC
