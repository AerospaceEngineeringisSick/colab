#!/bin/bash
# preview.sh SCALE COLS t t t ...  -> $B/sheet.png (4 processes)
B=${B:?}; SCALE=$1; COLS=$2; shift 2; rm -rf $B/st; mkdir -p $B/st
printf '%s\n' "$@" | xargs -P4 -n$(( ($#+3)/4 )) $B/film $B still $SCALE $B/st
python3 - $B $COLS <<'P'
import sys,glob; from PIL import Image, ImageDraw
b,c=sys.argv[1],int(sys.argv[2]); f=sorted(glob.glob(b+'/st/*.ppm')); im=[Image.open(x) for x in f]; w,h=im[0].size
s=Image.new('RGB',(w*c,h*-(-len(im)//c)))
for i,(p,x) in enumerate(zip(f,im)): ImageDraw.Draw(x).text((6,4),p[-11:-4],fill=(255,255,0)); s.paste(x,(i%c*w,i//c*h))
s.save(b+'/sheet.png')
P
