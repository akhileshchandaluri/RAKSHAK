#!/bin/bash
# plain-language figures (paper/figures.py --plain) and diagrams -> PNG for the report
cd "$(dirname "$0")"
for f in calibration predict ladder trajectories customers communication hil_channel network margin recovery gain_sweep; do
  [ -f /home/user/RAKSHAK/paper/figures/plain/$f.pdf ] && pdftoppm -png -r 220 -singlefile /home/user/RAKSHAK/paper/figures/plain/$f.pdf img/$f
done
for f in workflow arch sfr software; do pdftoppm -png -r 250 -singlefile diag/$f.pdf img/$f; done
ls img
