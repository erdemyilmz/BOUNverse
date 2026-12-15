set -e
S=15000; X="--total-steps $S --export-every $S --eval-every 100000 --max-resolution 1280"
./run_brush.sh pilot144_alpha a15k_alphasky $X
./run_brush.sh pilot144_tm a15k_tm $X
./run_brush.sh pilot144_tm a15k_tm_sh1 $X --sh-degree 1
./run_brush.sh pilot144_tm a15k_tm_max1500k $X --max-splats 1500000
