"""qimgv local patch, part 2: labels only on folder tiles (folder name only); pictures stay unlabelled."""
import sys, os
root = sys.argv[1] + "/qimgv/"

def sub(rel, old, new, count=1):
    p = root + rel
    s = open(p, encoding="utf-8-sig").read()
    assert s.count(old) == count, (rel, old[:70], s.count(old))
    open(p, "w", encoding="utf-8").write(s.replace(old, new))

# grid keeps the label space under every tile (even rows) ...
sub("gui/folderview/folderview.cpp",
    "ui->thumbnailGrid->setShowLabels(false); // local patch: no file names in the grid",
    "ui->thumbnailGrid->setShowLabels(true); // local patch: label space kept, text only on folders", count=2)
sub("gui/folderview/foldergridview.cpp",
    "ThumbnailStyle style = THUMB_SIMPLE; // local patch: no file names in the grid",
    "ThumbnailStyle style = THUMB_NORMAL; // local patch: label space kept, text only on folders")
# ... but only folder tiles get text, and only their name (no "Folder" info line)
sub("gui/customwidgets/thumbnailwidget.cpp",
    "        if(thumbStyle != THUMB_SIMPLE)\n            drawLabel(painter);\n",
    "        if(thumbStyle != THUMB_SIMPLE && thumbnail->info() == \"Folder\") // local patch: folders only\n            drawLabel(painter);\n")
sub("gui/customwidgets/thumbnailwidget.cpp",
    "        drawSingleLineText(painter, infoRect, thumbnail->info(), settings->colorScheme().text_hc2);\n",
    "        if(thumbnail->info() != \"Folder\") // local patch: folder tiles show just the name\n"
    "            drawSingleLineText(painter, infoRect, thumbnail->info(), settings->colorScheme().text_hc2);\n")
print("patched")
