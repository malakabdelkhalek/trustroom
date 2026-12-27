# Needs: pip install bpy. Renders the characters, then the school with lights on and off.
B=python3
mkdir -p ppl
$B build_school.py -- 340 440 36 $PWD/ppl people > ppl.log 2>&1; echo done-ppl >> progress
$B build_school.py -- 3000 1350 36 $PWD/lit.png lit > lit.log 2>&1; echo done-lit >> progress
$B build_school.py -- 3000 1350 36 $PWD/dark.png dark > dark.log 2>&1; echo done-dark >> progress
