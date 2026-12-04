"""Add classes.dex + assets to base.apk."""
import sys, os, zipfile, glob

build = sys.argv[1]
assets = sys.argv[2]

src = os.path.join(build, "base.apk")
dst = os.path.join(build, "unsigned.apk")

import shutil
shutil.copyfile(src, dst)

with zipfile.ZipFile(dst, "a", zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(build, "classes.dex"), "classes.dex")
    for f in glob.glob(os.path.join(assets, "*")):
        z.write(f, "assets/" + os.path.basename(f))
print("dex + assets added ->", dst)
